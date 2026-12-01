#!/usr/bin/env python3
"""三段合规集评测：reference / rule 两轨（可选 split 过滤、limit 冒烟）。

- reference：用 answer_truth 作生成答案，验证判据自洽（零网络）；
- rule：用 apps.service.judge 四级规则替身生成（零网络，量化行业能力缺口）；
- model 轨不在本脚本：真模型需显式起服务并经真模型端到端脚本，不冒充。

判据恒为 rule_proxy + structured_contract。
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

CASES = ROOT / "data" / "external_sim" / "r_compliance_splits.json"
PACK = ROOT / "apps" / "service" / "packs" / "retail_aftersales.json"
DB = ROOT / "data" / "tenants" / "retail_demo_1.db"
OUT = ROOT / "reports" / "compliance_splits_evaluation.json"


def out_path(mode: str) -> Path:
    return ROOT / "reports" / f"compliance_splits_evaluation_{mode}.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["reference", "rule"], default="reference")
    ap.add_argument("--split", choices=["train", "val", "test"], default="")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    payload = json.loads(CASES.read_text(encoding="utf-8"))
    splits = payload["splits"]
    targets = [args.split] if args.split else ["train", "val", "test"]

    pack = load_pack(str(PACK))
    con = sqlite3.connect(str(DB))
    summary_by_split = {}
    results = []
    for split in targets:
        cases = list(splits[split])
        validate_denominator(cases)
        if args.limit:
            cases = cases[: args.limit]
        rs = []
        for c in cases:
            if args.mode == "reference":
                answer = c["answer_truth"]
            else:
                answer = judge(c["question"], pack, con)["answer"]
            r = judge_compliance(c, answer)
            r["case_id"] = c["case_id"]
            r["split"] = split
            r["kind"] = c["kind"]
            r["answer"] = answer
            rs.append(r)
        results.extend(rs)
        summary_by_split[split] = aggregate_compliance(rs)

    con.close()
    report = {
        "name": "R-CMP 三段合规集评测",
        "generated_at": "2026-12-01",
        "evaluator": "scripts/eval_compliance_splits.py",
        "mode": args.mode,
        "judge": "rule_proxy + structured_contract（不冒充 LLM judge）",
        "boundary": [
            "公开法规转录 + 合成问法，非真实客服会话，不构成法律意见",
            "JDDC 真实问法只作表述素材，其回复不作真值",
            "rule 轨为 demo 规则替身，非生成模型；model 轨需显式起服务",
            "按主条款分组切分，同条款不跨 split；R- 分母与 S-/G- 隔离",
        ],
        "source_hashes": {
            "cases": sha256(CASES),
            "rubric_module": sha256(ROOT / "base" / "eval" / "return_compliance_judge.py"),
            "pack": sha256(PACK),
        },
        "summary_by_split": summary_by_split,
        "summary": aggregate_compliance(results),
        "results": results,
    }
    target = out_path(args.mode)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary_by_split, ensure_ascii=False))
    print(f"report -> {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
