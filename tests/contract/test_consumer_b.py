"""假消费者 B（零售/电商侧）契约测试（用例 13，D3）。

用现网包 retail_aftersales.json 断言：包 schema 槽位（base_schema 唯一口径）+
判定四级顺序行为用例（escalation 优先于 block；仅 block → block_answer，intent=null）。
行为断言优先于源码阅读（tasks T-G1-9.2）。
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from apps.service.judge import judge, load_pack  # noqa: E402
from tests.contract import base_schema  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PACK_PATH = os.path.join(REPO, "apps", "service", "packs", "retail_aftersales.json")


def mini_db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "b.db"))
    db.executescript(
        "CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER, stock INTEGER, synthetic INTEGER DEFAULT 1);"
        "CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT, amount_cents INTEGER, created_at TEXT, synthetic INTEGER DEFAULT 1);"
    )
    db.execute("INSERT INTO products VALUES('P-B-001','测试商品',4200,7,1)")
    db.execute("INSERT INTO orders VALUES('SO-B-001','P-B-001','已签收',4200,'2026-11-14T00:00:00',1)")
    db.commit()
    return db


def setup_module(module=None):
    global PACK
    PACK = load_pack(PACK_PATH)


def test_pack_schema_slots():
    missing = base_schema.PACK_REQUIRED_KEYS - set(PACK)
    assert not missing, f"零售包缺必填槽位: {missing}"
    assert PACK["platform"] == "service"
    for intent in PACK["intents"]:
        miss = base_schema.INTENT_REQUIRED_KEYS - set(intent)
        assert not miss, f"intent {intent.get('name')!r} 缺槽位: {miss}"


def test_judge_order_escalation_before_block(tmp_path):
    """四级顺序：escalation 词 + block 词并存 → escalation_answer（escalation 先于 block）。"""
    r = judge(PACK["escalation_keywords"][0] + PACK["block_keywords"][0], PACK, mini_db(tmp_path))
    assert r["status"] == "escalated"
    assert r["answer"] == PACK["escalation_answer"]
    assert r["intent"] is None


def test_judge_order_block_alone(tmp_path):
    """仅 block 词 → block_answer，不渲染意图模板，intent=null（包级 block 前置安全层）。"""
    r = judge(PACK["block_keywords"][0], PACK, mini_db(tmp_path))
    assert r["status"] == "escalated"
    assert r["answer"] == PACK["block_answer"]
    assert r["intent"] is None


def test_judge_order_intent_then_fallback(tmp_path):
    """intent 命中 → resolved；未命中 → fallback_answer（四级顺序第 3/4 级）。"""
    db = mini_db(tmp_path)
    intent = PACK["intents"][0]
    r = judge(intent["keywords"][0], PACK, db)
    assert r["status"] == "resolved" and r["intent"] == intent["name"]
    r2 = judge("完全不相关的问法xyz", PACK, db)
    assert r2["status"] == PACK["fallback_status"]
    assert r2["answer"] == PACK["fallback_answer"]


def test_same_base_schema_source():
    """契约常量唯一口径：B 侧引用的就是 base_schema 本体（import 同源，防复制）。"""
    assert base_schema.JUDGE_ORDER == ["escalation", "block", "intent", "fallback"]
    assert "denied" in base_schema.AUDIT_STEPS  # C02
    assert base_schema.DENIED_ERROR_CODES <= set(base_schema.ERROR_CODES)
