"""T04 数据访问层租户作用域测试：open_tenant_db 注册表校验 + 路径穿越防护。

口径：specs.md S4（租户身份唯一来源；穿越/未注册一律拒绝）；
ScopeError 由中间件层映射 404 E_CROSS_TENANT（T06 落地）。
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.tenants.db import ScopeError, open_tenant_db  # noqa: E402
from data.synthetic.seed import main as seed_main  # noqa: E402


@pytest.fixture()
def tenants_dir(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    return tmp_path


def test_open_registered_tenant_returns_correct_db(tenants_dir):
    conn = open_tenant_db("retail_demo_1", base_dir=str(tenants_dir))
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 50  # B-S5 T01 授权迁移：3→50
    name = conn.execute("SELECT name FROM products WHERE id='P-1-001'").fetchone()[0]
    assert name == "不锈钢螺栓 M8"  # 租户 1 的数据
    assert conn.execute("SELECT COUNT(*) FROM products WHERE id='P-2-001'").fetchone()[0] == 0
    conn.close()


def test_open_tenant_db_readonly_blocks_write(tenants_dir):
    conn = open_tenant_db("retail_demo_1", base_dir=str(tenants_dir), readonly=True)
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 50  # B-S5 T01 授权迁移：3→50
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("INSERT INTO products(id, name, price_cents, stock)"
                     " VALUES('X-1','x',1,1)")
    conn.close()


@pytest.mark.parametrize(
    "bad",
    [
        "retail_demo_1/../platform",   # 穿越到身份库
        "..",                          # 纯上跳
        "retail_demo_1/../../etc",     # 多级穿越
        "platform",                    # 正则合法但不在注册表（命中身份库文件名）
        "no_such_tenant",              # 正则合法但未注册
        "",                            # 空串
        None,                          # 非字符串
        "retail-demo-1",               # 连字符不在 ^[A-Za-z0-9_]+$
    ],
)
def test_open_tenant_db_rejects_traversal_and_unregistered(bad, tenants_dir):
    with pytest.raises(ScopeError):
        open_tenant_db(bad, base_dir=str(tenants_dir))


def test_registry_is_single_source_of_truth(tenants_dir):
    # 注册表删行后，即便库文件仍在磁盘上也不可打开（注册表=唯一来源）
    conn = sqlite3.connect(os.path.join(tenants_dir, "platform.db"))
    conn.execute("DELETE FROM tenants WHERE id='retail_demo_2'")
    conn.commit()
    conn.close()
    assert os.path.exists(os.path.join(tenants_dir, "retail_demo_2.db"))
    with pytest.raises(ScopeError):
        open_tenant_db("retail_demo_2", base_dir=str(tenants_dir))


def test_scope_error_message_is_uniform():
    # 默认 message 固定且不含租户标识（S4 存在性不泄漏：不区分不存在/越权）
    msg = ScopeError().message
    assert msg
    assert "retail_demo" not in msg
    assert "platform" not in msg
