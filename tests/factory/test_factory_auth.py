"""T01 FactoryAgent 骨架+auth 测试（specs/a-m1-skeleton specs.md S1，TDD 先写先红）。

单服务双域：factory 子应用挂既有 uvicorn app（/factory/api 前缀，design §1）——
不新建端口（0009 教训）。本文件覆盖：
- /factory/api/health 可用（挂载成功冒烟）；
- /factory/api/widget 可用+合成标注齐全（铁律 1：界面全覆盖）；
- factory_demo 用户 login/logout 全链路（复用 base.tenants 全套，S1 逐字）；
- 越权/坏凭据包络=契约 §2 八码同款（denied 审计 1 行，C02 形状）；
- 跨租户 404（A 凭据×B 会话，S3 采样；全组合矩阵在 test_factory_pen.py）；
- B 域零回归冒烟（挂载不破坏既有 /api/* 行为）。

A M1 骨架期 factory_demo 用户由测试夹具自备（INSERT OR IGNORE，凭据常量与本切片
T02 正式种子逐字一致）；T02 后 reset_state() 种子先行，夹具写入变幂等空操作。
API 调用一律经 tests.helpers（check_network 白名单承载，本文件零出站调用点字面量）。
"""
import os
import re
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from base.tenants.auth import hash_secret  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state, start_server,
    stop_server,
)

FACTORY_TENANT = "factory_demo"
FACTORY_SEAT_LIMIT = 5
FIXED_TS = "2026-11-14T00:00:00"
# 凭据常量（合成演示值，生产禁用）：T02 正式种子逐字采用，夹具先备同值
FACTORY_USERS = [
    ("U-F-001", "admin_f1", "Admin-Demo-2026", FACTORY_TENANT, "admin"),
    ("U-F-002", "knowledge_engineer_1", "KE-Demo-2026", FACTORY_TENANT,
     "knowledge_engineer"),
    ("U-F-003", "approver_1", "AP-Demo-2026", FACTORY_TENANT, "approver"),
]


def _norm(raw: bytes) -> bytes:
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def _provision_factory_rows():
    """夹具自备 factory_demo 租户行+最小租户库（INSERT OR IGNORE：T02 种子先行后=幂等空操作）。

    租户库 schema=design §3 子集（骨架期只用 sessions/messages，不建 orders——T02
    正式种子逐字采用同款 DDL）。
    """
    conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", "platform.db"))
    try:
        conn.execute(
            "INSERT OR IGNORE INTO tenants(id, name, seat_limit, created_at)"
            " VALUES(?,?,?,?)",
            (FACTORY_TENANT, "机加工演示租户（合成演示数据）", FACTORY_SEAT_LIMIT, FIXED_TS))
        for uid, username, password, tenant_id, role in FACTORY_USERS:
            salt = "0123456789abcdef"  # 夹具固定 salt（确定性；种子用随机 salt，登录不受影响）
            conn.execute(
                "INSERT OR IGNORE INTO users(id, username, password_hash, password_salt,"
                " display_name, tenant_id, role, active, created_at)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (uid, username, hash_secret(password, salt), salt, username,
                 tenant_id, role, 1, FIXED_TS))
        conn.commit()
    finally:
        conn.close()
    db_path = os.path.join(REPO_ROOT, "data", "tenants", f"{FACTORY_TENANT}.db")
    if not os.path.exists(db_path):  # 幂等：T02 种子重建后不覆盖
        db = sqlite3.connect(db_path)
        try:
            db.executescript(
                "CREATE TABLE IF NOT EXISTS sessions("
                " id TEXT PRIMARY KEY, tenant_id TEXT, created_at TEXT);"
                "CREATE TABLE IF NOT EXISTS messages("
                " id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT,"
                " text TEXT, request_id TEXT, created_at TEXT);"
                "CREATE TABLE IF NOT EXISTS billable_events("
                " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT, session_id TEXT,"
                " event_type TEXT, created_at TEXT);")
            db.commit()
        finally:
            db.close()


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    _provision_factory_rows()
    return base


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


# ---------- 挂载冒烟：health/widget（S1 THEN 前半） ----------


def test_factory_health_ok(fresh):
    st, raw = get(fresh, "/factory/api/health")
    assert st == 200
    assert jbody(raw) == {"ok": True}


def test_factory_widget_has_synthetic_marking(fresh):
    st, raw = get(fresh, "/factory/api/widget")
    assert st == 200
    html = raw.decode()
    assert "合成演示数据" in html and "非模型判定" in html  # 铁律 1 界面标注


# ---------- login/logout 全链路（复用 base.tenants，S1） ----------


