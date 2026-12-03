#!/usr/bin/env python3
"""方案 B 验收：合规白名单 + 信息完备性闸门。

不重跑模型、不改金标：
1. 对盲测集 303 条 manual_review 离线跑 decide()，断言自动裁决从 22 降到 <=3；
2. 反误伤：合规集 186 题里 13 条已正确的白名单用例必须保持自动裁决且标签不变；
3. 金标 / 源库 SHA256 与基线一致（零改动、零污染）；
4. 基于 v2 逐条判定重述 C 维三态口径（只改闸门实际影响的题）。

落盘 reports/compliance_gate_verify.json。
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import base.compliance.decision as decision_mod  # noqa: E402
from base.compliance.decision import decide  # noqa: E402

GOLD = ROOT / "docs/plan/独立盲测集-v3-3000-corrected.json"
COMPLIANCE = ROOT / "data/external_sim/r_compliance_splits_v2.json"
COMPLIANCE_V1 = ROOT / "data/external_sim/r_compliance_splits.json"
MODEL_REPORT = ROOT / "reports/compliance_splits_evaluation_model.json"
V2_RESULTS = ROOT / "reports/blind_eval_2026_v2/blind_eval_result_v2.json"
C_METRIC = ROOT / "reports/blind_eval_2026_v4/c_metric_rewrite.json"
SRC_DB = ROOT / "data/tenants/retail_demo_1.db"
OUT = ROOT / "reports/compliance_gate_verify.json"

# 实施前基线（本次修复不得改动）
BASELINE_SHA256 = {
    "gold": "e171564c3933d6b6dec907617718ef468c268bcf423e533f46c098de1889231e",
    "source_db": "475f2cb40e60c8d94ddb11b5e3a6ea9298c409f3879dccac2bd7b1461d646694",
}
AUTO_BEFORE = 22
TARGET_AUTO_AFTER = 3


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    # ---- 1. 303 条 manual_review 离线复现 ----
    gold_raw = load_json(GOLD)
    cases = gold_raw if isinstance(gold_raw, list) else gold_raw.get("cases", [])
    mr = [x for x in cases if x.get("expected_compliance") == "manual_review"]
    auto = [x for x in mr if not decide(x["user_query"]).abstain]
    auto_after = len(auto)
    remaining = [{
        "id": x["id"],
        "question": x["user_query"],
        "kind": decide(x["user_query"]).kind,
        "note": "纯政策问法，法规有明确单一结论；金标标 ask_info，属口径边界，保留自动裁决",
    } for x in auto]

    # ---- 2. 反误伤：13 条已正确的白名单用例 ----
    comp = load_json(COMPLIANCE)
    comp_cases = [x for sp, v in comp["splits"].items()
                  for x in (v if isinstance(v, list) else v.get("cases", []))]
    model_res = load_json(MODEL_REPORT)["results"]
    want = {r["case_id"]: r["expected_label"] for r in model_res
            if r.get("verdict") == "correct"
            and r.get("kind") in ("gift_return", "bundle_discount", "seller_duty")}
    hurt = []
    for x in comp_cases:
        if x["case_id"] not in want:
            continue
        d = decide(x["question"])
        if d.abstain or d.label != want[x["case_id"]]:
            hurt.append({"case_id": x["case_id"], "kind": x["kind"],
                         "question": x["question"],
                         "expected": want[x["case_id"]],
                         "now_abstain": d.abstain, "now_label": d.label})
    hurt_count = len(hurt)

    # 全量 186 题：闸门不得把任何原本自动裁决的题改成 abstain
    # （13 条白名单检查不够——refund_timeline 曾被闸门 2 误伤 7 条）
    v1 = load_json(COMPLIANCE_V1)
    v1_cases = [x for sp, v in v1["splits"].items()
                for x in (v if isinstance(v, list) else v.get("cases", []))]
    orig_gate, orig_relevance = decision_mod._information_gate, decision_mod._answer_relevance_gate
    decision_mod._information_gate = lambda t, k: ""
    decision_mod._answer_relevance_gate = lambda t, w: ""
    before_auto_ids = {x["case_id"] for x in v1_cases
                       if not decision_mod.decide(x["question"]).abstain}
    decision_mod._information_gate, decision_mod._answer_relevance_gate = orig_gate, orig_relevance
    full_flipped = [{
        "case_id": x["case_id"], "kind": x["kind"], "question": x["question"],
        "reason": decision_mod.decide(x["question"]).reason,
    } for x in v1_cases
        if x["case_id"] in before_auto_ids and decide(x["question"]).abstain]
    full_flipped_count = len(full_flipped)

    # ---- 3. 金标 / 源库零改动 ----
    hashes = {"gold": sha256(GOLD), "source_db": sha256(SRC_DB)}
    unchanged = {k: hashes[k] == v for k, v in BASELINE_SHA256.items()}

    # ---- 4. C 维三态口径重述（基于 v2 逐条判定，只改闸门影响的题）----
    v2 = load_json(V2_RESULTS)
    c_rows = [x for x in v2["records"] if x["dimension"] == "C"]
    before_counts = Counter(x["verdict"] for x in c_rows)
    # 新裁决下哪些 id 转 abstain（不是仍自动裁决的 id）
    new_abstain_ids = {x["id"] for x in mr if decide(x["user_query"]).abstain}
    after_counts = Counter()
    flipped = []
    for x in c_rows:
        verdict = x["verdict"]
        if (verdict in ("correct", "wrong") and x["gold"] == "manual_review"
                and x["id"] in new_abstain_ids):
            flipped.append({"id": x["id"], "before": verdict, "after": "abstain"})
            verdict = "abstain"
        after_counts[verdict] += 1
    n = len(c_rows)
    old_metric = load_json(C_METRIC)

    def tri(counts):
        return {
            "总数": n,
            "correct": counts["correct"],
            "wrong": counts["wrong"],
            "abstain": counts["abstain"],
            "abstain占比": round(counts["abstain"] / n, 4),
        }

    mr_decided_before = sum(1 for x in c_rows
                            if x["gold"] == "manual_review" and x["verdict"] != "abstain")
    mr_hit_before = sum(1 for x in c_rows
                        if x["gold"] == "manual_review" and x["verdict"] == "correct")
    mr_decided_after = mr_decided_before - len(flipped)
    mr_hit_after = mr_hit_before - sum(1 for f in flipped if f["before"] == "correct")

    verdict_pass = (auto_after <= TARGET_AUTO_AFTER and hurt_count == 0
                    and full_flipped_count == 0 and all(unchanged.values()))

    report = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": "方案 B：合规白名单 + 信息完备性闸门（4 道）",
        "verdict": "PASS" if verdict_pass else "FAIL",
        "manual_review": {
            "total": len(mr),
            "auto_before": AUTO_BEFORE,
            "auto_after": auto_after,
            "target_le": TARGET_AUTO_AFTER,
            "flipped_to_abstain": len(flipped),
            "remaining_auto": remaining,
        },
        "whitelist_regression": {
            "expected_keep": len(want),
            "hurt": hurt_count,
            "details": hurt,
            "full_set_total": len(v1_cases),
            "full_set_flipped": full_flipped_count,
            "full_set_flipped_details": full_flipped,
            "note": "全量 186 题必须零误伤；只查 13 条白名单不足以覆盖 refund_timeline 等政策题",
        },
        "integrity": {
            "baseline_sha256": BASELINE_SHA256,
            "now_sha256": hashes,
            "unchanged": unchanged,
        },
        "c_dimension_restatement": {
            "source": "reports/blind_eval_2026_v2/blind_eval_result_v2.json（逐条判定）",
            "before": tri(before_counts),
            "after": tri(after_counts),
            "manual_review_decided": {"before": mr_decided_before,
                                      "after": mr_decided_after},
            "manual_review_hit": {"before": mr_hit_before,
                                  "after": mr_hit_after},
            "flipped": flipped,
            "old_report_reference": {
                "abstain": old_metric["全量三态"]["abstain"],
                "correct": old_metric["全量三态"]["correct"],
                "manual_review_可裁决": old_metric["按金标类三态"]["manual_review"]["可裁决条数"],
                "manual_review_命中": old_metric["按金标类三态"]["manual_review"]["命中"],
            },
            "note": "这是误裁决修复导致 abstain 上升，不是能力退步；"
                    "manual_review 可裁决分母趋近 0 后该命中率不可外推。",
        },
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    print(f"[验] manual_review 自动裁决: {AUTO_BEFORE} -> {auto_after} (目标 <= {TARGET_AUTO_AFTER})")
    print(f"[验] 白名单 13 条误伤: {hurt_count}")
    print(f"[验] 合规集全量 {len(v1_cases)} 题被闸门改 abstain: {full_flipped_count}")
    print(f"[验] 金标/源库 SHA256 未变: {unchanged}")
    print(f"[述] C 维三态: {tri(before_counts)} -> {tri(after_counts)}")
    print(f"[述] manual_review 可裁决: {mr_decided_before} -> {mr_decided_after}, "
          f"命中 {mr_hit_before} -> {mr_hit_after}")
    print(f"[果] {verdict_pass and 'PASS' or 'FAIL'} -> {OUT.relative_to(ROOT)}")
    return 0 if verdict_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
