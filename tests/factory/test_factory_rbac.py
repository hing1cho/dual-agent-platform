"""T02 行业角色权限矩阵+A 域种子测试（specs/a-m1-skeleton specs.md S2，TDD 先写先红）。

- knowledge_engineer/approver 两角色动作穷举（FR-A01：行业角色权限矩阵用例全过；
  A M4-1 T06 严格化同步（specs/a-m4-1-cpq tasks T06+CHANGE-PLAN-A4-CPQ-v1 ③，
  A M1 预留位兑现）：knowledge_engineer+quote:write/approver+quote:approve——
  B 三角色行零 diff；动作全集 8→10 只增不减）；
- B 侧三角色矩阵零改动守护（子矩阵字面断言=admin/agent/viewer 行零 diff）；
- 席位/fail-closed 语义不因加行改变；
- A 域种子（design §3）：platform.db factory_demo 租户+3 用户+tenant_config
  pack_id=machining_query；factory_demo.db=sessions/messages 子集（不建 orders）。
  A M2 T08 严格化同步：knowledge 系表+factory ext+3 工艺卡种子（design §6）。

纯函数段无 I/O；种子段用 tmp_path 隔离（同 test_seed.py 口径）。
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from base.tenants.rbac import ROLE_MATRIX, authorize  # noqa: E402
from data.synthetic.seed import main as seed_main  # noqa: E402
from tests.factory.test_factory_auth import FACTORY_TENANT  # noqa: E402

ACTIONS = ["chat:send", "dashboard:view", "admin:users", "knowledge:manage",
           "knowledge:search", "admin:approve", "shadow:promote", "labels:write",
           "quote:write", "quote:approve",
           "workorder:manage"]  # A M4-1 T06 加值+A M4-2 T01 加值（只增不减）

# specs.md S2 逐字集合+A M4-1 T06 加值（quote:write/quote:approve 预留位兑现）
EXPECTED_A = {
    ("knowledge_engineer", "knowledge:manage"): True,
    ("knowledge_engineer", "knowledge:search"): True,
    ("knowledge_engineer", "chat:send"): True,
    ("knowledge_engineer", "dashboard:view"): True,
    ("knowledge_engineer", "admin:users"): False,
    ("knowledge_engineer", "admin:approve"): False,
    ("knowledge_engineer", "shadow:promote"): False,
    ("knowledge_engineer", "labels:write"): False,
    ("approver", "chat:send"): True,
    ("approver", "dashboard:view"): True,
    ("approver", "knowledge:manage"): False,
    ("approver", "knowledge:search"): False,
    ("approver", "admin:users"): False,
    ("approver", "admin:approve"): False,  # admin:approve 永不为行业角色
    ("knowledge_engineer", "quote:write"): True,   # A M4-1 T06（询盘/草稿/回流发起）
    ("knowledge_engineer", "quote:approve"): False,  # 签发仅 approver（铁律 7）
    ("approver", "quote:write"): False,   # 发起与审批分离（S6）
    ("approver", "quote:approve"): True,  # A M1 预留位兑现（CHANGE-PLAN-A4-CPQ-v1 ③）
    ("knowledge_engineer", "workorder:manage"): True,   # A M4-2 T01（设备工单域，S2 端点动作）
    ("approver", "workorder:manage"): False,  # A M4-2 T01（approver 不持=变更单①）
    ("approver", "shadow:promote"): False,
    ("approver", "labels:write"): False,
}

# B 侧三角色矩阵零改动守护（specs/refactor1-batch 后基线，逐字；加行不改行）。
# A M4-2 T01 严格化同步（D-T01-1 用户拍板 2026-11-21：workorder:manage 入
# admin 行=A/B 共用角色行加值，授权=CHANGE-PLAN-A4-2-v1 ①；agent/viewer 行
# 字面零 diff 不变；B 行为义务=run_eval 60/60 零回归+B 租户工单端点域守卫 404）
EXPECTED_B_ROWS = {
    "admin": {"chat:send", "dashboard:view", "admin:users",
              "knowledge:manage", "knowledge:search", "admin:approve",
              "shadow:promote", "labels:write", "workorder:manage"},
    "agent": {"chat:send", "dashboard:view", "knowledge:search", "labels:write"},
    "viewer": {"dashboard:view", "knowledge:search"},
}


def _user(role):
    return {"principal_type": "user", "principal_id": f"U-F-{role}", "role": role,
            "actions": None}


@pytest.mark.parametrize(
    "role,action,expected",
    [(role, action, expected) for (role, action), expected in EXPECTED_A.items()],
)
def test_factory_roles_exhaustive_2_roles_x_8_actions(role, action, expected):
    assert authorize(_user(role), action) is expected


def test_b_side_matrix_rows_zero_diff():
    """B 三角色行零改动守护：子矩阵逐字等于 B 基线（加行不改行）。"""
    for role, actions in EXPECTED_B_ROWS.items():
        assert ROLE_MATRIX[role] == actions, role


def test_role_matrix_keys_exact_five_roles():
    """矩阵键集合恰五角色：B 三角色+A 两角色，不发明其他角色。"""
    assert set(ROLE_MATRIX) == set(EXPECTED_B_ROWS) | {"knowledge_engineer", "approver"}


def test_fail_closed_semantics_unchanged_for_a_roles():
    """fail closed 语义不因加行改变：未知动作/非 dict/None 一律 False。"""
    assert authorize(_user("knowledge_engineer"), "unknown:action") is False
    assert authorize(_user("approver"), "unknown:action") is False
    assert authorize(None, "chat:send") is False
    assert authorize({"principal_type": "robot"}, "chat:send") is False


def test_service_whitelist_mechanism_unchanged():
    """svc 白名单机制不变（S2：service 白名单机制零改动）；svc 不进矩阵。"""
    svc = {"principal_type": "service", "principal_id": "SA-F", "role": None,
           "actions": ["chat:send"]}
    assert authorize(svc, "chat:send") is True
    assert authorize(svc, "dashboard:view") is False
    assert "knowledge_engineer" not in ROLE_MATRIX or authorize(
        {"principal_type": "service", "principal_id": "SA-F", "role": "knowledge_engineer",
         "actions": []}, "chat:send") is False  # svc 不按角色放行（数据驱动白名单）


# ---------- A 域种子（design §3） ----------


def _platform_conn(tmp_path):
    return sqlite3.connect(os.path.join(tmp_path, "platform.db"))


def test_seed_platform_db_factory_rows(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = _platform_conn(tmp_path)
    try:
        tenants = dict(conn.execute("SELECT id, seat_limit FROM tenants").fetchall())
        assert tenants[FACTORY_TENANT] == 5
        users = dict(conn.execute(
            "SELECT username, role FROM users WHERE tenant_id=?", (FACTORY_TENANT,)).fetchall())
        assert users == {"admin_f1": "admin",
                         "knowledge_engineer_1": "knowledge_engineer",
                         "approver_1": "approver"}
        pack_row = conn.execute(
            "SELECT pack_id FROM tenant_config WHERE tenant_id=?", (FACTORY_TENANT,)).fetchone()
        assert pack_row == ("machining_query",)
    finally:
        conn.close()


def test_seed_factory_db_minimal_schema(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    db = sqlite3.connect(os.path.join(tmp_path, f"{FACTORY_TENANT}.db"))
    try:
        tables = {r[0] for r in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        tables.discard("sqlite_sequence")  # AUTOINCREMENT 内部表，非 schema 子集成员
        # design §3+D-T05-2：sessions/messages+billable_events 空表（dashboard:view
        # 控制面可达性）；不建 orders/products 表。A M2 T08 严格化同步（specs/
        # a-m2-knowledge design §6+tasks T08 授权）：knowledge 系表+factory ext
        # 入列+3 份工艺卡种子（draft 待发布）。A M3 T03 严格化同步（specs/
        # a-m3-qa-eval tasks T03 预授权只增不减）：factory_replenish_tickets 入列。
        # A M4-1 T01 严格化同步（specs/a-m4-1-cpq tasks T01 预授权只增不减）：
        # CPQ 表族 9 表入列（rate_cards/inquiries/quotes/quote_layers/
        # quote_outcomes/parts/processes/equipment/materials）。
        # A M4-2 T03 严格化同步（specs/a-m4-2-ops-team-roi tasks T03 预授权
        # 只增不减）：factory_workorders 入列（设备工单 15 条种子）。
        # FTS5 虚表影子表非 schema 成员（同 sqlite_sequence 先例）
        tables = {t for t in tables if not t.startswith("knowledge_fts_")}
        assert tables == {"sessions", "messages", "billable_events",
                          "knowledge_docs", "knowledge_versions",
                          "knowledge_chunks", "knowledge_fts",
                          "factory_knowledge_ext",
                          "factory_replenish_tickets",
                          "factory_rate_cards", "factory_inquiries",
                          "factory_quotes", "factory_quote_layers",
                          "factory_quote_outcomes", "factory_parts",
                          "factory_processes", "factory_equipment",
                          "factory_materials", "factory_workorders"}
        assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
        assert db.execute(
            "SELECT COUNT(*) FROM knowledge_docs WHERE status='draft'"
        ).fetchone()[0] == 3
    finally:
        db.close()


def test_seed_factory_passwords_verifiable(tmp_path, monkeypatch):
    """种子凭据可登录复核（pbkdf2 同算法；凭据=合成演示值，与 tests/factory 夹具逐字一致）。"""
    from base.tenants.auth import hash_secret
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = _platform_conn(tmp_path)
    try:
        for username, password in [("admin_f1", "Admin-Demo-2026"),
                                   ("knowledge_engineer_1", "KE-Demo-2026"),
                                   ("approver_1", "AP-Demo-2026")]:
            row = conn.execute(
                "SELECT password_hash, password_salt FROM users WHERE username=?",
                (username,)).fetchone()
            assert row is not None, username
            stored, salt = row
            assert stored == hash_secret(password, salt), username
    finally:
        conn.close()


def test_seed_idempotent_factory_counts(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    seed_main()
    conn = _platform_conn(tmp_path)
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM tenants WHERE id=?", (FACTORY_TENANT,)).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM users WHERE tenant_id=?", (FACTORY_TENANT,)).fetchone()[0] == 3
        assert conn.execute(
            "SELECT COUNT(*) FROM tenant_config WHERE tenant_id=?",
            (FACTORY_TENANT,)).fetchone()[0] == 1
    finally:
        conn.close()


def test_b_seed_rows_untouched_by_a_increment(tmp_path, monkeypatch):
    """A 增量不触碰 B 种子行：retail 租户/用户/pack_id 与基线逐字一致。"""
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = _platform_conn(tmp_path)
    try:
        # A M4-1 T01 严格化同步（D-T01-1 用户亲批 2026-11-20：第二工厂租户全行入库，
        # 方向性=计数加严只增不减；B 种子行零改动守护语义不变=行值字面量零 diff）
        assert conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] == 4
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 11
        seats = dict(conn.execute("SELECT id, seat_limit FROM tenants").fetchall())
        assert seats["retail_demo_1"] == 5 and seats["retail_demo_2"] == 2
        b_packs = dict(conn.execute(
            "SELECT tenant_id, pack_id FROM tenant_config WHERE tenant_id LIKE 'retail%'"
        ).fetchall())
        assert b_packs == {"retail_demo_1": "retail_aftersales",
                           "retail_demo_2": "retail_aftersales"}
    finally:
        conn.close()