def test_factory_login_logout_roundtrip(fresh):
    st, raw = post(fresh, "/factory/api/auth/login",
                   body={"username": "admin_f1", "password": "Admin-Demo-2026"})
    assert st == 200
    body = jbody(raw)
    assert body["principal_type"] == "user"
    assert body["tenant_id"] == FACTORY_TENANT
    assert body["role"] == "admin"
    assert body["request_id"]
    token = body["token"]
    st_l, raw_l = post(fresh, "/factory/api/auth/logout", token=token)
    assert st_l == 200 and jbody(raw_l) == {"ok": True}
    # 登出后 token 立即失效（再登出=401 E_AUTH+denied 1 行，B 同款包络）
    st2, raw2 = post(fresh, "/factory/api/auth/logout", token=token)
    assert st2 == 401 and jbody(raw2)["error"]["code"] == "E_AUTH"
    assert _denied_count() == 1


def test_factory_login_all_three_roles(fresh):
    for username, password, role in [
            ("admin_f1", "Admin-Demo-2026", "admin"),
            ("knowledge_engineer_1", "KE-Demo-2026", "knowledge_engineer"),
            ("approver_1", "AP-Demo-2026", "approver")]:
        st, raw = post(fresh, "/factory/api/auth/login",
                       body={"username": username, "password": password})
        assert st == 200, (username, st, raw[:200])
        assert jbody(raw)["role"] == role
    assert _denied_count() == 0


def test_factory_login_bad_credentials_same_envelope(fresh):
    # 存在性不泄漏：错密码与不存在用户同响应（归一后逐字节一致）+各 1 行 denied
    st1, raw1 = post(fresh, "/factory/api/auth/login",
                     body={"username": "admin_f1", "password": "wrong-password"})
    st2, raw2 = post(fresh, "/factory/api/auth/login",
                     body={"username": "no_such_user", "password": "whatever"})
    assert st1 == st2 == 401
    assert jbody(raw1)["error"]["code"] == "E_AUTH"
    assert _norm(raw1) == _norm(raw2)
    assert _denied_count() == 2


def test_factory_login_missing_fields_422_no_audit(fresh):
    st, raw = post(fresh, "/factory/api/auth/login", body={"username": "admin_f1"})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    st2, raw2 = post(fresh, "/factory/api/auth/login", body="not-a-dict")
    assert st2 == 422
    assert _denied_count() == 0  # 422 不写审计（C02 口径）


def test_factory_login_seat_limit(fresh):
    # 席位薄层（S8）：factory_demo seat_limit=5，连续登录到上限→第 6 次 SeatError
    for _ in range(FACTORY_SEAT_LIMIT):
        st, raw = post(fresh, "/factory/api/auth/login",
                       body={"username": "knowledge_engineer_1", "password": "KE-Demo-2026"})
        assert st == 200
    st, raw = post(fresh, "/factory/api/auth/login",
                   body={"username": "knowledge_engineer_1", "password": "KE-Demo-2026"})
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    assert "seat_limit_exceeded" in jbody(raw)["error"]["message"]
    assert _denied_count() == 1  # 席位耗尽=denied 1 行（B 同款）


# ---------- 跨租户 404 采样（S3；全组合矩阵在 test_factory_pen.py） ----------


def test_factory_creds_b_session_404_byte_identical(fresh):
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "我要退款"})
    b_session = jbody(raw0)["session_id"]
    admin_f1 = login(fresh, "admin_f1", "Admin-Demo-2026")  # role=admin→chat:send 放行
    st_exists, raw_exists = post(fresh, "/api/chat", token=admin_f1,
                                 body={"session_id": b_session, "text": "帮我查"})
    st_missing, raw_missing = post(fresh, "/api/chat", token=admin_f1,
                                   body={"session_id": "sess-000000000000", "text": "帮我查"})
    assert st_exists == st_missing == 404
    assert jbody(raw_exists)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw_exists) == _norm(raw_missing)  # 存在性不泄漏（S3 逐字节）
    assert _denied_count() == 2  # 两次越权各 1 行 denied


# ---------- B 域零回归冒烟（挂载不破坏既有 /api/*） ----------


def test_b_domain_unaffected_smoke(fresh):
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st1, raw1 = post(fresh, "/api/chat", token=token,
                     body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    assert st1 == 200 and jbody(raw1)["status"] == "resolved"
    # B 侧计量语义零改动（A 零计量另测）；SEC1 T01=S2 口径：退款执行语义用点名订单
    assert jbody(raw1)["billable"] is True
    assert _denied_count() == 0
