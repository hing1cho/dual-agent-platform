"""T01 种子数据测试：幂等、synthetic 全 1、2 租户×20/50（B-S5 T01 授权迁移）、租户 2 数据差异化。

切片 2 扩展：身份库 platform.db（2 租户/6 用户/2 服务账号、pbkdf2 可复核、
svc actions 白名单字面量、幂等重跑计数不变）。
A M1 扩展（specs/a-m1-skeleton tasks T02 授权严格化同步，0013 课二）：3 租户/9 用户/
factory_demo 席位 5+工厂最小库——B 侧行值零改动（加行不改行）。
A M4-1 扩展（specs/a-m4-1-cpq tasks T01+D-T01-1 用户亲批 2026-11-20）：4 租户/11 用户/
factory_demo_2 席位 5+双工厂租户库——计数严格化（只增不减），B 行值零改动不变。
"""
import hashlib
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data.synthetic.seed import PBKDF2_ITERATIONS, main as seed_main  # noqa: E402


def _db(name):
    return sqlite3.connect(os.path.join(TENANT_DIR, f"{name}.db"))


def _platform_conn(tmp_path):
    return sqlite3.connect(os.path.join(tmp_path, "platform.db"))


def test_seed_builds_two_tenants_with_expected_rows(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    files = sorted(os.listdir(tmp_path))
    # 切片 2：身份库 platform.db 与租户库并存
    # A M1 T02：factory_demo.db 最小库入列（严格化同步，B 两侧库断言零改动）
    # A M4-1 T01（D-T01-1 用户亲批 2026-11-20）：factory_demo_2.db 入列
    assert files == ["factory_demo.db", "factory_demo_2.db", "platform.db",
                     "retail_demo_1.db", "retail_demo_2.db"]
    for name in ("retail_demo_1", "retail_demo_2"):
        conn = _db(name) if tmp_path is None else sqlite3.connect(os.path.join(tmp_path, f"{name}.db"))
        n_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        n_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        assert (n_products, n_orders) == (20, 50), name  # B-S5 T01 授权迁移：3×3→20/50
        assert conn.execute("SELECT COUNT(*) FROM products WHERE synthetic!=1").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM orders WHERE synthetic!=1").fetchone()[0] == 0
        conn.close()


def test_seed_idempotent_same_row_counts(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    seed_main()  # 重跑幂等：先删旧库重建，行数不变
    conn = sqlite3.connect(os.path.join(tmp_path, "retail_demo_1.db"))
    assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 20
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 50
    conn.close()


def test_seed_first_order_ids_and_tenant2_differentiation(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    c1 = sqlite3.connect(os.path.join(tmp_path, "retail_demo_1.db"))
    c2 = sqlite3.connect(os.path.join(tmp_path, "retail_demo_2.db"))
    assert c1.execute("SELECT id FROM orders ORDER BY id LIMIT 1").fetchone()[0] == "SO-1-001"
    assert c2.execute("SELECT id FROM orders ORDER BY id LIMIT 1").fetchone()[0] == "SO-2-001"
    p1 = c1.execute("SELECT name FROM products ORDER BY id LIMIT 1").fetchone()[0]
    p2 = c2.execute("SELECT name FROM products ORDER BY id LIMIT 1").fetchone()[0]
    assert p2 == "碳钢螺栓 M10"
    assert p2 != p1  # 不允许镜像，跨租户内容泄漏才可测
    assert c1.execute("SELECT created_at FROM orders LIMIT 1").fetchone()[0] == "2026-11-14T00:00:00"
    c1.close()
    c2.close()


# ============ 切片 2：身份库 platform.db ============


def test_platform_db_exists_with_expected_counts(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = _platform_conn(tmp_path)
    # A M1 T02 严格化同步：tenants 2→3/users 6→9/seats 增 factory_demo=5（加行不改行）
    # A M4-1 T01 严格化同步（D-T01-1 用户亲批 2026-11-20）：tenants 3→4/users
    # 9→11/seats 增 factory_demo_2=5（计数加严；B 行值零改动不变）
    assert conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] == 4
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 11
    assert conn.execute("SELECT COUNT(*) FROM service_accounts").fetchone()[0] == 2
    seats = dict(conn.execute("SELECT id, seat_limit FROM tenants").fetchall())
    assert seats == {"factory_demo": 5, "factory_demo_2": 5,
                     "retail_demo_1": 5, "retail_demo_2": 2}
    # 种子不含任何已签发 token（登出=删行，签发只在登录时发生）
    assert conn.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()[0] == 0
    conn.close()


def test_platform_admin1_password_hash_verifiable(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = _platform_conn(tmp_path)
    row = conn.execute(
        "SELECT password_hash, password_salt FROM users WHERE username='admin_1'"
    ).fetchone()
    conn.close()
    assert row is not None
    stored_hash, salt_hex = row
    # 同算法+同 salt 复核（pbkdf2_hmac sha256 / 100_000 / salt hex 解码）
    recomputed = hashlib.pbkdf2_hmac(
        "sha256", b"Admin-Demo-2026", bytes.fromhex(salt_hex), PBKDF2_ITERATIONS
    ).hex()
    assert stored_hash == recomputed
    # 错误密码不得匹配
    wrong = hashlib.pbkdf2_hmac(
        "sha256", b"wrong-password", bytes.fromhex(salt_hex), PBKDF2_ITERATIONS
    ).hex()
    assert stored_hash != wrong


def test_platform_service_account_actions_whitelist_literal(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = _platform_conn(tmp_path)
    rows = dict(
        conn.execute("SELECT name, actions FROM service_accounts").fetchall()
    )
    conn.close()
    assert rows["svc_after_sales_1"] == '["chat:send"]'
    assert rows["svc_after_sales_2"] == '["chat:send"]'


def test_platform_seed_idempotent_counts_unchanged(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    seed_main()  # 重跑幂等：先删 platform.db 重建，计数不变
    conn = _platform_conn(tmp_path)
    # A M1 T02 严格化同步：tenants 2→3/users 6→9（svc 账户数不变=2）
    # A M4-1 T01 严格化同步（D-T01-1 用户亲批 2026-11-20）：tenants 3→4/users 9→11
    assert conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] == 4
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 11
    assert conn.execute("SELECT COUNT(*) FROM service_accounts").fetchone()[0] == 2
    conn.close()
