"""R-UCIR200 结构化事实 KB 直路回归（2026-12-01 授权变更）。

- 带 INV-UCIR 业务键 + 交易底表提示 → 抽取检索词，命中 UCI Retail 知识卡；
- 普通「商品/价格」问题不触发窄路，既有 task 路由零改动；
- 只认已发布知识卡（FTS 索引），不凭题面硬答。
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from apps.service.kb_facts import (  # noqa: E402
    extract_fact_query, fact_answer_line, kb_fact_route)
from base.knowledge.store import create_document, ensure_schema, publish  # noqa: E402

FIXED_TS = "2026-12-01T00:00:00"


def _db_with_ucir_card():
    conn = sqlite3.connect(":memory:")
    ensure_schema(conn)
    text = (
        "Q: 客户询问订单 INV-UCIR-ABC123 是否为取消单。请根据交易底表给出结论。"
        "\nA: 取消单；商品行数 1；主要商品：POSTAGE"
        "\n类型：cancellation_invoice\n源行：1"
    )
    doc = create_document(
        conn, "retail_demo_1", "faq", "UCI Retail 交易事实卡 001",
        text, [{"seq": 1, "text": text}], now=FIXED_TS)
    publish(conn, doc["id"], now=FIXED_TS)
    slash_text = (
        "Q: 交易行 250850 中商品“SET/20 RED RETROSPOT PAPER NAPKINS”"
        "在交易底表中的销售单价是多少？\nA: £1.25\n类型：unit_price\n源行：2"
    )
    doc2 = create_document(
        conn, "retail_demo_1", "faq", "UCI Retail 交易事实卡 002",
        slash_text, [{"seq": 1, "text": slash_text}], now=FIXED_TS)
    publish(conn, doc2["id"], now=FIXED_TS)
    return conn


def test_extract_fact_query_invoice():
    text = "客户询问订单 INV-UCIR-ABC123 是否为取消单。请根据交易底表给出结论。"
    assert extract_fact_query(text) == "INV UCIR ABC123"


def test_extract_fact_query_unit_price():
    text = "交易行 395012 中商品“BLUE POLKADOT WRAP”在交易底表中的销售单价是多少？"
    assert extract_fact_query(text) == "BLUE POLKADOT WRAP"


def test_extract_fact_query_rejects_generic_product_question():
    assert extract_fact_query("商品多少钱？") is None
    assert extract_fact_query("订单 SO-1-999 到哪了") is None


def test_kb_fact_route_hits_published_ucir_card():
    conn = _db_with_ucir_card()
    try:
        text = "客户询问订单 INV-UCIR-ABC123 是否为取消单。请根据交易底表给出结论。"
        result = kb_fact_route(conn, text)
        assert result is not None
        assert result["segment"] == "rag"
        assert result["router_mode"] == "rule_stand_in"
        assert result["citations"]
        assert "取消单" in result["retrieval_hits"][0]["text"]
    finally:
        conn.close()


def test_kb_fact_route_cleans_fts_syntax_in_product_name():
    conn = _db_with_ucir_card()
    try:
        text = ("交易行 250850 中商品“SET/20 RED RETROSPOT PAPER NAPKINS”"
                "在交易底表中的销售单价是多少？")
        result = kb_fact_route(conn, text)
        assert result is not None
        assert "£1.25" in fact_answer_line(result["retrieval_hits"][0])
    finally:
        conn.close()


def test_fact_answer_line_extracts_truth_only():
    text = ("来源说明：公开数据派生\n\n"
            "Q: 客户询问订单 INV-UCIR-ABC123 是否为取消单。\n"
            "A: 取消单；商品行数 1；主要商品：POSTAGE\n"
            "类型：cancellation_invoice\n源行：1")
    assert fact_answer_line({"text": text}) == \
        "取消单；商品行数 1；主要商品：POSTAGE"


def test_kb_fact_route_no_hit_does_not_hijack():
    conn = _db_with_ucir_card()
    try:
        text = ("客户询问订单 INV-UCIR-ZZZ999 是否为取消单。"
                "请根据交易底表给出结论。")
        assert kb_fact_route(conn, text) is None
    finally:
        conn.close()
