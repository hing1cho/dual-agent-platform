#!/usr/bin/env python3
"""合成种子数据生成器（切片 1 design §3 逐字定义，不得改名/改值/加行）。

每租户一个 SQLite 文件 data/tenants/{tenant_id}.db；幂等（重跑先删旧库文件）；
created_at 固定 "2026-11-14T00:00:00"（禁用 datetime.now，保证确定性）；
全部 synthetic=1；products/orders 按 ID 升序插入。

切片 2 增补：身份库 data/tenants/platform.db（切片 2 design §1/§2 逐字，
不得改名/改值/加行；凭据为合成演示值，生产禁用）。
"""
import json
import os
import secrets
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE not in sys.path:
    # 支持以脚本方式直跑（subprocess: python data/synthetic/seed.py）时 import base.*：
    # 脚本方式的 sys.path[0] 是脚本目录，不含仓库根，须自举。
    sys.path.insert(0, BASE)

# pbkdf2 哈希算法单一来源：base/tenants/auth.py（种子与认证共用同一实现）
from base.tenants.auth import PBKDF2_ITERATIONS, hash_secret  # noqa: E402,F401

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


# ============ 切片 2：身份库 platform.db（design §1 DDL 逐字 / §2 种子逐字） ============

PLATFORM_DDL = """
CREATE TABLE tenants(
  id TEXT PRIMARY KEY, name TEXT, seat_limit INTEGER, created_at TEXT);
CREATE TABLE users(
  id TEXT PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT, password_salt TEXT,
  display_name TEXT, tenant_id TEXT, role TEXT, active INTEGER, created_at TEXT);
CREATE TABLE service_accounts(
  id TEXT PRIMARY KEY, name TEXT UNIQUE, tenant_id TEXT,
  client_secret_hash TEXT, client_secret_salt TEXT, actions TEXT,
  active INTEGER, created_at TEXT);
CREATE TABLE auth_tokens(
  token TEXT PRIMARY KEY, principal_type TEXT, principal_id TEXT, tenant_id TEXT,
  role TEXT, actions TEXT, created_at TEXT);
CREATE TABLE tenant_config(
  tenant_id TEXT PRIMARY KEY, gateway_mode TEXT,
  fast_base_url TEXT, quality_base_url TEXT,
  api_key_ref TEXT,
  rate_limit_rps INTEGER, updated_at TEXT);
"""

# B-S4 网关租户配置默认（specs/b-m4-gateway design §1 种子默认逐字）：
# 两租户均 rule_stand_in / fast=quality=mock 端点 / MODEL_API_KEY（环境变量名引用，非值）/ rps=5
TENANT_CONFIG_DEFAULTS = [
    ("retail_demo_1", "rule_stand_in", "http://127.0.0.1:8001/v1",
     "http://127.0.0.1:8001/v1", "MODEL_API_KEY", 5, FIXED_TS),
    ("retail_demo_2", "rule_stand_in", "http://127.0.0.1:8001/v1",
     "http://127.0.0.1:8001/v1", "MODEL_API_KEY", 5, FIXED_TS),
]

PLATFORM_TENANTS = [
    ("retail_demo_1", "零售演示租户 1", 5, FIXED_TS),
    ("retail_demo_2", "零售演示租户 2", 2, FIXED_TS),
]

# (id, username, password, tenant_id, role)；display_name=username（design §2 未给显示名，取最小合成值）
PLATFORM_USERS = [
    ("U-1-001", "admin_1", "Admin-Demo-2026", "retail_demo_1", "admin"),
    ("U-1-002", "agent_1", "Agent-Demo-2026", "retail_demo_1", "agent"),
    ("U-1-003", "viewer_1", "Viewer-Demo-2026", "retail_demo_1", "viewer"),
    ("U-2-001", "admin_2", "Admin-Demo-2026", "retail_demo_2", "admin"),
    ("U-2-002", "agent_2", "Agent-Demo-2026", "retail_demo_2", "agent"),
    ("U-2-003", "viewer_2", "Viewer-Demo-2026", "retail_demo_2", "viewer"),
]

# (id, name, client_secret, tenant_id, actions)
PLATFORM_SERVICE_ACCOUNTS = [
    ("SA-1-001", "svc_after_sales_1", "Svc-Demo-2026", "retail_demo_1", ["chat:send"]),
    ("SA-2-001", "svc_after_sales_2", "Svc-Demo-2026", "retail_demo_2", ["chat:send"]),
]

def seed_platform() -> str:
    """重建身份库 platform.db（幂等：先删旧文件）。返回库文件路径。"""
    platform_path = os.path.join(TENANT_DIR, "platform.db")
    if os.path.exists(platform_path):
        os.remove(platform_path)
    conn = sqlite3.connect(platform_path)
    try:
        conn.executescript(PLATFORM_DDL)
        conn.executemany(
            "INSERT INTO tenants(id, name, seat_limit, created_at) VALUES(?,?,?,?)",
            PLATFORM_TENANTS,
        )
        user_rows = []
        for uid, username, password, tenant_id, role in PLATFORM_USERS:
            salt = secrets.token_hex(8)
            user_rows.append(
                (uid, username, hash_secret(password, salt), salt, username,
                 tenant_id, role, 1, FIXED_TS)
            )
        conn.executemany(
            "INSERT INTO users(id, username, password_hash, password_salt, display_name,"
            " tenant_id, role, active, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            user_rows,
        )
        sa_rows = []
        for sa_id, name, client_secret, tenant_id, actions in PLATFORM_SERVICE_ACCOUNTS:
            salt = secrets.token_hex(8)
            sa_rows.append(
                (sa_id, name, hash_secret(client_secret, salt), salt,
                 json.dumps(actions), tenant_id, 1, FIXED_TS)
            )
        conn.executemany(
            "INSERT INTO service_accounts(id, name, client_secret_hash, client_secret_salt,"
            " actions, tenant_id, active, created_at) VALUES(?,?,?,?,?,?,?,?)",
            sa_rows,
        )
        conn.executemany(
            "INSERT INTO tenant_config(tenant_id, gateway_mode, fast_base_url,"
            " quality_base_url, api_key_ref, rate_limit_rps, updated_at)"
            " VALUES(?,?,?,?,?,?,?)",
            TENANT_CONFIG_DEFAULTS,
        )
        conn.commit()
    finally:
        conn.close()
    return platform_path


def main() -> None:
    os.makedirs(TENANT_DIR, exist_ok=True)
    for tenant_id, data in TENANTS.items():
        seed_tenant(tenant_id, data)
    seed_platform()
    print("合成演示数据已生成：2 租户 × 3 商品 × 3 订单")
    print("合成演示账号已生成：6 用户 + 2 服务账号（凭据为合成演示值，生产禁用）")


if __name__ == "__main__":
    main()
