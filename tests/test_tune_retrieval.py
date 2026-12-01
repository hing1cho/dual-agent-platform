"""检索调优消融测试（零网络、不写租户库）。"""
import pytest

from base.eval.rag_metrics import DenominatorError
from scripts.tune_retrieval import _load_cases, _reference_tokens, _hit


def test_reference_tokens_extracts_chinese():
    tokens = _reference_tokens("审核通过后 3 个工作日原路退回")
    assert tokens
    assert any("工作" in t for t in tokens)


def test_hit_detects_reference_in_context():
    assert _hit([{"text": "审核通过后 3 个工作日原路退回"}],
                _reference_tokens("3 个工作日"))


def test_hit_false_on_unrelated_context():
    assert not _hit([{"text": "关东煮的做法"}], _reference_tokens("退款到账"))


def test_load_cases_rejects_bad_denominator(tmp_path):
    import json
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"cases": [{"case_id": "S-BAD-0001",
                                          "question": "x", "reference_answer": "y"}]}),
                   encoding="utf-8")
    with pytest.raises(DenominatorError):
        _load_cases(str(bad), 10)


def test_k_sweep_is_monotonic_nondecreasing():
    """k 增大命中率不应下降（同库同 query；代理指标性质）。"""
    from scripts.tune_retrieval import eval_k
    cases = [{"case_id": "R-T-0001", "question": "退款",
              "reference_answer": "审核通过后 3 个工作日"}]
    rows = eval_k(cases, [1, 3, 5])
    rates = [r["hit_rate"] for r in rows]
    assert rates == sorted(rates)


def test_chunk_memory_db_is_isolated():
    """内存库消融不得触碰真实租户库（chunk 数有限、连接可关闭）。"""
    from scripts.tune_retrieval import _build_memory_db
    mem, n = _build_memory_db(160)
    try:
        assert n > 0
        assert mem.execute("SELECT COUNT(*) FROM knowledge_fts").fetchone()[0] == n
    finally:
        mem.close()
