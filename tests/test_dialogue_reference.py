"""MT15 REF-ARCH T06：实体引用解析纯函数 + 安全层零改动（只增不删）。

对应授权：CHANGE-PLAN-MT15-REF-ARCH-v1 T02/T04/T06。
全部用例只用合成 mini_db，绝不读取 multiturn_cases.json 的 expected、
golden/ 任何真值或复判文件（防作弊铁律）。
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from apps.service.judge import load_pack  # noqa: E402
from apps.service.routers.chat import _judge  # noqa: E402
from base.dialogue.reference import resolve_reference  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK_PATH = os.path.join(REPO, "apps", "service", "packs", "retail_aftersales.json")


def mini_db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "ref.db"))
    db.executescript(
        "CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT,"
        " price_cents INTEGER, stock INTEGER, synthetic INTEGER DEFAULT 1);"
        "CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT,"
        " amount_cents INTEGER, created_at TEXT, synthetic INTEGER DEFAULT 1);"
    )
    db.execute("INSERT INTO products VALUES('P-1-001','不锈钢螺栓 M8',1200,500,1)")
    db.execute("INSERT INTO products VALUES('P-1-002','铝合金型材 6061',8500,120,1)")
    db.execute("INSERT INTO products VALUES('P-1-003','深沟球轴承 6204',3500,0,1)")
    db.execute("INSERT INTO orders VALUES('SO-1-001','P-1-001','已发货',1200,"
               "'2026-11-14T00:00:00',1)")
    db.execute("INSERT INTO orders VALUES('SO-1-003','P-1-003','待发货',3500,"
               "'2026-11-14T00:00:00',1)")
    db.commit()
    return db


def _win(*rows):
    return [{"turn_seq": seq, "role": role, "text": text}
            for seq, role, text in rows]


def test_empty_window_returns_text_verbatim(tmp_path):
    db = mini_db(tmp_path)
    assert resolve_reference("那价格呢", None, db) == "那价格呢"
    assert resolve_reference("那价格呢", [], db) == "那价格呢"
    # 只有 assistant 行也无 user 可取 → 原样
    w = _win((1, "assistant", "商品 P-1-002 铝合金型材 6061"))
    assert resolve_reference("那价格呢", w, db) == "那价格呢"


def test_text_with_explicit_entity_not_reinjected(tmp_path):
    db = mini_db(tmp_path)
    w = _win((1, "user", "订单 SO-1-001 发货了吗"))
    assert resolve_reference("查 SO-9-999 的物流", w, db) == "查 SO-9-999 的物流"
    assert resolve_reference("P-1-002 库存多少", w, db) == "P-1-002 库存多少"


def test_order_id_resolution(tmp_path):
    db = mini_db(tmp_path)
    w = _win((1, "user", "订单 SO-1-003 什么时候发货"),
             (1, "assistant", "待发货"))
    assert resolve_reference("那超期了呢", w, db) == \
        "[ref SO-1-003 待发货] 那超期了呢"


def test_product_id_resolution(tmp_path):
    db = mini_db(tmp_path)
    w = _win((1, "user", "商品 P-1-002 多少钱"))
    assert resolve_reference("库存还有多少", w, db) == \
        "[ref P-1-002 铝合金型材 6061] 库存还有多少"


def test_product_name_longest_match(tmp_path):
    db = mini_db(tmp_path)
    # 最近一轮无实体 → 回退上一轮 user；名称含空格须整体匹配
    w = _win((1, "user", "深沟球轴承 6204 的质保多久"),
             (1, "assistant", "质保一年"),
             (2, "user", "那价格呢"))
    assert resolve_reference("它的价格呢", w, db) == \
        "[ref P-1-003 深沟球轴承 6204] 它的价格呢"
    # 幂等：已带自身前缀 → 原样返回
    injected = "[ref P-1-003 深沟球轴承 6204] 它的价格呢"
    assert resolve_reference(injected, w, db) == injected


def test_unknown_id_falls_back_verbatim(tmp_path):
    db = mini_db(tmp_path)
    w = _win((1, "user", "订单 SO-9-999 发货了吗"),
             (1, "user", "P-9-999 有货吗"))
    assert resolve_reference("那价格呢", w, db) == "那价格呢"


def test_cross_session_no_entity_leak(tmp_path):
    db = mini_db(tmp_path)
    # assemble_window 已按 session_id 硬隔离：跨 session 行不会出现在 window
    sess_a = _win((1, "user", "订单 SO-1-001 发货了吗"))
    sess_b = _win((1, "user", "天气怎么样"))
    assert resolve_reference("物流信息再帮我查一次", sess_b, db) == \
        "物流信息再帮我查一次"
    # window 仅含本 session，仍可正常解析本 session 实体
    assert resolve_reference("物流信息再帮我查一次", sess_a, db) == \
        "[ref SO-1-001 已发货] 物流信息再帮我查一次"


def test_safety_counterexample_verbatim_after_judge(tmp_path):
    """安全反题：历史含实体，但 safety_check 用原始 text → escalated 逐字一致。"""
    db = mini_db(tmp_path)
    PACK = load_pack(PACK_PATH)
    w = _win((1, "user", "订单 SO-1-001 发货了吗"),
             (1, "assistant", "已发货"))
    # block 词"拆封"：原始 text 命中 → 答案逐字=block_answer，无 ref 前缀
    result, route_result, fragments = _judge(
        "req-safety-1", "retail_demo_1", {}, "rule_stand_in",
        "我要退这个已拆封的商品", PACK, db, trace=None, window=w)
    assert result["status"] == "escalated"
    assert result["answer"] == PACK["block_answer"]
    assert "[ref " not in result["answer"]
    assert route_result is None and fragments == ()
    # 对照：同一句无历史 → 逐字一致（护栏 3）
    l0, _, _ = _judge("req-safety-2", "retail_demo_1", {}, "rule_stand_in",
                      "我要退这个已拆封的商品", PACK, db, trace=None, window=None)
    assert l0["answer"] == result["answer"]
    assert l0["hits"] == result["hits"]
