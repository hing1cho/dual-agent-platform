#!/usr/bin/env python3
"""A 评测纯函数层（A M3 T09 自纠拆分：run_eval_factory.py 超 check_health 400 行
上限——check_health files_over_400=0 仓库健康规则不削弱，纯函数面独立成模块）。

承载逐题比对/三指标/阈值门（specs/a-m3-qa-eval S6 全语义，单测
tests/factory/test_run_eval_factory.py 钉死；runner 经 re-export 兼容
R.compare_case/R.compute_metrics 引用形状）。零出站/零 IO（纯函数+常量）。

三指标（S6）：各带 n 与分母定义；误拒率反向指标成对在场。
引用正确率分母=答出题数（可答题中被答出者）；拒答率分母=应拒答题数；
误拒率分母=可答题数。A-EVAL60（仓内）与 G-A60（仓外黄金集）、CWRU-EXT20（公开集）
分母不得互用（S100/G-B100 命名纪律先例）。答出题数为 0（全误拒）→引用正确率
如实 0.0（不假绿不除零崩）；应拒答题数为 0（公开集形态）→拒答率 None→报告 N/A。
"""

EXPECTED_CASES = 60
THRESH_CITATION = 0.95   # 阈值表 #19 provisional（仓内 A-EVAL60 实测，复冻待 G-A60）
THRESH_REFUSAL = 0.90    # 阈值表 #19 provisional（同上）
# 审计步序双常量（A M4-1 T09 严格化同步，specs/a-m4-1-cpq S9+CHANGE-PLAN-A4-CPQ-v1
# ②：D-A2 解除=方案 B——答出收尾 metered/拒答收尾 responded；compare_case 按
# expected_status 分支，错配即红）
ANSWERED_STEPS = ["received", "judged", "retrieved", "metered"]
REFUSED_STEPS = ["received", "judged", "retrieved", "responded"]


def _doc_ids(cits) -> list:
    """citations → doc_id 列表（兼容 dict 形状与单测字符串形状的归一）。"""
    return [c["doc_id"] if isinstance(c, dict) else str(c) for c in (cits or [])]


def compare_case(cid, exp, body, st, steps):
    """逐题比对（S6）：status/refused/citations+审计步序+拒答 ticket_id+桩标注。"""
    errs = []
    if st != 200:
        return [f"http {st}（{(body.get('error') or {}).get('code')}）"]
    if body.get("status") != exp["expected_status"] or \
            bool(body.get("refused")) != exp["expected_refused"]:
        errs.append(f"status/refused 期望 {exp['expected_status']}/"
                    f"{exp['expected_refused']} 实际 {body.get('status')}/"
                    f"{body.get('refused')}")
    if exp["expected_status"] == "resolved":
        cits = _doc_ids(body.get("citations"))
        if not cits:
            errs.append("citations 空（答出必带引用，FR-A04）")
        elif set(cits) != set(exp["expected_citations"]):
            errs.append(f"citation 集合不符 期望 {exp['expected_citations']} "
                        f"实际 {cits}")
    else:
        if _doc_ids(body.get("citations")) != []:
            errs.append("拒答 citations 应为空")
        if not body.get("ticket_id"):
            errs.append("ticket_id 缺失（拒答建单，S3）")
    expected_steps = (ANSWERED_STEPS if exp["expected_status"] == "resolved"
                      else REFUSED_STEPS)
    if steps != expected_steps:
        errs.append(f"审计步序不符 期望 {expected_steps} 实际 {steps}")
    if body.get("mode") != "rule_stand_in" or body.get("synthetic") is not True:
        errs.append("桩标注缺失（mode/synthetic，铁律 9/1）")
    return errs


def citation_verdict(truth: dict, predicted: dict) -> dict:
    """引用判定单一口径（S6：base/eval/golden.citation_compare 复用不重写）。"""
    from base.eval.golden import citation_compare
    return citation_compare(truth, predicted)


def compute_metrics(results: list) -> dict:
    """三指标（S6）：各带 n 与分母定义；误拒率反向指标成对在场（语义见模块头）。"""
    answerable = [r for r in results if r["expected_status"] == "resolved"]
    refused_expected = [r for r in results if r["expected_status"] == "unresolved"]
    answered = [r for r in answerable if r["refused"] is False]
    acc = (sum(1 for r in answered
               if set(r.get("citations") or []) == set(r["expected_citations"]))
           / len(answered)) if answered else 0.0
    refusal_rate = (sum(1 for r in refused_expected if r["refused"] is True)
                    / len(refused_expected)) if refused_expected else None
    false_refusal = (sum(1 for r in answerable if r["refused"] is True)
                     / len(answerable)) if answerable else 0.0
    return {"citation_accuracy": {"value": acc, "n": len(answered),
                                  "denominator": "分母=答出题数（可答题中被答出者；不与 G-A60 互用）"},
            "refusal_rate": {"value": refusal_rate, "n": len(refused_expected),
                             "denominator": "分母=应拒答题数（A-EVAL60 unresolved 题）"},
            "false_refusal_rate": {"value": false_refusal, "n": len(answerable),
                                   "denominator": "分母=可答题数（A-EVAL60 resolved 题；反向指标，无冻结设计值）"}}


def format_report(metrics: dict, title: str = None) -> str:
    """指标报告（S2/S6 措辞铁律：规则替身基线（非模型判定）+provisional 在场）；
    n=0 分母（如公开集无应拒答题）→ N/A 如实展示（不填估计值）。"""
    lines = [title or ("A-EVAL60 指标报告（仓内合成评测集；规则替身基线（非模型判定），"
                       "provisional，复冻待 G-A60 黄金集标注）")]
    labels = {"citation_accuracy": "引用正确率", "refusal_rate": "拒答率",
              "false_refusal_rate": "误拒率（反向指标，成对展示）"}
    for key, label in labels.items():
        m = metrics[key]
        if m["n"] == 0 and m["value"] is None:
            lines.append(f"  {label}：N/A（n=0，{m['denominator']}——本集无该类题）")
        else:
            lines.append(f"  {label}：{m['value']:.2%}（n={m['n']}，"
                         f"{m['denominator']}）")
    return "\n".join(lines)


def threshold_gate(metrics: dict) -> bool:
    """阈值门（#19 provisional）：引用正确率 ≥0.95 且 拒答率 ≥0.90；
    误拒率仅观测展示无冻结设计值（变更单②）；n=0 指标（None）=门不通过
    （fail-safe，不假绿）。"""
    acc = metrics["citation_accuracy"]["value"]
    ref = metrics["refusal_rate"]["value"]
    return (acc is not None and acc >= THRESH_CITATION
            and ref is not None and ref >= THRESH_REFUSAL)
