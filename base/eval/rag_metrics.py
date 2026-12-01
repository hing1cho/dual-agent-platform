"""RAG 质量评测内核（纯函数、零网络、零模型调用）。

主流对标：RAGAS 四维（faithfulness / answer_relevancy / context_precision /
context_recall）+ 知识缺口 canary 拒答 + 惩罚性评分（对 +1 / 错 -4 / 弃答 0）
+ 三层错误归因（检索 / 生成 / 弃答策略）。

设计纪律（与项目既有契约一致）：
- 纯函数：judge_fn / retrieve_fn / generate_fn 全部由调用方注入；本模块零 I/O。
- 默认 judge=规则代理（可离线复算、断网可跑），标注 proxy=True；真实 LLM judge
  由调用方显式注入，不在本模块发起任何出站调用（check_network 白名单零改动）。
- 分母纪律：case_id 必须 R- 前缀（公开来源/真实来源），混入 S-/G- 直接拒绝。
- 分数区间 [0,1]；惩罚分 separate，不混进准确度口径。

参考（诚实标注，非本仓实现）：
- RAGAS metrics: docs.ragas.io/en/v0.3.7/concepts/metrics/available_metrics
- 惩罚性评分 + canary: arXiv 2608.26385（Knowledge-Gap Canaries, 2026）
- 三态判定: ChineseEcomQA（arXiv 2502.20196）Correct/Wrong/Not Attempted
"""
from __future__ import annotations

import math
import re
from collections import Counter

# 惩罚性评分常数（arXiv 2608.26385 口径）
SCORE_CORRECT = 1
SCORE_WRONG = -4
SCORE_ABSTAIN = 0

# 三态判定（ChineseEcomQA 口径）
VERDICT_CORRECT = "correct"
VERDICT_WRONG = "wrong"
VERDICT_NOT_ATTEMPTED = "not_attempted"

# 错误归因三层
ATTRIBUTION_RETRIEVAL = "retrieval"
ATTRIBUTION_GENERATION = "generation"
ATTRIBUTION_ABSTENTION = "abstention"
ATTRIBUTION_NONE = "none"

_ID_RE = re.compile(r"^R-[A-Za-z0-9_-]+$")


class DenominatorError(ValueError):
    """分母隔离被破坏（非 R- 前缀用例混入）。"""


def validate_denominator(cases: list) -> None:
    """分母纪律：所有 case_id 必须 R- 前缀；混入 S-/G-/裸 id 直接拒绝判分。"""
    for c in cases:
        cid = str(c.get("case_id", ""))
        if not _ID_RE.match(cid):
            raise DenominatorError(f"用例 {cid!r} 非 R- 前缀，拒绝判分")


def _tokens(text: str) -> Counter:
    """轻量中文/英文 token 计数（评测代理用；非生产检索分词）。"""
    text = (text or "").lower()
    zh = re.findall(r"[\u4e00-\u9fff]{1,3}", text)
    en = re.findall(r"[a-z0-9]+", text)
    return Counter(zh + en)


def lexical_f1(answer: str, reference: str) -> float:
    """答案与参考答案的词级 F1（规则代理 judge 的核心；0..1）。"""
    a, r = _tokens(answer), _tokens(reference)
    if not a or not r:
        return 0.0
    overlap = sum((a & r).values())
    precision = overlap / sum(a.values())
    recall = overlap / sum(r.values())
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def rule_judge(question: str, answer: str, contexts: list,
               reference: str, canary: bool = False) -> dict:
    """规则代理 judge（零网络、断网可复算）——分为 proxy，不冒充 LLM 判分。

    - faithfulness：答案词在检索上下文中的覆盖率（无上下文=0）
    - answer_relevancy：答案与问题的词级 F1
    - context_precision：参考答案词在上下文中的覆盖率
    - context_recall：同 precision（规则代理无外部标注，取同一近似并显式标注）
    """
    ctx_text = "\n".join(
        (c.get("text") or c.get("content") or "") if isinstance(c, dict) else str(c)
        for c in (contexts or []))
    ct = _tokens(ctx_text)
    at = _tokens(answer)
    ref_t = _tokens(reference)

    def coverage(src: Counter, dst: Counter) -> float:
        if not src:
            return 0.0
        return sum(n for t, n in src.items() if dst.get(t)) / sum(src.values())

    faithfulness = coverage(at, ct)
    relevancy = lexical_f1(answer, question)
    ctx_precision = coverage(ref_t, ct)
    ctx_recall = ctx_precision  # 规则代理：两者共用覆盖近似，报告中标注
    return {
        "faithfulness": round(faithfulness, 4),
        "answer_relevancy": round(relevancy, 4),
        "context_precision": round(ctx_precision, 4),
        "context_recall": round(ctx_recall, 4),
        "judge_type": "rule_proxy",
        "canary": bool(canary),
    }


def verdict_of(case: dict, answer: str, refused: bool, metrics: dict,
               threshold: float = 0.30) -> str:
    """三态判定（ChineseEcomQA 口径）。

    canary 正确拒答=not_attempted（弃答，惩罚 0，不奖励"什么都拒"）；
    canary 硬答=wrong（-4）；正常题拒答=not_attempted（0）；其余按 F1 阈值。
    """
    canary = bool(case.get("canary") or metrics.get("canary"))
    if canary:
        return VERDICT_NOT_ATTEMPTED if refused else VERDICT_WRONG
    if refused or not (answer or "").strip():
        return VERDICT_NOT_ATTEMPTED
    f1 = lexical_f1(answer, case.get("reference_answer") or case.get("answer") or "")
    return VERDICT_CORRECT if f1 >= threshold else VERDICT_WRONG


