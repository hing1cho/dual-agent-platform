"""T06 中间件 + 统一错误包络 + denied 审计测试（API 级，起服务；禁用 TestClient）。

口径：specs.md S2（鉴权全覆盖+白名单）/ S6（包络三键）/ S7（denied 恰 1 行；
成功恰 3 行不变式；422 不写审计）/ S4（跨租户存在性不泄漏）。
每用例前 reset_state()（reseed+truncate）。模块级起停服务，全部用例复用。
"""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    BASE, audit_rows, get, jbody, login, post, reset_state, start_server, stop_server,
)

ENVELOPE_KEYS = {"code", "message", "request_id"}


def _norm(raw: bytes) -> bytes:
    """归一 request_id 后返回原始字节（存在性不泄漏的逐字节比较不比 request_id）。"""
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def test_health_whitelisted_no_token(fresh):
    st, raw = get(fresh, "/api/health")
    assert st == 200 and jbody(raw) == {"ok": True}
    assert audit_rows() == []  # 白名单端点不写审计


def test_chat_without_token_401_envelope_and_denied(fresh):
    st, raw = post(fresh, "/api/chat", body={"session_id": None, "text": "我要退款"})
    body = jbody(raw)
    assert st == 401
    assert set(body) == {"error"} and set(body["error"]) == ENVELOPE_KEYS
    assert body["error"]["code"] == "E_AUTH"
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 1
    assert denied[0]["detail"]["error_code"] == "E_AUTH"
    assert denied[0]["tenant_id"] is None and denied[0]["session_id"] is None
    assert set(denied[0]) == {"ts", "request_id", "tenant_id", "session_id", "step", "detail"}


def test_chat_with_invalid_token_401_and_denied(fresh):
    st, raw = post(fresh, "/api/chat", token="f" * 24,
                   body={"session_id": None, "text": "我要退款"})
    assert st == 401 and jbody(raw)["error"]["code"] == "E_AUTH"
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 1 and denied[0]["detail"]["error_code"] == "E_AUTH"


def test_viewer_chat_403_forbidden_and_denied(fresh):
    token = login(fresh, "viewer_1", "Viewer-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款"})
    body = jbody(raw)
    assert st == 403
    assert body["error"]["code"] == "E_FORBIDDEN"
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 1
    assert denied[0]["detail"]["error_code"] == "E_FORBIDDEN"
    assert denied[0]["tenant_id"] == "retail_demo_1"  # 已知则记


def test_cross_tenant_session_404_identity_non_leak(fresh):
    t1_token = login(fresh, "agent_1", "Agent-Demo-2026")
    t2_token = login(fresh, "agent_2", "Agent-Demo-2026")
    # agent_2 建一个租户 2 真实会话（存在）
    st, raw = post(fresh, "/api/chat", token=t2_token,
                   body={"session_id": None, "text": "我要退款"})
    t2_session = jbody(raw)["session_id"]
    # agent_1 越权查 tenant2 session → 404 E_CROSS_TENANT + denied 1 行
    st1, raw1 = post(fresh, "/api/chat", token=t1_token,
                     body={"session_id": t2_session, "text": "我要退款"})
    assert st1 == 404 and jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    # 与"session 不存在"响应逐字节一致（归一 request_id 后）——存在性不泄漏
    st2, raw2 = post(fresh, "/api/chat", token=t1_token,
                     body={"session_id": "sess-000000000000", "text": "我要退款"})
    assert st2 == 404
    assert _norm(raw1) == _norm(raw2)
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 2
    assert all(d["detail"]["error_code"] == "E_CROSS_TENANT" for d in denied)


def test_success_path_audit_exactly_3_lines(fresh):
    """非 refund resolved 路径主不变式（契约 §6）：恰 3 行（login 不写审计）。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "物流到哪了"})
    body = jbody(raw)
    assert st == 200 and body["status"] == "resolved" and body["billable"] is True
    rows = [r for r in audit_rows() if r["request_id"] == body["request_id"]]
    assert [r["step"] for r in rows] == ["received", "judged", "metered"]
    assert len(audit_rows()) == 3  # 全文件恰 3 行（login 不写审计）


def test_refund_success_audit_4_lines_with_refund_step(fresh):
    """契约 §6 例外一（C03 登记，D9 接线落地）：退款成功路径恰 4 行
    received→judged→refund→metered，refund detail 形状 {"order_id","amount_cents",
    "status"}（M3 批次 design §2 逐字）。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    # SEC1 S2 口径：退款执行语义用点名订单（未点名=守卫转人工 3 行）
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    body = jbody(raw)
    assert st == 200 and body["status"] == "resolved" and body["billable"] is True
    rows = [r for r in audit_rows() if r["request_id"] == body["request_id"]]
    assert [r["step"] for r in rows] == ["received", "judged", "refund", "metered"]
    assert len(audit_rows()) == 4  # 全文件恰 4 行（login 不写审计）
    refund_row = [r for r in rows if r["step"] == "refund"][0]
    assert refund_row["detail"] == {"order_id": "SO-1-001", "amount_cents": 2400,
                                    "status": "executed",
                                    "after_sales_id": refund_row["detail"]["after_sales_id"]}
    assert refund_row["tenant_id"] == "retail_demo_1"  # SEC1 S10 行级租户在场


def test_empty_text_422_validation_no_audit(fresh):
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "   "})
    body = jbody(raw)
    assert st == 422 and body["error"]["code"] == "E_VALIDATION"
    assert set(body["error"]) == ENVELOPE_KEYS
    assert audit_rows() == []  # 422 不写审计（C02 口径）


def test_logout_invalidates_token_http(fresh):
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/auth/logout", token=token)
    assert st == 200 and jbody(raw) == {"ok": True}
    # 再用该 token → 401 E_AUTH + denied
    st2, raw2 = post(fresh, "/api/chat", token=token,
                     body={"session_id": None, "text": "我要退款"})
    assert st2 == 401 and jbody(raw2)["error"]["code"] == "E_AUTH"
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 1
    # 无效 token 登出也 401
    st3, raw3 = post(fresh, "/api/auth/logout", token="f" * 24)
    assert st3 == 401 and jbody(raw3)["error"]["code"] == "E_AUTH"
