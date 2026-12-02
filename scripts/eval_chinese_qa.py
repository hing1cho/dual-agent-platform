#!/usr/bin/env python3
"""中文客服问答真模型评测：R-ECOM200 中文题 → DeepSeek 中文答 → LLM judge 语义等价。

回答用户三个问题：
- 有中文语境问答吗：R-ECOM200 / ecom_qa_clean 2798 条 / ChineseEcomQA 1800 条
- 能做吗：本脚本即中文问答端到端评测
- 中文模型答英文题吗：配合 crosslingual_intent.py 的中英对照

口径：题目级语义等价（judge 判 0/1），与 rule 词面、跨语言意图口径隔离。
用法：python3 scripts/eval_chinese_qa.py [--limit N] [--sleep 0.1]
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

CASES = ROOT / "data/eval/real_ecom_eval.json"
OUT = ROOT / "reports/chinese_qa_evaluation.json"

GEN_SYSTEM = (
    "你是一名电商客服。用简洁的中文回答用户问题，不要编造未给出的信息。"
    "直接给出答案正文，不要角色标签、不要解释。"
)
JUDGE_SYSTEM = (
    "你是中文客服答案判分员。只输出 JSON：{\"ok\":0或1,\"reason\":\"一句话\"}。\n"
    "判定规则：候选答案与参考答案语义等价即 ok=1（措辞不同、同义词、语气词都算对）；\n"
    "关键信息错误、答非所问、编造信息、语义相反则 ok=0。"
)


def parse_judge(raw: str) -> tuple[int, str]:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        d = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            return 0, f"judge 非 JSON: {text[:80]}"
        d = json.loads(m.group(0))
    return int(bool(d.get("ok", 0))), str(d.get("reason", ""))[:200]


def main() -> int:
    ap = argparse.ArgumentParser(description="中文客服问答真模型评测")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--sleep", type=float, default=0.08)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    data = json.loads(CASES.read_text(encoding="utf-8"))
    cases = data["cases"]
    if args.limit:
        cases = cases[: args.limit]

    snapshot = configure_model_mode(
        (TENANT,), args.base_url, args.key_ref, args.model_name)
    results = []
    degraded = 0
    models: set[str] = set()
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        try:
            cfg = load_tenant_config(conn, TENANT)
        finally:
            conn.close()
        if cfg.get("gateway_mode") != "model":
            raise RuntimeError("租户非 model 模式，拒绝静默替身")
        for i, c in enumerate(cases, 1):
            if args.sleep:
                time.sleep(args.sleep)
            # 生成
            gen = model_generate(
                request_id=f"zhqa-gen-{uuid.uuid4().hex[:10]}",
                tenant_id=TENANT, config=cfg, system=GEN_SYSTEM,
                user_prompt=f"用户：{c['question']}", function="chinese_qa_gen",
            )
            if not gen.get("ok"):
                degraded += 1
                ans, jok, reason = f"DEGRADED {gen.get('degrade_reason')}", 0, "gen degraded"
            else:
                ans = (gen.get("answer") or "")[:500]
                if args.sleep:
                    time.sleep(args.sleep)
                jr = model_generate(
                    request_id=f"zhqa-judge-{uuid.uuid4().hex[:10]}",
                    tenant_id=TENANT, config=cfg, system=JUDGE_SYSTEM,
                    user_prompt=(f"用户问题：{c['question']}\n参考答案：{c['reference_answer']}\n"
                                 f"候选答案：{ans}\n请判定并输出 JSON。"),
                    function="chinese_qa_judge",
                )
                if not jr.get("ok"):
                    degraded += 1
                    jok, reason = 0, "judge degraded"
                else:
                    jok, reason = parse_judge(jr.get("answer") or "")
            for r in (gen,):
                if r.get("model_name"):
                    models.add(str(r["model_name"]))
            results.append({
                "case_id": c["case_id"], "question": c["question"],
                "reference": c["reference_answer"], "answer": ans,
                "ok": jok, "reason": reason,
            })
    finally:
        restore_model_mode(snapshot)

    correct = sum(r["ok"] for r in results)
    rep = {
        "name": "中文客服问答真模型评测（R-ECOM200）",
        "source": data["source"], "total": len(results), "correct": correct,
        "accuracy": round(correct / len(results), 4) if results else 0,
        "degraded_count": degraded, "model_names": sorted(models),
        "results": results,
        "boundary": [
            "R- 公开来源中文客服问答；与 S-/G- 隔离；非本 demo 真实生产流量。",
            "LLM judge 语义等价口径，与词面判据、跨语言意图口径不同，禁止混算。",
            "degraded 调用不计入正确率。",
        ],
    }
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"total={rep['total']} correct={correct} accuracy={rep['accuracy']} degraded={degraded}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
