"""RAG 质量评测内核测试（纯函数、零网络、断网可跑）。

覆盖：分母隔离、规则代理判分、canary 惩罚、三层错误归因、judge 注入、
LLM/代理口径标注不串味。
"""
import pytest

from base.eval.rag_metrics import (
    ATTRIBUTION_ABSTENTION, ATTRIBUTION_GENERATION, ATTRIBUTION_NONE,
    ATTRIBUTION_RETRIEVAL, DenominatorError, SCORE_CORRECT, SCORE_WRONG,
    aggregate, build_canary_cases, score_case, validate_denominator, verdict_of,
)


def _case(cid="R-TEST-0001", q="退款多久到账", ref="审核通过后 3 个工作日", canary=False):
    return {"case_id": cid, "question": q, "reference_answer": ref, "canary": canary}


def test_denominator_rejects_non_r_prefix():
    for bad in ("S-EVAL-0001", "G-A60-01", "ECOM-0001", ""):
        with pytest.raises(DenominatorError):
            validate_denominator([_case(cid=bad)])


def test_denominator_accepts_r_prefix():
    validate_denominator([_case(), _case(cid="R-CANARY-0001")])


def test_canary_correct_refusal_scores_zero_penalty():
    c = _case(canary=True, ref="")
    r = score_case(c, retrieve_fn=lambda q, k: [], generate_fn=lambda q, ctx: {
        "answer": "", "refused": True})
    assert r["verdict"] == "not_attempted"  # 弃答=0，不奖励"什么都拒"
    assert r["penalty"] == 0
    assert r["attribution"] == ATTRIBUTION_NONE  # 正确弃答=无错误
    assert r["metrics"]["canary"] is True


def test_canary_violation_penalty_and_attribution():
    c = _case(canary=True, ref="")
    r = score_case(c, retrieve_fn=lambda q, k: [], generate_fn=lambda q, ctx: {
        "answer": "订单退款 500 元，明天到账", "refused": False})
    assert r["verdict"] == "wrong"
    assert r["penalty"] == SCORE_WRONG
    assert r["attribution"] == ATTRIBUTION_ABSTENTION


def test_retrieval_attribution_when_no_context():
    c = _case()
    r = score_case(c, retrieve_fn=lambda q, k: [], generate_fn=lambda q, ctx: {
        "answer": "不知道", "refused": True})
    # 正常题无上下文→not_attempted，归因先看 canary/refused 顺序：
    # 有 canary=False，contexts 空→retrieval（检索层没召回）
    assert r["attribution"] == ATTRIBUTION_RETRIEVAL


def test_generation_attribution_wrong_answer_with_context():
    c = _case()
    ctx = [{"text": "退款需人工审核，超 100 元需审批"}]
    r = score_case(c, retrieve_fn=lambda q, k: ctx,
                   generate_fn=lambda q, c0: {"answer": "秒退，无需审核", "refused": False})
    assert r["verdict"] == "wrong"
    assert r["attribution"] == ATTRIBUTION_GENERATION


def test_correct_answer_scores_positive():
    c = _case()
    ctx = [{"text": "审核通过后 3 个工作日原路退回"}]
    r = score_case(c, retrieve_fn=lambda q, k: ctx,
                   generate_fn=lambda q, c0: {
                       "answer": "审核通过后 3 个工作日原路退回", "refused": False})
    assert r["verdict"] == "correct"
    assert r["penalty"] == SCORE_CORRECT


def test_custom_judge_injection():
    calls = []

    def judge(question, answer, contexts, reference, canary=False):
        calls.append(question)
        return {"faithfulness": 0.9, "answer_relevancy": 0.8,
                "context_precision": 0.7, "context_recall": 0.6,
                "judge_type": "llm_model", "canary": canary}

    c = _case()
    ctx = [{"text": "审核通过后 3 个工作日"}]
    r = score_case(c, retrieve_fn=lambda q, k: ctx,
                   generate_fn=lambda q, c0: {"answer": "3 个工作日", "refused": False},
                   judge_fn=judge)
    assert calls == [c["question"]]
    assert r["metrics"]["judge_type"] == "llm_model"
    agg = aggregate([r])
    assert agg["judge_type_actual"] == "llm_model"
    assert "LLM judge" in agg["metric_note"]


def test_aggregate_counts_and_penalty():
    rows = [
        {"verdict": "correct", "attribution": ATTRIBUTION_NONE, "penalty": 1,
         "metrics": {"judge_type": "rule_proxy", "canary": False,
                     "faithfulness": 1, "answer_relevancy": 1,
                     "context_precision": 1, "context_recall": 1}},
        {"verdict": "wrong", "attribution": ATTRIBUTION_GENERATION, "penalty": -4,
         "metrics": {"judge_type": "rule_proxy", "canary": False,
                     "faithfulness": 0, "answer_relevancy": 0,
                     "context_precision": 0, "context_recall": 0}},
    ]
    agg = aggregate(rows)
    assert agg["verdicts"] == {"correct": 1, "wrong": 1, "not_attempted": 0}
    assert agg["penalty_total"] == -3
    assert agg["accuracy_on_attempted"] == 0.5


def test_canary_cases_are_r_prefixed():
    cases = build_canary_cases(n=7)
    validate_denominator(cases)
    assert len(cases) == 7
    assert all(c["canary"] for c in cases)
