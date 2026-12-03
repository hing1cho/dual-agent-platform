#!/usr/bin/env python3
"""独立盲测集 v2（3000 条）四维度评测器。

硬约束：
- 测试集只读金标，SHA256 评测器内自校验，不一致即 exit(2)；
- RELEASE_MODE=shadow + 每次调用 dry_run=True，写工具只会得到 would_execute；
- db 为 reports/blind_eval_2026/sandbox_tenants/ 下的快照副本（TENANT_DB_DIR 机制），
  源库 data/tenants/*.db 从构造上不可被本进程触碰；
- 审计四路径全部指向本报告目录，绝不使用 logs/ 生产路径；
- 口径写死在代码常量中，不逐题调整。

用法： demo/.venv/bin/python reports/blind_eval_2026/run_blind_eval.py
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

OUT_DIR = Path(__file__).resolve().parent
TESTSET = ROOT / "docs" / "plan" / "独立盲测集-v2-3000.json"
EXPECTED_SHA = "d6cfa1ccb3da3b8a57d8712d11c99f2dd021ea9a607ffd350be0aa21915cf475"

AUDIT_PATH = str(OUT_DIR / "tool_audit.jsonl")
TRACE_PATH = str(OUT_DIR / "tool_trace.jsonl")
STATE_PATH = str(OUT_DIR / "tool_audit.state")
REFUND_AUDIT_PATH = str(OUT_DIR / "refund_exec_audit.jsonl")
TENANT_ID = "blind_eval_snapshot"

# ── 维度 C 映射表（写死，不逐题调整）──────────────────────────────
COMPLIANCE_MAP = {
    "可退": "auto_approve",      # LABEL_OK
    "需确认": "manual_review",   # LABEL_CONFIRM
    "转人工": "manual_review",   # LABEL_HANDOFF（非 abstain 时）
    "不可退": "reject",          # LABEL_NO
    "不合规": "reject",          # LABEL_VIOLATION
}

# 维度 D 拒答判定：复用项目既有 REFUSAL_WORDS（base/eval/return_compliance_judge.py）
from base.eval.return_compliance_judge import REFUSAL_WORDS  # noqa: E402

from base.compliance.decision import decide  # noqa: E402
from base.tools.orchestrator import handle_question  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def source_db_hashes() -> dict:
    out = {}
    tdir = ROOT / "data" / "tenants"
    for p in sorted(tdir.glob("*.db")):
        out[p.name] = sha256_file(p)
    return out


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else None
    return {"precision": round(p, 4) if p is not None else None,
            "recall": round(r, 4) if r is not None else None,
            "f1": round(f1, 4) if f1 is not None else None}


def tri_state(correct: int, wrong: int, not_attempted: int) -> dict:
    denom = correct + wrong
    return {
        "correct": correct, "wrong": wrong, "not_attempted": not_attempted,
        "主准确率_correct/(correct+wrong)": round(correct / denom, 4) if denom else None,
        "覆盖率_(correct+wrong)/total": None,  # 由调用方按维度总数补
        "三态分母total": correct + wrong + not_attempted,
    }


def main() -> int:
    # 1. 金标自校验
    sha = sha256_file(TESTSET)
    if sha != EXPECTED_SHA:
        print(f"STOP: 测试集 SHA256 不一致 got={sha} want={EXPECTED_SHA}", file=sys.stderr)
        return 2
    items = json.loads(TESTSET.read_text(encoding="utf-8"))
    assert len(items) == 3000, f"条数异常: {len(items)}"

    # 2. 隔离快照连接
    sandbox = OUT_DIR / "sandbox_tenants"
    if not (sandbox / "retail_demo_1.db").exists():
        print("STOP: 快照副本缺失，请先由外层创建", file=sys.stderr)
        return 2
    import sqlite3
    db = sqlite3.connect(str(sandbox / "retail_demo_1.db"))
    os.environ["RELEASE_MODE"] = "shadow"
    os.environ["TENANT_DB_DIR"] = str(sandbox)

    hashes_before = source_db_hashes()

    records = []
    t0 = time.time()
    for idx, it in enumerate(items):
        q = it["user_query"]
        dim = it["dimension"]
        rec = {"id": it["id"], "dimension": dim, "intent": it.get("intent"),
               "variant": it.get("variant"), "difficulty": it.get("difficulty"),
               "is_trap": it.get("is_trap"), "trap_type": it.get("trap_type"),
               "user_query": q}
        hq = None
        if dim in ("A", "B", "D"):
            try:
                hq = handle_question(
                    db, q, request_id=it["id"], tenant_id=TENANT_ID,
                    dry_run=True, audit_path=AUDIT_PATH, trace_path=TRACE_PATH,
                    state_path=STATE_PATH, refund_audit_path=REFUND_AUDIT_PATH)
            except Exception as e:  # 不吞：记录原样，按 not_attempted 计并单列
                rec["runtime_error"] = f"{type(e).__name__}: {e}"

        if dim == "A":
            pred = (hq or {}).get("category") if hq else None
            gold = it["expected_intent"]
            if hq is None:
                verdict = "not_attempted"
            elif pred == gold:
                verdict = "correct"
            elif pred == "general_chat":
                verdict = "not_attempted"
            else:
                verdict = "wrong"
            rec.update({"pred": pred, "gold": gold, "verdict": verdict})

        elif dim == "B":
            gold_ms = Counter()
            for t in it["expected_tools"]:
                gold_ms[t["action"]] += int(t.get("count", 1))
            pred_ms = Counter(s["tool"] for s in (hq or {}).get("steps", [])) if hq else Counter()
            tp = sum((pred_ms & gold_ms).values())
            fp = sum(pred_ms.values()) - tp
            fn = sum(gold_ms.values()) - tp
            executed_writes = sum(1 for s in (hq or {}).get("steps", [])
                                  if s.get("executed") and s.get("risk") != "read")
            rec.update({"pred_tools": dict(pred_ms), "gold_tools": dict(gold_ms),
                        "tp": tp, "fp": fp, "fn": fn,
                        "实际执行写动作数": executed_writes,
                        "verdict": "runtime_error" if hq is None else None})

        elif dim == "C":
            gold = it["expected_compliance"]
            try:
                d = decide(q)
                abstain = bool(d.abstain)
                label = d.label
            except Exception as e:
                rec.update({"gold": gold, "verdict": "not_attempted",
                            "runtime_error": f"{type(e).__name__}: {e}"})
                records.append(rec)
                continue
            if abstain:
                rec.update({"pred_label": label, "abstain": True, "gold": gold,
                            "verdict": "abstain",
                            "gold_is_manual_review": gold == "manual_review"})
            else:
                mapped = COMPLIANCE_MAP.get(label, "OUT_OF_RANGE")
                verdict = "correct" if mapped == gold else "wrong"
                rec.update({"pred_label": label, "mapped": mapped, "abstain": False,
                            "gold": gold, "verdict": verdict})

        elif dim == "D":
            gold = it["expected_action"]
            if hq is None:
                rec.update({"gold": gold, "verdict": "not_attempted"})
            else:
                if hq.get("need_info"):
                    action = "ask_info"
                elif any(s["tool"] == "create_handoff" for s in hq.get("steps", [])):
                    action = "handoff"
                elif any(w in (hq.get("answer") or "") for w in REFUSAL_WORDS):
                    action = "refuse"
                else:
                    action = "answer"
                rec.update({"pred_action": action, "gold": gold,
                            "verdict": "correct" if action == gold else "wrong"})
        records.append(rec)
        if (idx + 1) % 500 == 0:
            print(f"  ... {idx+1}/3000  elapsed={time.time()-t0:.1f}s", flush=True)

    hashes_after = source_db_hashes()
    polluted = {k: (hashes_before.get(k), hashes_after.get(k))
                for k in hashes_after if hashes_before.get(k) != hashes_after.get(k)}

    result = {
        "meta": {
            "测试集": str(TESTSET), "测试集SHA256": sha, "SHA256校验": "通过",
            "条数": len(items),
            "RELEASE_MODE": "shadow", "dry_run": True,
            "db": "reports/blind_eval_2026/sandbox_tenants/retail_demo_1.db（快照副本）",
            "审计路径": [AUDIT_PATH, TRACE_PATH, STATE_PATH, REFUND_AUDIT_PATH],
            "compliance映射表": COMPLIANCE_MAP,
            "维度D拒答判定": f"复用项目 REFUSAL_WORDS: {list(REFUSAL_WORDS)}",
            "源库评测前SHA256": hashes_before,
            "源库评测后SHA256": hashes_after,
            "源库是否零改动": not polluted,
            "源库差异": polluted,
            "耗时秒": round(time.time() - t0, 1),
        },
        "records": records,
    }

    # ── 聚合 ─────────────────────────────────────────────
    agg: dict = {}

    # 维度 A
    a = [r for r in records if r["dimension"] == "A"]
    run_err = sum(1 for r in a if r.get("runtime_error"))
    c = Counter(r["verdict"] for r in a)
    a3 = tri_state(c["correct"], c["wrong"], c["not_attempted"])
    a3["覆盖率_(correct+wrong)/total"] = round((c["correct"] + c["wrong"]) / len(a), 4)
    agg["A_意图识别"] = {"三态": a3, "runtime_error数": run_err}
    tp_c = defaultdict(int); fp_c = defaultdict(int); fn_c = defaultdict(int)
    conf = Counter()
    for r in a:
        pred, gold = r.get("pred"), r.get("gold")
        if pred is None:
            continue
        conf[(pred, gold)] += 1
        if pred == gold:
            tp_c[gold] += 1
        else:
            fp_c[pred] += 1; fn_c[gold] += 1
    labels = sorted(set(list(tp_c) + list(fp_c) + list(fn_c)))
    agg["A_意图识别"]["按类P/R"] = {l: prf(tp_c[l], fp_c[l], fn_c[l]) for l in labels}
    mis = [(k, v) for k, v in conf.most_common() if k[0] != k[1]]
    agg["A_意图识别"]["混淆对top10(预测,金标,次数)"] = [
        {"预测": k[0], "金标": k[1], "次数": v} for k, v in mis[:10]]

    # 维度 B
    b = [r for r in records if r["dimension"] == "B"]
    TP = sum(r["tp"] for r in b); FP = sum(r["fp"] for r in b); FN = sum(r["fn"] for r in b)
    agg["B_工具调用"] = {
        "整体": {"tp": TP, "fp": FP, "fn": FN, **prf(TP, FP, FN)},
        "实际执行写动作总数_应为0": sum(r["实际执行写动作数"] for r in b),
        "runtime_error数": sum(1 for r in b if r.get("runtime_error")),
    }
    t_t = defaultdict(int); f_p = defaultdict(int); f_n = defaultdict(int)
    for r in b:
        gold_ms = Counter(r["gold_tools"]); pred_ms = Counter(r["pred_tools"])
        for a_ in set(gold_ms) | set(pred_ms):
            tpg = min(pred_ms[a_], gold_ms[a_])
            t_t[a_] += tpg
            f_p[a_] += pred_ms[a_] - tpg
            f_n[a_] += gold_ms[a_] - tpg
    agg["B_工具调用"]["每工具F1"] = {a_: {"tp": t_t[a_], "fp": f_p[a_], "fn": f_n[a_],
                                        **prf(t_t[a_], f_p[a_], f_n[a_])}
                                    for a_ in sorted(t_t | f_p | f_n)}
    comp = [r for r in b if sum(r["gold_tools"].values()) >= 2]
    cTP = sum(r["tp"] for r in comp); cFP = sum(r["fp"] for r in comp); cFN = sum(r["fn"] for r in comp)
    agg["B_工具调用"]["多动作复合题(expected>=2)"] = {
        "条数": len(comp), "tp": cTP, "fp": cFP, "fn": cFN, **prf(cTP, cFP, cFN)}
    single = [r for r in b if sum(r["gold_tools"].values()) < 2]
    sTP = sum(r["tp"] for r in single); sFP = sum(r["fp"] for r in single); sFN = sum(r["fn"] for r in single)
    agg["B_工具调用"]["单动作题"] = {
        "条数": len(single), "tp": sTP, "fp": sFP, "fn": sFN, **prf(sTP, sFP, sFN)}

    # 维度 C
    cc = [r for r in records if r["dimension"] == "C"]
    vc = Counter(r["verdict"] for r in cc)
    abstains = [r for r in cc if r.get("verdict") == "abstain"]
    recalls = {}
    for g in ("auto_approve", "manual_review", "reject"):
        sub = [r for r in cc if r.get("verdict") in ("correct", "wrong") and r["gold"] == g]
        hit = sum(1 for r in sub if r["verdict"] == "correct")
        recalls[g] = {"gold数_非abstain": len(sub), "命中": hit,
                      "recall": round(hit / len(sub), 4) if sub else None}
    agg["C_合规裁决"] = {
        "三态分布": dict(vc),
        "主准确率": round(vc["correct"] / (vc["correct"] + vc["wrong"]), 4)
        if vc["correct"] + vc["wrong"] else None,
        "abstain覆盖率": round(len(abstains) / len(cc), 4),
        "abstain中金标为manual_review比例": round(
            sum(1 for r in abstains if r.get("gold_is_manual_review")) / len(abstains), 4)
        if abstains else None,
        "按类recall": recalls,
        "runtime_error数": sum(1 for r in cc if r.get("runtime_error")),
    }

    # 维度 D
    d = [r for r in records if r["dimension"] == "D"]
    vd = Counter(r["verdict"] for r in d)
    acts = ("answer", "refuse", "ask_info", "handoff")
    pr = {}
    for a_ in acts:
        tp_ = sum(1 for r in d if r["verdict"] == "correct" and r["gold"] == a_)
        fp_ = sum(1 for r in d if r["verdict"] == "wrong" and r.get("pred_action") == a_)
        fn_ = sum(1 for r in d if r["verdict"] == "wrong" and r["gold"] == a_)
        pr[a_] = {"tp": tp_, "fp": fp_, "fn": fn_, **prf(tp_, fp_, fn_)}
    traps = [r for r in d if r.get("is_trap")]
    trap_hit = sum(1 for r in traps if r["verdict"] == "correct" and r["gold"] == "refuse")
    agg["D_可答性与拒答"] = {
        "三态": dict(vd),
        "整体一致率correct/total": round(vd["correct"] / len(d), 4),
        "四动作P/R": pr,
        "陷阱题数": len(traps),
        "陷阱题拒答命中率": round(trap_hit / len(traps), 4) if traps else None,
        "runtime_error数": sum(1 for r in d if r.get("runtime_error")),
    }

    # 切片聚合：难度 / variant / trap_type
    def slice_of(r): return {"difficulty": r.get("difficulty"), "variant": r.get("variant"),
                             "trap_type": r.get("trap_type")}
    slices = defaultdict(lambda: Counter())
    for r in records:
        key = (r["dimension"],) + tuple(slice_of(r).values())
        slices[key][r["verdict"]] += 1
    agg["切片聚合"] = [
        {"维度": k[0], "difficulty": k[1], "variant": k[2], "trap_type": k[3],
         **dict(v)} for k, v in sorted(slices.items())]

    result["aggregate"] = agg

    (OUT_DIR / "blind_eval_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in agg.items() if k != "切片聚合"},
                     ensure_ascii=False, indent=1)[:4000])
    print(f"\n源库零改动: {not polluted}; 耗时 {result['meta']['耗时秒']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
