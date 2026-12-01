"""工厂 RAG 真模型改写段单测（opt-in，fail-closed）。

- model 输出可溯源 → 返回改写答案与模型元数据；
- model 输出含未授权数字 → 拒绝改写（调用方保留规则摘录答案）；
- rule 模式零模型调用。
"""
import sqlite3
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from apps.factory import rag_model  # noqa: E402

CONFIG = {"gateway_mode": "model", "api_key_ref": "SILICONFLOW_API_KEY"}
SOURCE_TEXT = "批次编号：SEC-0001\n线内测试结论：fail（异常，应进入复核）"
RAG = {"refused": False, "citations": [
    {"doc_id": "SECOM-E2E-001", "version": 1, "seq": 1}]}


def _conn():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE knowledge_chunks"
                 "(doc_id TEXT, version INTEGER, seq INTEGER, text TEXT)")
    conn.execute("INSERT INTO knowledge_chunks VALUES(?,?,?,?)",
                 ("SECOM-E2E-001", 1, 1, SOURCE_TEXT))
    conn.commit()
    return conn


def test_model_rewrite_returns_grounded_answer(monkeypatch):
    monkeypatch.setattr(
        rag_model, "model_generate",
        lambda **_kw: {"ok": True, "answer": "线内测试结论：异常，需复核",
                       "tier": "fast", "model": "fast", "degraded": False,
                       "degrade_reason": None, "usage": {}, "cost_cents": 0})
    conn = _conn()
    try:
        out = rag_model.rewrite_from_citations(
            conn, RAG, "SEC-0001 结果如何？", "factory_demo", "req-test", CONFIG, {})
        assert out is not None
        assert out["answer"] == "线内测试结论：异常，需复核"
        assert out["model"] == "fast"
    finally:
        conn.close()


def test_model_rewrite_rejects_ungrounded_number(monkeypatch):
    monkeypatch.setattr(
        rag_model, "model_generate",
        lambda **_kw: {"ok": True, "answer": "线内测试结论：fail，误差 0.777mm",
                       "tier": "fast", "model": "fast", "degraded": False,
                       "degrade_reason": None, "usage": {}, "cost_cents": 0})
    conn = _conn()
    try:
        assert rag_model.rewrite_from_citations(
            conn, RAG, "SEC-0001 结果如何？", "factory_demo", "req-test", CONFIG,
            {}) is None
    finally:
        conn.close()


def test_rule_mode_never_calls_model(monkeypatch):
    def forbidden(**_kw):
        raise AssertionError("rule 模式不得调用模型")
    monkeypatch.setattr(rag_model, "model_generate", forbidden)
    conn = _conn()
    try:
        assert rag_model.rewrite_from_citations(
            conn, RAG, "SEC-0001 结果如何？", "factory_demo", "req-test",
            {"gateway_mode": "rule_stand_in"}, {}) is None
    finally:
        conn.close()
