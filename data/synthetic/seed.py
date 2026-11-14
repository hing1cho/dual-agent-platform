#!/usr/bin/env python3
"""合成种子数据生成器（design §3 逐字定义，不得改名/改值/加行）。

每租户一个 SQLite 文件 data/tenants/{tenant_id}.db；幂等（重跑先删旧库文件）；
created_at 固定 "2026-11-14T00:00:00"（禁用 datetime.now，保证确定性）；
全部 synthetic=1；products/orders 按 ID 升序插入。
"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TENANT_DIR = os.path.join(BASE, "data", "tenants")
FIXED_TS = "2026-11-14T00:00:00"

TENANTS = {
    "retail_demo_1": {
        "products": [
            ("P-1-001", "不锈钢螺栓 M8", 1200, 500),
            ("P-1-002", "铝合金型材 6061", 8500, 120),
            ("P-1-003", "深沟球轴承 6204", 3500, 0),
        ],
        "orders": [
            ("SO-1-001", "P-1-001", "已发货", 2400),
            ("SO-1-002", "P-1-002", "已签收", 8500),
            ("SO-1-003", "P-1-003", "待发货", 7000),
        ],
    },
    "retail_demo_2": {
        "products": [
            ("P-2-001", "碳钢螺栓 M10", 1500, 300),
            ("P-2-002", "不锈钢型材 304", 9900, 80),
            ("P-2-003", "圆锥滚子轴承 30204", 4200, 0),
        ],
        "orders": [
            ("SO-2-001", "P-2-001", "待发货", 3000),
            ("SO-2-002", "P-2-002", "已签收", 9900),
            ("SO-2-003", "P-2-003", "已发货", 8400),
        ],
    },
}

SCHEMA = """
CREATE TABLE products(
  id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER, stock INTEGER,
  synthetic INTEGER DEFAULT 1);
CREATE TABLE orders(
  id TEXT PRIMARY KEY, product_id TEXT, status TEXT, amount_cents INTEGER,
  created_at TEXT, synthetic INTEGER DEFAULT 1);
CREATE TABLE sessions(
  id TEXT PRIMARY KEY, tenant_id TEXT, created_at TEXT);
CREATE TABLE messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT, text TEXT,
  request_id TEXT, created_at TEXT);
CREATE TABLE billable_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT, session_id TEXT,
  event_type TEXT, created_at TEXT);
"""


def seed_tenant(tenant_id: str, data: dict) -> str:
    """重建单个租户库（幂等：先删旧文件）。返回库文件路径。"""
    db_path = os.path.join(TENANT_DIR, f"{tenant_id}.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO products(id, name, price_cents, stock, synthetic) VALUES(?,?,?,?,1)",
            data["products"],
        )
        conn.executemany(
            "INSERT INTO orders(id, product_id, status, amount_cents, created_at, synthetic)"
            " VALUES(?,?,?,?,?,1)",
            [(oid, pid, st, amt, FIXED_TS) for oid, pid, st, amt in data["orders"]],
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def main() -> None:
    os.makedirs(TENANT_DIR, exist_ok=True)
    for tenant_id, data in TENANTS.items():
        seed_tenant(tenant_id, data)
    print("合成演示数据已生成：2 租户 × 3 商品 × 3 订单")


if __name__ == "__main__":
    main()