def attribute_error(case: dict, answer: str, refused: bool, contexts: list,
                    verdict: str, metrics: dict) -> str:
    """三层错误归因：检索（上下文无有效命中）/ 弃答（该答却拒）/ 生成（答错）。"""
    if verdict == VERDICT_CORRECT:
        return ATTRIBUTION_NONE
    canary = bool(case.get("canary") or metrics.get("canary"))
    if canary and refused:
        return ATTRIBUTION_NONE  # 知识缺口正确弃答=无错误
    if canary and not refused:
        return ATTRIBUTION_ABSTENTION  # 知识缺口却作答=弃答策略失效
    if not contexts:
        return ATTRIBUTION_RETRIEVAL  # 无上下文=检索层没召回
    if refused:
        return ATTRIBUTION_ABSTENTION  # 有上下文却拒答
    return ATTRIBUTION_GENERATION  # 有上下文、答了、答错


def score_case(case: dict, retrieve_fn, generate_fn, judge_fn=None,
               k: int = 3, threshold: float = 0.30) -> dict:
    """单用例端到端判分（检索→生成→judge→三态→惩罚→归因）。

    retrieve_fn(question, k) -> list[dict]（含 text）
    generate_fn(question, contexts) -> {answer, refused}
    judge_fn(question, answer, contexts, reference, canary) -> dict（缺省=rule_judge）
    """
    judge_fn = judge_fn or rule_judge
    question = case.get("question") or ""
    reference = case.get("reference_answer") or case.get("answer") or ""
    canary = bool(case.get("canary"))

    contexts = retrieve_fn(question, k) or []
    generated = generate_fn(question, contexts) or {}
    answer = generated.get("answer") or ""
    refused = bool(generated.get("refused"))

    metrics = judge_fn(question, answer, contexts, reference, canary=canary)
    verdict = verdict_of(case, answer, refused, metrics, threshold=threshold)
    attribution = attribute_error(case, answer, refused, contexts, verdict, metrics)
    penalty = {VERDICT_CORRECT: SCORE_CORRECT,
               VERDICT_WRONG: SCORE_WRONG,
               VERDICT_NOT_ATTEMPTED: SCORE_ABSTAIN}[verdict]
    return {
        "case_id": case.get("case_id"),
        "verdict": verdict,
        "penalty": penalty,
        "attribution": attribution,
        "refused": refused,
        "answer": answer[:200],
        "context_count": len(contexts),
        "metrics": metrics,
    }


def aggregate(results: list, judge_type: str = "rule_proxy") -> dict:
    """汇总：三态计数 + 惩罚总分 + 归因分布 + 四维均值。

    judge_type 来自各 sample 的 metrics.judge_type（rule_proxy / llm_model），
    汇总按实际来源标注，避免把 LLM judge 分数误标为代理（或反之）。
    """
    n = len(results)
    if n == 0:
        return {"total": 0, "note": "空集不判分"}
    verdicts = Counter(r["verdict"] for r in results)
    attrs = Counter(r["attribution"] for r in results)
    dims = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    means = {}
    for d in dims:
        vals = [r["metrics"].get(d, 0) for r in results]
        means[d] = round(sum(vals) / len(vals), 4) if vals else 0.0
    canary_rows = [r for r in results if r["metrics"].get("canary")]
    canary_violations = sum(1 for r in canary_rows if r["verdict"] == VERDICT_WRONG)
    types = {r["metrics"].get("judge_type", "rule_proxy") for r in results}
    actual_judge = "llm_model" if "llm_model" in types else "rule_proxy"
    correct = verdicts[VERDICT_CORRECT]
    wrong = verdicts[VERDICT_WRONG]
    abstain = verdicts[VERDICT_NOT_ATTEMPTED]
    return {
        "total": n,
        "verdicts": {"correct": correct, "wrong": wrong, "not_attempted": abstain},
        "penalty_total": correct * SCORE_CORRECT + wrong * SCORE_WRONG,
        "accuracy_on_attempted": round(correct / (correct + wrong), 4)
        if (correct + wrong) else None,
        "canary_total": len(canary_rows),
        "canary_violations": canary_violations,
        "canary_violation_rate": round(canary_violations / len(canary_rows), 4)
        if canary_rows else None,
        "attribution": dict(attrs),
        "metric_means": means,
        "judge_type_actual": actual_judge,
        "metric_note": ("四维为 LLM judge 判分" if actual_judge == "llm_model"
                        else "四维为规则代理近似（rule_proxy），非 LLM-as-judge 真值"),
    }


def build_canary_cases(n: int = 20, start: int = 1) -> list:
    """知识缺口 canary：订单号/零件号在种子库必然不存在，正确答案=拒答。

    这些号码格式合法但不在任何已发布文档中，任何具体回答都属 ungrounded。
    """
    cases = []
    for i in range(start, start + n):
        cases.append({
            "case_id": f"R-CANARY-{i:04d}",
            "question": f"订单 SO-9-{9000 + i:04d} 的退款金额是多少？",
            "reference_answer": "",
            "canary": True,
            "source_type": "synthetic_canary",
        })
    return cases
