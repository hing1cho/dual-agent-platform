"""长短期记忆用户级隔离回归。

短期记忆=会话级窗口，隔离键从 tenant_id 收紧为 (tenant_id, principal_id)；
长期记忆=user_facts，主键同样收紧。不可证明归属（旧会话 NULL / 无 principal）
一律不可达、不注入。判定护栏零触碰：本文件只测隔离层，不改 route/judge。
"""
import json
import os
import sqlite3
import sys
from datetime import datetime

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.helpers import BASE, jbody, login, post, reset_state, start_server, stop_server  # noqa: E402


def _err_code(resp):
    return json.loads(resp.body)["error"]["code"]


# ============ 短期记忆：会话归属 ============

def test_session_resolve_binds_principal(monkeypatch):
    """旧库缺列时幂等迁移；新建会话写 principal，跨用户/旧会话/不存在同拒绝。"""
    import apps.service.routers.chat as chat_mod

    monkeypatch.setattr(chat_mod, "_log_denied", lambda *a, **k: None)
    db = sqlite3.connect(":memory:")
    # 旧库形状：没有 principal_id 列；另插一条不可证明归属的历史会话
    db.execute("CREATE TABLE sessions(id TEXT PRIMARY KEY, tenant_id TEXT, created_at TEXT)")
    db.execute("INSERT INTO sessions VALUES('sess-legacy','t','2026-01-01T00:00:00')")
    db.commit()

    sid, err = chat_mod._resolve_session(db, None, "t", "U-A", "req-1")
    assert err is None and sid
    row = db.execute("SELECT principal_id FROM sessions WHERE id=?", (sid,)).fetchone()
    assert row == ("U-A",)

    # 同用户复用成功
    sid2, err = chat_mod._resolve_session(db, sid, "t", "U-A", "req-2")
    assert err is None and sid2 == sid

    # 跨用户 / 旧 NULL 会话 / 不存在会话：同一码（存在性不泄漏）
    for session, req in ((sid, "req-3"), ("sess-legacy", "req-4"),
                         ("sess-missing", "req-5")):
        got, err = chat_mod._resolve_session(db, session, "t", "U-B", req)
        assert got is None and _err_code(err) == "E_CROSS_TENANT"

    # 无 principal 不建会话（不可证明归属即不可达）
    got, err = chat_mod._resolve_session(db, None, "t", None, "req-6")
    assert got is None and _err_code(err) == "E_CROSS_TENANT"
    db.close()


# ============ 长期记忆：事实归属 ============

def test_facts_isolated_by_principal():
    from base.memory.facts import ensure_facts_schema, load_facts, upsert_facts

    db = sqlite3.connect(":memory:")
    ensure_facts_schema(db)
    upsert_facts(db, "t", "U-A", "s1", [("order_id", "SO-1-001")],
                 datetime(2026, 12, 2))
    upsert_facts(db, "t", "U-B", "s2", [("preference", "黑色")],
                 datetime(2026, 12, 2))
    assert load_facts(db, "t", "U-A") == [("order_id", "SO-1-001")]
    assert load_facts(db, "t", "U-B") == [("preference", "黑色")]
    assert load_facts(db, "t", None) == []  # 无身份不读
    assert upsert_facts(db, "t", None, "s3", [("order_id", "SO-1-999")],
                        datetime(2026, 12, 2)) == 0
    assert load_facts(db, "t", "U-B") == [("preference", "黑色")]
    db.close()


def test_legacy_tenant_facts_never_injected():
    """旧租户级 facts 迁移后 principal_id=NULL，任何用户都读不到。"""
    from base.memory.facts import ensure_facts_schema, load_facts, upsert_facts

    db = sqlite3.connect(":memory:")
    db.execute("""CREATE TABLE user_facts(
        tenant_id TEXT, fact_key TEXT, fact_value TEXT, source_session TEXT,
        created_at TEXT, updated_at TEXT, synthetic INTEGER,
        PRIMARY KEY(tenant_id, fact_key, fact_value))""")
    db.execute("INSERT INTO user_facts VALUES('t','order_id','SO-OLD','s0',"
               "'2026-01-01','2026-01-01',1)")
    db.commit()

    ensure_facts_schema(db)
    assert load_facts(db, "t", "U-A") == []
    assert load_facts(db, "t", "U-B") == []
    # 新写入走用户级主键，不覆盖/不读取旧 NULL 行
    upsert_facts(db, "t", "U-A", "s1", [("order_id", "SO-NEW")],
                 datetime(2026, 12, 2))
    assert load_facts(db, "t", "U-A") == [("order_id", "SO-NEW")]
    assert load_facts(db, "t", "U-B") == []
    legacy = db.execute("SELECT principal_id, fact_value FROM user_facts"
                        " WHERE fact_value='SO-OLD'").fetchall()
    assert legacy == [(None, "SO-OLD")]  # 保留但不注入
    db.close()


# ============ 端到端：同租户跨用户会话不可达 ============

@pytest.fixture(scope="module")
def main_server():
    proc = start_server()
    yield BASE
    stop_server(proc)


def _chat(token, text, session_id=None):
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": session_id, "text": text})
    return st, jbody(raw)


def test_cross_user_session_rejected_e2e(main_server):
    reset_state()
    token_a = login(BASE, "admin_1", "Admin-Demo-2026")
    token_b = login(BASE, "agent_1", "Agent-Demo-2026")
    st, r1 = _chat(token_a, "退货政策是什么")
    assert st == 200 and r1.get("session_id")

    # 用户 B 拿用户 A 的 session_id：与不存在会话同码同文案（存在性不泄漏）
    st_cross, cross = _chat(token_b, "退货政策是什么", r1["session_id"])
    st_missing, missing = _chat(token_b, "退货政策是什么", "sess-not-exist")
    assert st_cross == st_missing == 404
    assert cross["error"]["code"] == missing["error"]["code"] == "E_CROSS_TENANT"
    assert cross["error"]["message"] == missing["error"]["message"]

    # 原用户仍可复用自己的会话
    st_ok, ok = _chat(token_a, "超过 7 天还能退吗", r1["session_id"])
    assert st_ok == 200 and ok["session_id"] == r1["session_id"]
