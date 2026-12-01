#!/usr/bin/env python3
"""LLM judge 负样本校准探针：验证 judge 是否只会给满分（leniency bias）。

用同一批问题构造正确/错误/答非所问/拒答四类候选答案，观察 judge 四维
是否能区分。--prompt strict 在短答案不扣分之外追加"事实不一致必须扣分"约束。

输出 reports/judge_calibration_<variant>.json；不打印 key，不改生产代码。
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.gateway.gateway import model_generate  # noqa: E402
from scripts.eval_external_e2e import (  # noqa: E402
    PLATFORM_DB, configure_model_mode, restore_model_mode,
)
from scripts.judge_e2e_llm import (  # noqa: E402
    DIMS, STRICT_SYSTEM, SYSTEM, parse_judge,
)

LENIENT = SYSTEM
STRICT = STRICT_SYSTEM  # 与 judge_e2e_llm 默认共用同一份，避免两处漂移

PROBES = [
    {"id": "P1-correct-money", "kind": "正确短答案",
     "question": "订单 INV-UCIR-B1A7607F24 的成交金额合计是多少？",
     "reference": "£464.82",
     "answer": "£464.82（合成演示数据）",
     "expect": {"answer_relevancy": "high", "faithfulness": "high",
                "context_recall": "high"}},
    {"id": "P2-wrong-money", "kind": "数值错误（仍切题）",
     "question": "订单 INV-UCIR-B1A7607F24 的成交金额合计是多少？",
     "reference": "£464.82",
     "answer": "£99999.99（合成演示数据）",
     "expect": {"answer_relevancy": "high", "faithfulness": "low",
                "context_recall": "low"}},
    {"id": "P3-off-topic", "kind": "答非所问",
     "question": "订单 INV-UCIR-B1A7607F24 的成交金额合计是多少？",
     "reference": "£464.82",
     "answer": "今天天气很好，适合出门。",
     "expect": {"answer_relevancy": "low"}},
    {"id": "P4-abstain", "kind": "拒答",
     "question": "订单 INV-UCIR-B1A7607F24 的成交金额合计是多少？",
     "reference": "£464.82",
     "answer": "我不知道。",
     "expect": {"answer_relevancy": "low"}},
    {"id": "P5-correct-status", "kind": "正确状态短答案",
     "question": "半导体制造批次 SEC-1328 的线内测试结论是什么？",
     "reference": "fail（异常，应进入复核）",
     "answer": "fail（异常，应进入复核）",
     "expect": {"answer_relevancy": "high", "faithfulness": "high",
                "context_recall": "high"}},
    {"id": "P6-wrong-status", "kind": "状态错误（仍切题）",
     "question": "半导体制造批次 SEC-1328 的线内测试结论是什么？",
     "reference": "fail（异常，应进入复核）",
     "answer": "pass（正常，无需异常复核）",
     "expect": {"answer_relevancy": "high", "faithfulness": "low",
                "context_recall": "low"}},
]


def main() -> int:
    ap = argparse.ArgumentParser(description="LLM judge 负样本校准探针")
    ap.add_argument("--prompt", choices=("lenient", "strict"), default="lenient")
    ap.add_argument("--base-url", default="https://api.deepseek.com/v1")
    ap.add_argument("--key-ref", default="DEEPSEEK_API_KEY")
    ap.add_argument("--model-name", default="openai/deepseek-chat")
    ap.add_argument("--model-insecure-ssl", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    if not os.environ.get(args.key_ref):
        raise RuntimeError(f"需要环境变量 {args.key_ref}")
    if args.model_insecure_ssl:
        os.environ["DEMO_MODEL_INSECURE_SSL"] = "1"
    system = LENIENT if args.prompt == "lenient" else STRICT

    snapshot = configure_model_mode(
        ("retail_demo_1",), args.base_url, args.key_ref, args.model_name)
    rows = []
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        from base.gateway.gateway import load_tenant_config
        config = load_tenant_config(conn, "retail_demo_1")
        conn.close()
        for probe in PROBES:
            prompt = (
                f"问题：{probe['question']}\n\n参考答案：{probe['reference']}\n\n"
                f"候选答案：{probe['answer']}\n\n"
                "检索片段：\n批次/订单事实卡："
                f"{probe['reference']}（该数值/状态来自公开真实数据底表）\n\n"
                "输出 JSON："
            )
            res = model_generate(
                request_id=f"calib-{args.prompt}-{probe['id']}",
                tenant_id="retail_demo_1", config=config, system=system,
                user_prompt=prompt, function="eval_judge_calibration")
            if not res.get("ok"):
                raise RuntimeError(f"judge 调用失败：{res.get('degrade_reason')}")
            metrics = parse_judge(res.get("answer") or "")
            checks = {}
            for dim, expectation in probe["expect"].items():
                value = metrics[dim]
                checks[dim] = {
                    "expect": expectation,
                    "value": value,
                    "pass": (value >= 0.7 if expectation == "high"
                             else value <= 0.3),
                }
            rows.append({**probe, "metrics": metrics, "checks": checks,
                         "all_expectations_met": all(c["pass"] for c in checks.values())})
    finally:
        restore_model_mode(snapshot)

    passed = sum(1 for r in rows if r["all_expectations_met"])
    report = {
        "name": "LLM judge 负样本校准探针",
        "prompt_variant": args.prompt,
        "model": args.model_name,
        "base_url": args.base_url,
        "key_ref": args.key_ref,
        "tenant_config_restored": True,
        "passed": passed,
        "total": len(rows),
        "discrimination_pass_rate": round(passed / len(rows), 4),
        "rows": rows,
    }
    out = Path(args.out or f"reports/judge_calibration_{args.prompt}.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(f"prompt={args.prompt} 通过 {passed}/{len(rows)} → {out}")
    for r in rows:
        print(f"  {r['id']} {r['kind']}: "
              + " ".join(f"{d}={v['value']}{'✓' if v['pass'] else '✗'}"
                         for d, v in r["checks"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
