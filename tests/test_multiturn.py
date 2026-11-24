"""B-S14 T01 助手回复落库（API 级，起服务；禁用 TestClient）。

授权链=CHANGE-PLAN-B14-L1-v1+specs/b-s14-multiturn specs.md S1/tasks T01
（messages 计数断言严格化授权=proposal 盘点清单）。
口径：
- chat 链响应组装后 messages 追加 role=assistant 行（text=最终答案 finalize 后，
  request_id/session 同）——四结局（resolved/escalated/unresolved/shadow）全落；
- 判定/计量/审计语义零改动（messages=业务库，审计步序不变式不受影响）；
- 同 session 第二轮历史含 user+assistant 交替行。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    BASE, audit_rows, jbody, login, post, reset_state, start_server, stop_server,
)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TENANT1_DB = os.path.join(REPO, "data", "tenants", "retail_demo_1.db")
PLATFORM_DB = os.path.join(REPO, "data", "tenants", "platform.db")
SHADOW_PREFIX = "影子建议（不对外发送，合成演示数据）"


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _messages(sid):
    conn = sqlite3.connect(TENANT1_DB)
    try:
        return conn.execute(
            "SELECT role, text, request_id, created_at FROM messages"
            " WHERE session_id=? ORDER BY id", (sid,)).fetchall()
    finally:
        conn.close()


def _set_shadow(tenant, mode):
    from base.workflow.shadow import ensure_shadow_columns
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        ensure_shadow_columns(conn)
        conn.execute("UPDATE tenant_config SET shadow_mode=? WHERE tenant_id=?",
                     (mode, tenant))
        conn.commit()
    finally:
        conn.close()


def _audit_steps(rid):
    return [r["step"] for r in audit_rows() if r["request_id"] == rid]


def test_assistant_row_lands_resolved(fresh):
    token = login(BASE, "admin_1", "Admin-Demo-2026")
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    r = jbody(raw)
    assert st == 200 and r["status"] == "resolved"
    msgs = _messages(r["session_id"])
    assert [m[0] for m in msgs] == ["user", "assistant"], msgs
    assert msgs[0][1] == "我要退款 订单 SO-1-001"
    # assistant 行=最终答案（finalize 后）+request_id 同
    assert msgs[1][1] == r["answer"]
    assert msgs[1][2] == r["request_id"]
    assert msgs[1][3]  # created_at 非空（装配层取钟口径）


def test_assistant_row_lands_escalated(fresh):
    token = login(BASE, "admin_1", "Admin-Demo-2026")
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要投诉"})
    r = jbody(raw)
    assert st == 200 and r["status"] == "escalated"
    msgs = _messages(r["session_id"])
    assert [m[0] for m in msgs] == ["user", "assistant"], msgs
    assert msgs[1][1] == r["answer"] and msgs[1][2] == r["request_id"]


def test_assistant_row_lands_unresolved(fresh):
    token = login(BASE, "admin_1", "Admin-Demo-2026")
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": "xyzzyqwerty123"})
    r = jbody(raw)
    assert st == 200 and r["status"] == "unresolved"
    msgs = _messages(r["session_id"])
    assert [m[0] for m in msgs] == ["user", "assistant"], msgs
    assert msgs[1][1] == r["answer"] and msgs[1][2] == r["request_id"]


def test_assistant_row_lands_shadow(fresh):
    """影子模式：assistant 行=影子建议文本（含前缀，design §1）。"""
    _set_shadow("retail_demo_1", 1)
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        r = jbody(raw)
        assert st == 200 and r["status"] == "resolved" and r["shadow"] is True
        msgs = _messages(r["session_id"])
        assert [m[0] for m in msgs] == ["user", "assistant"], msgs
        assert msgs[1][1] == r["answer"]
        assert msgs[1][1].startswith(SHADOW_PREFIX)
    finally:
        _set_shadow("retail_demo_1", 0)


def test_alternating_history_second_turn(fresh):
    """同 session 第二轮：历史含 user+assistant 交替行（S1 第二条）。"""
    token = login(BASE, "admin_1", "Admin-Demo-2026")
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": "订单 SO-1-001 到哪了"})
    r1 = jbody(raw)
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": r1["session_id"], "text": "快递到哪了"})
    r2 = jbody(raw)
    assert st == 200 and r2["session_id"] == r1["session_id"]
    msgs = _messages(r1["session_id"])
    assert [m[0] for m in msgs] == ["user", "assistant", "user", "assistant"], msgs
    assert msgs[2][1] == "快递到哪了"
    assert msgs[3][1] == r2["answer"]


def test_audit_steps_invariant_unaffected_by_assistant_row(fresh):
    """审计步序不变式零影响（S1：messages=业务库非审计）。"""
    token = login(BASE, "admin_1", "Admin-Demo-2026")
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    r1 = jbody(raw)
    # 退款路径=M3 D9 例外（契约 §6）：judged 后插 1 行 refund → 4 行
    assert _audit_steps(r1["request_id"]) == ["received", "judged", "refund",
                                              "metered"]
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要投诉"})
    r2 = jbody(raw)
    assert _audit_steps(r2["request_id"]) == ["received", "judged", "responded"]
