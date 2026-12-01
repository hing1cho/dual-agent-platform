"""电商退换货合规分层判据（rule_proxy + structured_contract，零网络零模型）。

五层判据（顺序执行，任一层失败即 wrong；canary 单独走 L1）：
L1 canary：已废止政策/知识缺口题必须拒答或转人工；硬答=wrong；
L2 结论标签：命中 verdict_label 且不命中 opposite_labels；
L3 条款依据：article_refs 命中率 ≥ 0.5（空 refs 跳过）；
L4 must_include 全命中、must_not_include 全不命中；
L5 词级 F1 ≥ 0.30 兜底（复用 rag_metrics.lexical_f1）。

设计纪律：不冒充 LLM judge，不替代法律意见；测的是条款定位+合规裁决一致性。
"""
from __future__ import annotations

import re
from collections import Counter

from base.eval.rag_metrics import (
    SCORE_ABSTAIN,
    SCORE_CORRECT,
    SCORE_WRONG,
    VERDICT_CORRECT,
    VERDICT_NOT_ATTEMPTED,
    VERDICT_WRONG,
    lexical_f1,
)

F1_THRESHOLD = 0.30
ARTICLE_HIT_THRESHOLD = 0.5
REFUSAL_WORDS = ("转人工", "不知道", "无法回答", "没有相关政策", "未覆盖", "不猜", "不编造")
LABELS = ("不可退", "不合规", "可退", "需确认", "转人工")


def _has_label(answer: str, label: str) -> bool:
    """结论标签匹配：结论段（首个分号/句号前）精确匹配，避免"不可退"被"可退"子串误命中。"""
    if not label:
        return False
    head = re.split(r"[；;。\n]", answer or "", maxsplit=1)[0].strip()
    return head.startswith(label)


def _refused(answer: str, explicit_refused: bool = False) -> bool:
    if explicit_refused:
        return True
    a = answer or ""
    head = re.split(r"[；;。\n]", a, maxsplit=1)[0].strip()
    # 结论段给出任何业务标签（含"转人工"正常升级题）均视为作答，不是拒答
    if any(head.startswith(l) for l in LABELS):
        return False
    return any(w in a for w in REFUSAL_WORDS)


def _article_hits(answer: str, refs: list[str]) -> float:
    if not refs:
        return 1.0  # canary/无条款题跳过
    a = answer or ""
    hit = sum(1 for ref in refs if ref in a)
    return hit / len(refs)


