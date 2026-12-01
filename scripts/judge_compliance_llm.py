#!/usr/bin/env python3
"""合规 model 轨答案的 LLM 语义复判（与五层词面判据对照，不改写原判据）。

根因：五层判据的 L4 must_include 是硬字符串匹配、L5 是词级 F1≥0.30，
为规则替身设计；真模型用同义表达（"音像制品不适用" vs 必含词"数字化商品"）
会被判错。本脚本用显式真模型做语义裁决，输出独立分数，两者并列报告，
禁止用复判覆盖 rule_proxy 分数（口径不同，不混算）。

判定契约（严格）：
- 结论标签必须语义一致；"需确认/转人工" 与明确结论（可退/不可退/不合规）
  视为不同，模型过度谨慎要如实判错，不得用语义模糊洗白；
- 条款依据必须与参考答案指向同一条法规（同义表述算一致）；
- 关键事实覆盖语义正确即可，同义词算对。

用法：
  python3 scripts/judge_compliance_llm.py --limit 6      # 冒烟
  python3 scripts/judge_compliance_llm.py                 # 全量
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from scripts.eval_compliance_model import (  # noqa: E402
    DEFAULT_BASE_URL, DEFAULT_KEY_REF, DEFAULT_MODEL, KEY_FILE, TENANT, load_key,
)
from scripts.eval_external_e2e import (  # noqa: E402
    PLATFORM_DB, configure_model_mode, restore_model_mode,
)

BASE_REPORT = ROOT / "reports" / "compliance_splits_evaluation_model.json"
CASES = ROOT / "data" / "external_sim" / "r_compliance_splits.json"
OUT = ROOT / "reports" / "compliance_splits_llm_judge.json"
JUDGE_FUNCTION = "compliance_llm_judge"

SYSTEM = (
    "你是电商退换货合规裁决的判分员。只输出 JSON，不要解释。字段：\n"
    "label_ok (0/1)：候选答案的结论与参考答案的结论是否语义一致。"
    "注意：「需确认」「转人工」与「可退」「不可退」「不合规」是不同结论，"
    "候选把明确结论改成需确认算不一致；反过来也一样。\n"
    "article_ok (0/1)：候选引用的法规条款与参考答案是否指向同一条款（同义表述算一致）。\n"
    "facts_ok (0/1)：候选的关键事实理由是否与参考答案语义一致（同义词、不同措辞算一致）。\n"
    "verdict：三项全 1 才为 correct，否则为 wrong；候选明确拒答/转人工而参考答案要求"
    "明确结论时为 wrong。\n"
    "输出：{\"label_ok\":0或1,\"article_ok\":0或1,\"facts_ok\":0或1,\"verdict\":\"correct或wrong\"}"
)


def parse_judge(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        parsed = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            raise RuntimeError(f"judge 输出非 JSON：{text[:150]!r}")
        parsed = json.loads(m.group(0))
    out = {}
    for k in ("label_ok", "article_ok", "facts_ok"):
        out[k] = int(bool(parsed.get(k, 0)))
    out["verdict"] = "correct" if all(out[k] for k in ("label_ok", "article_ok", "facts_ok")) else "wrong"
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="合规 model 轨 LLM 语义复判")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--base-report", default=str(BASE_REPORT))
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--sleep", type=float, default=0.25)
    ap.add_argument("--model-insecure-ssl", action="store_true")
    ap.add_argument("--cases", default=str(CASES), help="评测集路径；v2 为标签重裁版")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    if args.model_insecure_ssl:
        os.environ["DEMO_MODEL_INSECURE_SSL"] = "1"

    base = json.loads(Path(args.base_report).read_text(encoding="utf-8"))
    if base.get("runtime_mode") != "model":
        raise RuntimeError("基报告非 model 轨，拒绝复判")
    cases_path = Path(args.cases)
    cases = {
        c["case_id"]: c
        for cs in json.loads(cases_path.read_text(encoding="utf-8"))["splits"].values()
        for c in cs
    }
    rows = base["results"]
    if args.limit:
        rows = rows[: args.limit]

    snapshot = configure_model_mode((TENANT,), args.base_url, args.key_ref, args.model_name)
    judged: list[dict] = []
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        try:
            config = load_tenant_config(conn, TENANT)
        finally:
            conn.close()
        if config.get("gateway_mode") != "model":
            raise RuntimeError("judge 租户非 model 模式，拒绝静默替身")
        for r in rows:
            if args.sleep > 0:
                time.sleep(args.sleep)
            case = cases[r["case_id"]]
            prompt = (
                f"问题：{case['question']}\n\n"
                f"参考答案：{case['answer_truth']}\n\n"
                f"候选答案：{r['answer'] or '(拒答)'}\n\n"
                "输出 JSON："
            )
            res = model_generate(
                request_id=f"cmp-judge-{uuid.uuid4().hex[:12]}",
                tenant_id=TENANT, config=config, system=SYSTEM,
                user_prompt=prompt, function=JUDGE_FUNCTION,
            )
            if not res.get("ok"):
                raise RuntimeError(f"judge 调用失败：{res.get('degrade_reason')}")
            j = parse_judge(res.get("answer") or "")
            judged.append({
                "case_id": r["case_id"],
                "split": r["split"],
                "kind": r["kind"],
                "canary": r["canary"],
                "rule_verdict": r["verdict"],
                "fail_layer": next((l["layer"] for l in r["layers"] if not l["pass"]), "none"),
                "expected_label": r["expected_label"],
                "answer": r["answer"],
                "reference": case["answer_truth"],
                **j,
            })
    finally:
        restore_model_mode(snapshot)

    from collections import Counter
    by_split: dict[str, dict] = {}
    for split in ("train", "val", "test"):
        sub = [j for j in judged if j["split"] == split]
        if not sub:
            continue
        c = Counter(j["verdict"] for j in sub)
        by_split[split] = {
            "total": len(sub),
            "correct": c["correct"],
            "wrong": c["wrong"],
            "accuracy": round(c["correct"] / len(sub), 4),
            "layer_pass": {
                k: round(sum(j[k] for j in sub) / len(sub), 4)
                for k in ("label_ok", "article_ok", "facts_ok")
            },
        }
    report = {
        "name": "R-CMP model 轨 LLM 语义复判",
        "generated_at": "2026-12-01",
        "judge_type": "llm_model（显式真模型，非 rule_proxy）",
        "model": args.model_name,
        "base_report": args.base_report,
        "contract": "结论标签语义一致 + 条款指向一致 + 关键事实覆盖；需确认与明确结论严格区分",
        "boundary": [
            "复判与五层词面判据口径不同，并列报告，禁止混算或覆盖",
            "judge prompt 为本仓自定，不是 RAGAS 官方实现",
            "问法仿真、真值为法规派生，不构成法律意见",
        ],
        "by_split": by_split,
        "overall": {
            "total": len(judged),
            "correct": sum(j["verdict"] == "correct" for j in judged),
            "accuracy": round(sum(j["verdict"] == "correct" for j in judged) / max(1, len(judged)), 4),
        },
        "results": judged,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(by_split, ensure_ascii=False))
    print(f"report -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
