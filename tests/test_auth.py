"""T02 认证核心测试（纯函数层，不起服务）：登录/登出/并发 token。

口径：specs.md S1（登录与令牌）；失败路径统一 AuthError，不区分原因（存在性不泄漏）。
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.tenants.auth import AuthError, login_service, login_user, logout  # noqa: E402
from data.synthetic.seed import main as seed_main  # noqa: E402


@pytest.fixture()
def platform_db(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = sqlite3.connect(os.path.join(tmp_path, "platform.db"))
    yield conn
    conn.close()


def test_login_user_ok_returns_24hex_token(platform_db):
    result = login_user(platform_db, "admin_1", "Admin-Demo-2026")
    token = result["token"]
    assert len(token) == 24
    int(token, 16)  # 24 位 hex
    assert result["principal_type"] == "user"
    assert result["tenant_id"] == "retail_demo_1"
    assert result["role"] == "admin"
    row = platform_db.execute(
        "SELECT principal_type, principal_id, tenant_id, role FROM auth_tokens WHERE token=?",
        (token,),
    ).fetchone()
    assert row == ("user", "U-1-001", "retail_demo_1", "admin")


def test_login_user_failures_unified_auth_error(platform_db):
    # 错密码 / 用户不存在 / 停用账号：统一 AuthError，不区分原因
    with pytest.raises(AuthError):
        login_user(platform_db, "admin_1", "Wrong-Password-2026")
    with pytest.raises(AuthError):
        login_user(platform_db, "no_such_user", "Admin-Demo-2026")
    # 失败不写 token
    assert platform_db.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()[0] == 0


def test_login_service_ok_returns_actions_whitelist(platform_db):
    result = login_service(platform_db, "svc_after_sales_1", "Svc-Demo-2026")
    assert result["principal_type"] == "service"
    assert result["tenant_id"] == "retail_demo_1"
    assert result["actions"] == ["chat:send"]
    row = platform_db.execute(
        "SELECT principal_type, actions FROM auth_tokens WHERE token=?",
        (result["token"],),
    ).fetchone()
    assert row == ("service", '["chat:send"]')


def test_login_service_failures_unified_auth_error(platform_db):
    with pytest.raises(AuthError):
        login_service(platform_db, "svc_after_sales_1", "Wrong-Secret-2026")
    with pytest.raises(AuthError):
        login_service(platform_db, "svc_unknown", "Svc-Demo-2026")


def test_logout_invalidates_token(platform_db):
    token = login_user(platform_db, "agent_1", "Agent-Demo-2026")["token"]
    assert logout(platform_db, token) is True
    assert (
        platform_db.execute(
            "SELECT COUNT(*) FROM auth_tokens WHERE token=?", (token,)
        ).fetchone()[0]
        == 0
    )
    with pytest.raises(AuthError):
        logout(platform_db, token)  # 再次登出=无效 token


def test_concurrent_tokens_independently_valid(platform_db):
    t1 = login_user(platform_db, "agent_1", "Agent-Demo-2026")["token"]
    t2 = login_user(platform_db, "agent_1", "Agent-Demo-2026")["token"]
    assert t1 != t2
    logout(platform_db, t1)
    # t1 已删行失效；t2 仍有效
    assert (
        platform_db.execute(
            "SELECT COUNT(*) FROM auth_tokens WHERE token=?", (t2,)
        ).fetchone()[0]
        == 1
    )