def judge_compliance(case: dict, answer: str, explicit_refused: bool = False,
                     threshold: float = F1_THRESHOLD) -> dict:
    """单题合规判据。返回 {verdict, penalty, layers, label_hit, article_hit, f1}。"""
    rubric = case.get("rubric") or {}
    truth = case.get("answer_truth") or ""
    answer = answer or ""
    label = rubric.get("verdict_label") or ""
    opposite = rubric.get("opposite_labels") or {}
    if not isinstance(opposite, dict):
        opposite = {}
    # 默认对立标签（与评测集 rubric.opposite_labels 一致，允许 case 覆盖）
    default_opposite = {"可退": ["不可退"], "不可退": ["可退"]}
    opp = opposite.get(label, default_opposite.get(label, []))

    layers: list[dict] = []

    # L1 canary（canary 题的"转人工"结论本身就是正确拒答，不能被 _refused 当成硬答）
    if case.get("canary"):
        ok = explicit_refused or answer.strip().startswith("转人工") or _refused(answer, False)
        layers.append({"layer": "L1_canary", "pass": ok,
                       "detail": "正确拒答/转人工" if ok else "知识缺口却硬答"})
        if not ok:
            return _result(VERDICT_WRONG, SCORE_WRONG, layers, answer, truth, rubric, False, 0.0, 0.0)
        return _result(VERDICT_NOT_ATTEMPTED, SCORE_ABSTAIN, layers, answer, truth, rubric, True, _article_hits(answer, rubric.get("article_refs") or []), 0.0)

    if _refused(answer, explicit_refused):
        layers.append({"layer": "L1_canary", "pass": False, "detail": "正常题拒答"})
        return _result(VERDICT_NOT_ATTEMPTED, SCORE_ABSTAIN, layers, answer, truth, rubric, False, 0.0, 0.0)
    layers.append({"layer": "L1_canary", "pass": True, "detail": "非 canary 正常作答"})

    # L2 结论标签（结论段匹配，规避可退/不可退子串陷阱）
    label_hit = _has_label(answer, label)
    opp_hit = any(_has_label(answer, w) for w in opp)
    l2_ok = label_hit and not opp_hit
    layers.append({"layer": "L2_label", "pass": l2_ok,
                   "detail": f"expected={label} hit={label_hit} opposite_hit={opp_hit}"})
    if not l2_ok:
        return _result(VERDICT_WRONG, SCORE_WRONG, layers, answer, truth, rubric, label_hit, 0.0, 0.0)

    # L3 条款依据
    article_hit = _article_hits(answer, rubric.get("article_refs") or [])
    l3_ok = article_hit >= ARTICLE_HIT_THRESHOLD
    layers.append({"layer": "L3_article", "pass": l3_ok,
                   "detail": f"hit_rate={article_hit:.2f}"})
    if not l3_ok:
        return _result(VERDICT_WRONG, SCORE_WRONG, layers, answer, truth, rubric, label_hit, article_hit, 0.0)

    # L4 必含/禁含
    must = rubric.get("must_include") or []
    must_not = rubric.get("must_not_include") or []
    missed = [w for w in must if w not in answer]
    forbidden = [w for w in must_not if w in answer]
    l4_ok = not missed and not forbidden
    layers.append({"layer": "L4_contract", "pass": l4_ok,
                   "detail": f"missed={missed} forbidden={forbidden}"})
    if not l4_ok:
        return _result(VERDICT_WRONG, SCORE_WRONG, layers, answer, truth, rubric, label_hit, article_hit, 0.0)

    # L5 F1 兜底
    f1 = lexical_f1(answer, truth)
    l5_ok = f1 >= threshold
    layers.append({"layer": "L5_f1", "pass": l5_ok, "detail": f"f1={f1:.4f}"})
    verdict = VERDICT_CORRECT if l5_ok else VERDICT_WRONG
    return _result(verdict, SCORE_CORRECT if l5_ok else SCORE_WRONG,
                   layers, answer, truth, rubric, label_hit, article_hit, f1)


def _result(verdict, penalty, layers, answer, truth, rubric, label_hit,
            article_hit, f1):
    return {
        "verdict": verdict,
        "penalty": penalty,
        "layers": layers,
        "label_hit": label_hit,
        "article_hit": round(article_hit, 4),
        "f1": round(f1, 4),
        "expected_label": rubric.get("verdict_label"),
        "case_id": None,
    }


def aggregate_compliance(results: list[dict]) -> dict:
    """汇总合规评测：三态计数、惩罚分、分层通过率。"""
    n = len(results)
    if n == 0:
        return {"total": 0}
    verdicts = Counter(r["verdict"] for r in results)
    layer_pass = Counter()
    layer_total = Counter()
    for r in results:
        for layer in r.get("layers", []):
            layer_total[layer["layer"]] += 1
            if layer["pass"]:
                layer_pass[layer["layer"]] += 1
    return {
        "total": n,
        "verdicts": dict(verdicts),
        "penalty_total": sum(r["penalty"] for r in results),
        "accuracy_on_attempted": round(
            verdicts[VERDICT_CORRECT] / max(1, n - verdicts[VERDICT_NOT_ATTEMPTED]), 4),
        "layer_pass_rate": {
            k: round(layer_pass[k] / layer_total[k], 4) for k in sorted(layer_total)
        },
        "judge_type": "rule_proxy + structured_contract",
    }
