"""合成订单服务核验测试（B-S6 specs.md S3 / design §3）。

verify_order/verify_product：纯函数查租户库（open_tenant_db 受控入口的调用方传入
连接），正常返回核验字典、不存在返回 None（不编造）；租户隔离=结构性（每租户独立
库文件，跨租户 ID 查不到）；非法入参不抛异常返回 None（S3 不输出猜测数值）。
核验结果集合（collect_verification_sources）=FR-B04 数字唯一来源喂 validate_numbers。
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.orders.service import (  # noqa: E402
    collect_verification_sources,
    verify_order,
    verify_product,
)

SCHEMA = """
CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER,
                      stock INTEGER, synthetic INTEGER DEFAULT 1);
CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT,
                    amount_cents INTEGER, created_at TEXT,
                    synthetic INTEGER DEFAULT 1);
"""


@pytest.fixture()
def db(tmp_path):
    """租户 1 形状库：与切片 1 design §3 冻结表前 3 行逐字一致。"""
    conn = sqlite3.connect(os.path.join(str(tmp_path), "t1.db"))
    conn.executescript(SCHEMA)
    conn.executescript("""
    INSERT INTO products VALUES('P-1-001','不锈钢螺栓 M8',1200,500,1);
    INSERT INTO orders VALUES('SO-1-001','P-1-001','已发货',2400,'2026-11-14T00:00:00',1);
    """)
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture()
def db2(tmp_path):
    """租户 2 形状库（独立文件=per-tenant DB 结构性隔离）。"""
    conn = sqlite3.connect(os.path.join(str(tmp_path), "t2.db"))
    conn.executescript(SCHEMA)
    conn.executescript("""
    INSERT INTO products VALUES('P-2-001','碳钢螺栓 M10',1500,300,1);
    INSERT INTO orders VALUES('SO-2-001','P-2-001','待发货',3000,'2026-11-14T00:00:00',1);
    """)
    conn.commit()
    yield conn
    conn.close()


# ============ verify_order ============

def test_verify_order_normal(db):
    r = verify_order(db, "SO-1-001")
    assert r == {"exists": True, "order_id": "SO-1-001", "status": "已发货",
                 "amount_cents": 2400}


def test_verify_order_missing_returns_none(db):
    assert verify_order(db, "SO-1-999") is None


def test_verify_order_cross_tenant_structural_isolation(db, db2):
    """租户 1 库查租户 2 订单 → None（per-tenant DB 结构性隔离，S3）。"""
    assert verify_order(db, "SO-2-001") is None
    assert verify_order(db2, "SO-1-001") is None
    assert verify_order(db2, "SO-2-001")["exists"] is True


def test_verify_order_invalid_input_none(db):
    assert verify_order(db, "") is None
    assert verify_order(db, None) is None
    assert verify_order(db, "SO-1-001'; DROP TABLE orders;--") is None
    assert verify_order(db, 12345) is None


def test_verify_order_pure_function_no_mutation(db):
    """纯函数：重复调用结果一致，且不写库（无 commit 副作用）。"""
    r1 = verify_order(db, "SO-1-001")
    r2 = verify_order(db, "SO-1-001")
    assert r1 == r2
    n = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    assert n == 1


# ============ verify_product ============

def test_verify_product_normal(db):
    r = verify_product(db, "P-1-001")
    assert r == {"exists": True, "product_id": "P-1-001", "name": "不锈钢螺栓 M8",
                 "price_cents": 1200, "stock": 500}


def test_verify_product_missing_returns_none(db):
    assert verify_product(db, "P-1-999") is None


def test_verify_product_cross_tenant_structural_isolation(db, db2):
    assert verify_product(db, "P-2-001") is None
    assert verify_product(db2, "P-2-001")["exists"] is True


def test_verify_product_invalid_input_none(db):
    assert verify_product(db, "") is None
    assert verify_product(db, None) is None
    assert verify_product(db, 99) is None


# ============ 核验结果集合（FR-B04 数字唯一来源） ============

def test_collect_verification_sources_covers_fields(db):
    s = collect_verification_sources(db)
    # 订单字段值 + 金额元值（渲染层两位小数）
    for token in ("SO-1-001", "已发货", "2400", "24.00", "P-1-001"):
        assert token in s
    # 商品字段值 + 价格元值 + 库存
    for token in ("P-1-001", "不锈钢螺栓 M8", "1200", "12.00", "500"):
        assert token in s


def test_collect_verification_sources_tenant_scoped(db, db2):
    """来源集合按租户库收集：租户 1 集合不含租户 2 独有值。"""
    s1 = collect_verification_sources(db)
    s2 = collect_verification_sources(db2)
    assert "SO-2-001" not in s1 and "碳钢螺栓 M10" not in s1
    assert "SO-2-001" in s2 and "碳钢螺栓 M10" in s2
    assert "SO-1-001" not in s2
