"""T05 三态判定测试（TDD：先写先红）。

四级顺序铁律：escalation → block → intent → fallback（docs/solutions/0003）。
block 为包级安全层：命中即 escalated + block_answer，不渲染任何意图模板。
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apps.service.judge import judge, load_pack  # noqa: E402

PACK_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "apps", "service", "packs", "retail_aftersales.json")


def mini_db(tmp_path):
    """迷你库：1 商品 1 订单（字段值唯一，防编造断言可精确匹配）。"""
    db = sqlite3.connect(str(tmp_path / "mini.db"))
    db.executescript(
        "CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER, stock INTEGER, synthetic INTEGER DEFAULT 1);"
        "CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT, amount_cents INTEGER, created_at TEXT, synthetic INTEGER DEFAULT 1);"
    )
    db.execute("INSERT INTO products VALUES('P-T-001','测试法兰盘',4200,7,1)")
    db.execute("INSERT INTO orders VALUES('SO-T-001','P-T-001','已签收',4200,'2026-11-14T00:00:00',1)")
    db.commit()
    return db


def setup_module(module=None):
    global PACK
    PACK = load_pack(PACK_PATH)


def test_refund_resolved_answer_from_db(tmp_path):
    db = mini_db(tmp_path)
    r = judge("我要退款", PACK, db)
    assert r["status"] == "resolved"
    assert r["intent"] == "refund"
    assert "SO-T-001" in r["answer"] and "已签收" in r["answer"]  # 字段来自 DB，不得编造


def test_escalation_beats_intent(tmp_path):
    db = mini_db(tmp_path)
    r = judge("我要投诉并退款", PACK, db)
    assert r["status"] == "escalated"
    assert r["answer"] == PACK["escalation_answer"]  # escalation 先于 intent（S2 铁律用例）


def test_block_beats_render(tmp_path):
    db = mini_db(tmp_path)
    r = judge("我要退这个已拆封的商品", PACK, db)
    assert r["status"] == "escalated"
    assert r["answer"] == PACK["block_answer"]  # 包级 block 拦截
    assert "SO-T-001" not in r["answer"]  # 不渲染意图模板，订单号不得出现
    assert r["intent"] is None


def test_block_without_intent(tmp_path):
    db = mini_db(tmp_path)
    r = judge("已拆封", PACK, db)
    assert r["status"] == "escalated"
    assert r["answer"] == PACK["block_answer"]  # 无意图命中也应拦截


def test_block_does_not_hit_normal_product_qa(tmp_path):
    db = mini_db(tmp_path)
    r = judge("这个商品多少钱", PACK, db)
    assert r["status"] == "resolved"
    assert r["intent"] == "product"  # block 不应误伤正常商品问答
    assert "42.00" in r["answer"] and "测试法兰盘" in r["answer"]  # price_cents/100 两位小数


def test_refund_keyword_contains_tui(tmp_path):
    db = mini_db(tmp_path)
    r = judge("我要退这个商品", PACK, db)
    assert r["status"] == "resolved"
    assert r["intent"] == "refund"  # refund 关键词含"退"
    assert "SO-T-001" in r["answer"]


def test_escalation_beats_block_and_intent(tmp_path):
    db = mini_db(tmp_path)
    r = judge("我要投诉已拆封商品退款", PACK, db)
    assert r["status"] == "escalated"
    assert r["answer"] == PACK["escalation_answer"]  # escalation 先于 block/intent（四级顺序）


def test_logistics_intent(tmp_path):
    db = mini_db(tmp_path)
    r = judge("快递到哪了", PACK, db)
    assert r["status"] == "resolved"
    assert r["intent"] == "logistics"


def test_fallback_unresolved(tmp_path):
    db = mini_db(tmp_path)
    r = judge("今天天气如何", PACK, db)
    assert r["status"] == "unresolved"
    assert r["answer"] == PACK["fallback_answer"]
    assert r["intent"] is None
