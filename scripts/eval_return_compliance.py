#!/usr/bin/env python3
"""电商退换货合规评测（R-RET72，分层判据，可复算）。

模式：
- --mode reference：用评测集 answer_truth 作生成答案（判据自测，零网络）；
- --mode rule：用 apps.service.judge 四级规则 + 场景包作生成链路（零网络）；
- --mode model：经 /api/chat 真模型网关（需先起服务，本脚本不自动起）。

判据恒为 rule_proxy + structured_contract，不冒充 LLM judge。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.eval.rag_metrics import validate_denominator  # noqa: E402
from base.eval.return_compliance_judge import (  # noqa: E402
    aggregate_compliance, judge_compliance,
)
from apps.service.judge import load_pack, judge  # noqa: E402

CASES = ROOT / "data" / "external_sim" / "r_return_compliance_72.json"
PACK = ROOT / "apps" / "service" / "packs" / "retail_aftersales.json"
DB = ROOT / "data" / "tenants" / "retail_demo_1.db"
OUT = ROOT / "reports" / "return_compliance_evaluation.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rule_generate(question: str, pack: dict, db) -> dict:
    """四级规则替身生成（不接模型，用于判据/检索链路自检）。"""
    r = judge(question, pack, db)
    return {"answer": r["answer"], "refused": r["status"] == "escalated"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["reference", "rule"], default="reference")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    payload = json.loads(CASES.read_text(encoding="utf-8"))
    cases = payload["cases"]
    validate_denominator(cases)
    if args.limit:
        cases = cases[: args.limit]

    pack = load_pack(str(PACK))
    con = sqlite3.connect(str(DB))
    results = []
    for c in cases:
        if args.mode == "reference":
            answer = c["answer_truth"]
        else:
            answer = rule_generate(c["question"], pack, con)["answer"]
        r = judge_compliance(c, answer)
        r["case_id"] = c["case_id"]
        r["kind"] = c["kind"]
        r["answer"] = answer
        results.append(r)
    con.close()

    report = {
        "name": "R-RET72 电商退换货合规评测",
        "generated_at": "2026-12-01",
        "evaluator": "scripts/eval_return_compliance.py",
        "mode": args.mode,
        "judge": "rule_proxy + structured_contract（不冒充 LLM judge）",
        "boundary": [
            "公开法规转录 + 合成问答，非真实客服会话，不构成法律意见",
            "测条款定位与合规裁决一致性，不代表法律合规审计",
            "rule 轨为 demo 规则替身，非生成模型；model 轨需显式起服务",
            "R-RET 分母与 S-/G- 隔离，可复用 rag_metrics.validate_denominator",
        ],
        "source_hashes": {
            "cases": sha256(CASES),
            "rubric_module": sha256(ROOT / "base" / "eval" / "return_compliance_judge.py"),
            "pack": sha256(PACK),
        },
        "summary": aggregate_compliance(results),
        "results": results,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False))
    print(f"report -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
