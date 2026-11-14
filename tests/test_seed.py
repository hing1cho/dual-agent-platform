"""T01 种子数据测试：幂等、synthetic 全 1、2 租户×3×3、租户 2 数据差异化。"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data.synthetic.seed import TENANT_DIR, main as seed_main  # noqa: E402


def _db(name):
    return sqlite3.connect(os.path.join(TENANT_DIR, f"{name}.db"))


def test_seed_builds_two_tenants_with_expected_rows(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    files = sorted(os.listdir(tmp_path))
    assert files == ["retail_demo_1.db", "retail_demo_2.db"]
    for name in ("retail_demo_1", "retail_demo_2"):
        conn = _db(name) if tmp_path is None else sqlite3.connect(os.path.join(tmp_path, f"{name}.db"))
        n_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        n_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        assert (n_products, n_orders) == (3, 3), name
        assert conn.execute("SELECT COUNT(*) FROM products WHERE synthetic!=1").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM orders WHERE synthetic!=1").fetchone()[0] == 0
        conn.close()


def test_seed_idempotent_same_row_counts(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    seed_main()  # 重跑幂等：先删旧库重建，行数不变
    conn = sqlite3.connect(os.path.join(tmp_path, "retail_demo_1.db"))
    assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 3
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
