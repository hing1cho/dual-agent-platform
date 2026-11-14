"""T05 席位薄层测试（specs.md S8）：并发人类 token 上限、登出释放、svc 不占席位。"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.tenants.auth import SeatError, login_service, login_user, logout  # noqa: E402
from data.synthetic.seed import main as seed_main  # noqa: E402


@pytest.fixture()
def platform_db(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = sqlite3.connect(os.path.join(tmp_path, "platform.db"))
    yield conn
    conn.close()


def test_seat_available_login_ok(platform_db):
    # tenant2（limit 2）：1 个人类 token < 2 → 登录成功
    result = login_user(platform_db, "admin_2", "Admin-Demo-2026")
    assert result["token"]


def test_seat_exhausted_next_human_login_raises(platform_db):
    # tenant2：2 个人类 token 达上限 → 第 3 个人类登录 SeatError
    login_user(platform_db, "admin_2", "Admin-Demo-2026")
    login_user(platform_db, "agent_2", "Agent-Demo-2026")
    with pytest.raises(SeatError) as exc:
        login_user(platform_db, "viewer_2", "Viewer-Demo-2026")
    assert "seat_limit_exceeded" in exc.value.message
    # 被拒登录不写 token
    n = platform_db.execute(
        "SELECT COUNT(*) FROM auth_tokens WHERE tenant_id='retail_demo_2'"
    ).fetchone()[0]
    assert n == 2


def test_logout_releases_seat(platform_db):
    a = login_user(platform_db, "admin_2", "Admin-Demo-2026")["token"]
    login_user(platform_db, "agent_2", "Agent-Demo-2026")  # 占满
    logout(platform_db, a)  # 释放
    result = login_user(platform_db, "viewer_2", "Viewer-Demo-2026")  # 可再登录
    assert result["token"]


def test_tenant1_limit5_not_triggered(platform_db):
    # tenant1（limit 5）：3 个用户各 1 token=3 < 5，不触发
    for username, password in [
        ("admin_1", "Admin-Demo-2026"),
        ("agent_1", "Agent-Demo-2026"),
        ("viewer_1", "Viewer-Demo-2026"),
    ]:
        assert login_user(platform_db, username, password)["token"]


def test_service_login_not_blocked_by_full_human_seats(platform_db):
    # tenant2 人类席位占满后：svc 登录仍放行（service 不占人类席位、不受其上限约束）
    login_user(platform_db, "admin_2", "Admin-Demo-2026")
    login_user(platform_db, "agent_2", "Agent-Demo-2026")
    result = login_service(platform_db, "svc_after_sales_2", "Svc-Demo-2026")
    assert result["token"]
    # 人类登录仍被拒（svc token 未释放/未占用人类席位计数）
    with pytest.raises(SeatError):
        login_user(platform_db, "viewer_2", "Viewer-Demo-2026")


def test_seat_count_excludes_service_tokens(platform_db):
    # 席位计数只算 principal_type='user'：svc 在场不改变人类可用席位数
    login_service(platform_db, "svc_after_sales_2", "Svc-Demo-2026")
    login_user(platform_db, "admin_2", "Admin-Demo-2026")
    a = login_user(platform_db, "agent_2", "Agent-Demo-2026")["token"]  # 2 人类=满
    logout(platform_db, a)
    login_user(platform_db, "viewer_2", "Viewer-Demo-2026")  # 释放后可登录（svc 仍在）
