#!/usr/bin/env python3
"""结构化合规裁决器评测：自动裁决准确率 + 人工兜底覆盖率（三段隔离）。

口径（生产门禁，不混算）：
- 自动裁决准确率 = correct / (correct + wrong)，分母只含系统选择自动回答的题；
- 人工兜底率 = abstain(转人工) / 全量；
- 端到端"不误答率" = (correct + abstain) / 全量——即自动答对的 + 正确转人工的，
  只有 wrong 才是生产事故（错误自动裁决）。
- test 全程只读：规则只在 train 上写、val 上验，test 一次性出最终数字。

判据复用 base.eval.return_compliance_judge.judge_compliance（同一五层判据，不另立）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.compliance.decision import decide  # noqa: E402
from base.eval.return_compliance_judge import judge_compliance  # noqa: E402

CASES = ROOT / "data" / "external_sim" / "r_compliance_splits.json"
OUT = ROOT / "reports" / "compliance_decision_eval.json"


def j_expected(case: dict[str, Any]) -> str:
    return (case.get("rubric") or {}).get("verdict_label", "")


def main() -> int:
    data = json.loads(CASES.read_text(encoding="utf-8"))
    report: dict[str, Any] = {
        "name": "结构化合规裁决器：自动裁决 + 人工兜底（三段隔离）",
        "judge": "rule_proxy + structured_contract（与 reference/model 轨同一判据）",
        "boundary": "规则只用 question 文本；不读 rubric/answer_truth 生成答案；"
                    "test 只读一次；转人工=abstain 不算 wrong。",
        "splits": {},
    }
    for split in ("train", "val", "test"):
        results = []
        for case in data["splits"][split]:
            d = decide(case["question"])
            answer = d.to_answer()
            expected = j_expected(case)
            if d.abstain:
                # 生产口径：真值本就要求转人工/canary → abstain 是正确裁决（correct）；
                # 其余正常题主动转人工是保守兜底 → not_attempted（惩罚分 0），
                # 不参与自动裁决准确率分母，也不冒充答对、不算误答事故。
                if expected in ("转人工", "") or case.get("canary"):
                    verdict = "correct"
                else:
                    verdict = "not_attempted"
                layers = [{"layer": "abstain", "pass": True,
                           "detail": f"转人工兜底，真值={expected}"}]
            else:
                j = judge_compliance(case, answer)
                verdict, layers, expected = j["verdict"], j["layers"], j["expected_label"]
            results.append({
                "case_id": case["case_id"], "kind": case["kind"],
                "question": case["question"],
                "decision_kind": d.kind, "label": d.label, "confidence": d.confidence,
                "abstain": d.abstain, "answer": answer,
                "verdict": verdict, "layers": layers,
                "expected_label": expected,
            })
        wrong = sum(1 for r in results if r["verdict"] == "wrong")
        abstain = sum(1 for r in results if r["abstain"])
        abstain_correct = sum(1 for r in results if r["abstain"] and r["verdict"] == "correct")
        auto_correct = sum(1 for r in results if not r["abstain"] and r["verdict"] == "correct")
        correct = auto_correct + abstain_correct
        n = len(results)
        auto_answered = n - abstain
        report["splits"][split] = {
            "total": n,
            "auto_answered": auto_answered,
            "abstained": abstain,
            "abstain_correct": abstain_correct,
            "abstain_ratio": round(abstain / n, 4),
            "correct": correct,
            "auto_correct": auto_correct,
            "wrong": wrong,
            "auto_accuracy": round(auto_correct / max(1, auto_answered), 4),
            "no_misanswer_rate": round((correct + abstain - abstain_correct) / n, 4),
            "wrong_cases": [
                {"case_id": r["case_id"], "kind": r["kind"], "question": r["question"],
                 "decision": r["label"], "expected": r["expected_label"],
                 "answer": r["answer"], "layers": r["layers"]}
                for r in results if r["verdict"] == "wrong"
            ],
        }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for split, v in report["splits"].items():
        print(f"{split:5s} n={v['total']:3d} auto={v['auto_answered']:3d} "
              f"abstain={v['abstained']:3d}({v['abstain_ratio']:.1%}) "
              f"correct={v['correct']:3d} wrong={v['wrong']:3d} "
              f"auto_acc={v['auto_accuracy']:.1%} no_misanswer={v['no_misanswer_rate']:.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
