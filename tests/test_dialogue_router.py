"""三段式路由器测试（B-S6 specs.md S2/S5 / design §1，FR-B03）。

冻结口径（本文件断言=路由规则冻结，改动=口径变更）：
- 强信号序：意图关键词（包内数组序）→ 订单/商品 ID 模式 → 检索（strict AND
  达标；顶部 doc_type=faq → faq / policy → rag；policy 允许 OR 兜底达标，
  faq 仅 AND——OR 噪声不直答）→ task。
- 低置信（< ROUTE_CONFIDENCE_FLOOR=0.55）→ segment=None（兜底，不硬答）。
- 弱信号（检索命中未达标）+ model 模式 → 经网关模型三分类（fast→quality），
  失败降级规则路由（degraded 留痕）；rule 模式弱信号直接 None。
- model 模式强信号短路（规则定段，不调模型——路由快档优先，D1）。
离线回归保护：eval/既有测试文本在规则路由下零行为变化（unr 文本零 AND 命中）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.dialogue.router import (  # noqa: E402
    ROUTE_CONFIDENCE_FLOOR,
    ROUTE_FTS_SCORE_MAX,
    route,
)
from base.packs.loader import load_pack  # noqa: E402
from tests.helpers import MOCK_URL, reset_state, start_mock_server, stop_mock_server  # noqa: E402

TENANT_DB = os.path.join("data", "tenants", "retail_demo_1.db")
TENANT_DB_2 = os.path.join("data", "tenants", "retail_demo_2.db")
PACK_PATH = os.path.join("apps", "service", "packs", "retail_aftersales.json")
CALLS_PATH = os.path.join("logs", "calls.jsonl")

MODEL_CONFIG = {"gateway_mode": "model", "fast_base_url": MOCK_URL,
                "quality_base_url": MOCK_URL, "api_key_ref": "MODEL_API_KEY",
                "rate_limit_rps": 5}
DEAD_CONFIG = {"gateway_mode": "model", "fast_base_url": "http://127.0.0.1:9/v1",
               "quality_base_url": "http://127.0.0.1:9/v1",
               "api_key_ref": "MODEL_API_KEY", "rate_limit_rps": 5}


def calls_rows():
    if not os.path.exists(CALLS_PATH):
        return []
    with open(CALLS_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


@pytest.fixture(scope="module")
def pack():
    return load_pack(PACK_PATH)


@pytest.fixture(scope="module")
def db():
    reset_state()
    conn = sqlite3.connect(TENANT_DB)
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def db2():
    conn = sqlite3.connect(TENANT_DB_2)
    yield conn
    conn.close()


# ============ 规则路由三段映射（冻结） ============

def test_route_task_by_intent_keyword(db, pack):
    r = route("我要退款", db, pack)
    assert r["segment"] == "task" and r["confidence"] == pytest.approx(0.90)
    assert r["router_mode"] == "rule_stand_in" and r["label"] == "非模型判定"
    assert r["citations"] == [] and r["degraded"] is False


def test_route_task_by_intent_keyword_pack_order_frozen(db, pack):
    """refund 意图（包内数组序第一）优先；同文本多意图命中取首。"""
    assert route("退款多久到账", db, pack)["segment"] == "task"


def test_route_task_by_order_id_pattern(db, pack):
    r = route("订单 SO-1-999 到哪了", db, pack)
    assert r["segment"] == "task" and r["task_signal"] == "id"


def test_route_task_by_product_id_pattern(db, pack):
    r = route("商品 P-1-001 多少钱", db, pack)
    assert r["segment"] == "task" and r["task_signal"] == "id"


def test_route_faq_by_strict_and_hit(db, pack):
    r = route("能发顺丰吗", db, pack)
    assert r["segment"] == "faq"
    assert r["confidence"] >= ROUTE_CONFIDENCE_FLOOR
    assert r["citations"][0]["doc_id"] == "KB-1-006"
    assert r["citations"][0]["doc_type"] == "faq"
    assert set(r["citations"][0]) == {"doc_id", "version", "seq", "score", "doc_type"}


def test_route_faq_second_frozen_case(db, pack):
    r = route("质保多久", db, pack)
    assert r["segment"] == "faq" and r["citations"][0]["doc_id"] == "KB-1-003"


def test_route_rag_by_or_policy_top(db, pack):
    """policy 允许 OR 兜底达标 → rag（faq 无 OR 信号——OR 噪声不直答）。"""
    r = route("七天无理由", db, pack)
    assert r["segment"] == "rag"
    assert r["citations"][0]["doc_id"] == "KB-1-035"
    assert r["citations"][0]["doc_type"] == "policy"
    assert r["confidence"] >= ROUTE_CONFIDENCE_FLOOR


def test_route_none_below_floor_weak_or_faq(db, pack):
    """OR 兜底顶部为 faq = 弱信号：规则模式不直答（离线回归冻结——eval unr 文本）。"""
    r = route("附近有什么好吃的餐厅", db, pack)
    assert r["segment"] is None
    assert r["confidence"] < ROUTE_CONFIDENCE_FLOOR


def test_route_none_no_signal(db, pack):
    for text in ("qwertyuiop 完全无关输入", "你好呀", "今天天气怎么样"):
        r = route(text, db, pack)
        assert r["segment"] is None and r["confidence"] < ROUTE_CONFIDENCE_FLOOR


def test_route_or_policy_below_threshold_is_none(db, pack):
    """OR 兜底顶部 policy 但未达标（bm25 弱）→ None（冻结：帮我查这个订单）。"""
    assert route("帮我查这个订单", db, pack)["segment"] is None


def test_route_tenant_scoped_citations(db2):
    """路由检索按租户库：租户 2 同问题引用其自有文档（KB-2-xxx）。"""
    pack2 = load_pack(PACK_PATH)
    r = route("能发顺丰吗", db2, pack2)
    assert r["segment"] == "faq" and r["citations"][0]["doc_id"].startswith("KB-2-")


# ============ model 模式（经网关 mock；降级链复用） ============

def test_model_mode_strong_signal_shortcuts_no_call(db, pack, monkeypatch):
    """D1：检索强信号/意图关键词在 model 模式下规则定段，不发起分类调用。"""
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")  # 非真实凭据（演示值）
    if os.path.exists(CALLS_PATH):
        os.remove(CALLS_PATH)
    mock = start_mock_server()
    try:
        for text in ("我要退款", "能发顺丰吗", "七天无理由"):
            r = route(text, db, pack, mode="model", request_id="req-test000001",
                      tenant_id="retail_demo_1", config=MODEL_CONFIG)
            assert r["segment"] in ("task", "faq", "rag")
            assert r["router_mode"] == "rule_stand_in"  # 规则定段
            assert r["degraded"] is False
        assert calls_rows() == []  # 零分类调用
    finally:
        stop_mock_server(mock)


def test_model_mode_weak_signal_classify_via_mock_degrades(db, pack, monkeypatch):
    """弱信号 + model：分类调用发生（mock 回复非 JSON）→ 降级规则路由，留痕。"""
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")  # 非真实凭据（演示值）
    if os.path.exists(CALLS_PATH):
        os.remove(CALLS_PATH)
    mock = start_mock_server()
    try:
        r = route("附近有什么好吃的餐厅", db, pack, mode="model",
                  request_id="req-test000002", tenant_id="retail_demo_1",
                  config=MODEL_CONFIG)
        assert r["segment"] is None  # mock 回复不可解析 → 降级规则 → 弱信号 None
        assert r["degraded"] is True and r["degrade_reason"] == "E_UPSTREAM_MODEL"
        assert r["router_mode"] == "rule_stand_in" and r["label"] == "非模型判定"
        rows = calls_rows()
        assert len(rows) == 2  # fast+quality 两档各 1 行（调用成功但输出不可解析）
        assert all(row["function"] == "router_classify" for row in rows)
        assert {row["tier"] for row in rows} == {"fast", "quality"}
    finally:
        stop_mock_server(mock)


def test_model_mode_weak_signal_key_unset_degrades(db, pack, monkeypatch):
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    if os.path.exists(CALLS_PATH):
        os.remove(CALLS_PATH)
    r = route("附近有什么好吃的餐厅", db, pack, mode="model",
              request_id="req-test000003", tenant_id="retail_demo_1",
              config=MODEL_CONFIG)
    assert r["segment"] is None
    assert r["degraded"] is True and r["degrade_reason"] == "key_ref_unset"
    assert calls_rows() == []


def test_model_mode_weak_signal_dead_endpoint_degrades(db, pack, monkeypatch):
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")  # 非真实凭据（演示值）
    if os.path.exists(CALLS_PATH):
        os.remove(CALLS_PATH)
    r = route("附近有什么好吃的餐厅", db, pack, mode="model",
              request_id="req-test000004", tenant_id="retail_demo_1",
              config=DEAD_CONFIG)
    assert r["segment"] is None
    assert r["degraded"] is True and r["degrade_reason"] == "E_UPSTREAM_MODEL"
    assert calls_rows() == []  # 连接失败不落 calls（成功调用才计费留痕）


def test_model_mode_classification_confidence_combine(db, pack, monkeypatch):
    """分类成功：置信=模型自评主导+检索弱信号修正（80/20）；低于阈值→兜底。"""
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")  # 非真实凭据（演示值）
    if os.path.exists(CALLS_PATH):
        os.remove(CALLS_PATH)
    import base.dialogue.router as router_mod
    from base.gateway.gateway import RateLimitError  # noqa: F401  (导入路径守护)

    fake = {"ok": True, "answer": '{"segment": "rag", "confidence": 0.9}',
            "tier": "fast", "model": "fast", "degraded": False,
            "degrade_reason": None,
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}, "cost_cents": 1}
    monkeypatch.setattr(router_mod, "model_generate", lambda *a, **k: dict(fake))
    r = route("附近有什么好吃的餐厅", db, pack, mode="model",
              request_id="req-test000005", tenant_id="retail_demo_1",
              config=MODEL_CONFIG)
    assert r["segment"] == "rag" and r["router_mode"] == "model"
    assert r["label"] is None  # 模型判定，无"非模型判定"标注
    assert r["confidence"] == pytest.approx(round(0.9 * 0.8 + 0.3 * 0.2, 2))

    fake_low = dict(fake, answer='{"segment": "faq", "confidence": 0.4}')
    monkeypatch.setattr(router_mod, "model_generate", lambda *a, **k: dict(fake_low))
    r2 = route("附近有什么好吃的餐厅", db, pack, mode="model",
               request_id="req-test000006", tenant_id="retail_demo_1",
               config=MODEL_CONFIG)
    assert r2["segment"] is None  # 低置信兜底
    assert r2["confidence"] < ROUTE_CONFIDENCE_FLOOR


def test_model_mode_unparseable_segment_degrades(db, pack, monkeypatch):
    """模型输出非法 segment → 视为分类失败 → 降级规则路由。"""
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")  # 非真实凭据（演示值）
    import base.dialogue.router as router_mod
    fake = {"ok": True, "answer": '{"segment": "chitchat", "confidence": 0.99}',
            "tier": "fast", "model": "fast", "degraded": False,
            "degrade_reason": None, "usage": None, "cost_cents": None}
    monkeypatch.setattr(router_mod, "model_generate", lambda *a, **k: dict(fake))
    r = route("附近有什么好吃的餐厅", db, pack, mode="model",
              request_id="req-test000007", tenant_id="retail_demo_1",
              config=MODEL_CONFIG)
    assert r["segment"] is None and r["degraded"] is True


# ============ 常量冻结（design §1） ============

def test_threshold_constants_frozen():
    assert ROUTE_CONFIDENCE_FLOOR == 0.55  # provisional（design §1；B-S9 校准）
    assert ROUTE_FTS_SCORE_MAX == -3.0  # bm25 达标线（更负=更相关；provisional）
