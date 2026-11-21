"""S5 Agent service account 与动作白名单测试（API 级，design §8 命名文件）。

口径：specs.md S5——白名单内放行（与人类同审计链路）、白名单外动作
403 E_FORBIDDEN、跨租户数据路径 404 E_CROSS_TENANT，全部 denied 恰 1 行。
svc×dashboard 越权组合在 tests/pen_test_tenant.py（T08 dashboard 鉴权落地后）覆盖。
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    BASE, audit_rows, get, jbody, login, post, reset_state, start_server, stop_server,
)

ENVELOPE_KEYS = {"code", "message", "request_id"}


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _svc_login(base, client_id="svc_after_sales_1", client_secret="Svc-Demo-2026"):
    st, raw = post(base, "/api/auth/login",
                   body={"type": "service", "client_id": client_id,
                         "client_secret": client_secret})
    return st, raw


def test_svc_login_ok_returns_actions_whitelist(fresh):
    st, raw = _svc_login(fresh)
    body = jbody(raw)
    assert st == 200
    assert body["principal_type"] == "service"
    assert body["actions"] == ["chat:send"]
    assert body["tenant_id"] == "retail_demo_1"
    assert set(body) >= {"token", "request_id"}


def test_svc_login_wrong_secret_401_no_existence_leak(fresh):
    st, raw = _svc_login(fresh, client_secret="Wrong-Secret-2026")
    assert st == 401 and jbody(raw)["error"]["code"] == "E_AUTH"
    st2, _ = _svc_login(fresh, client_id="svc_unknown")
    assert st2 == 401
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 2
    assert all(d["tenant_id"] is None for d in denied)


def test_svc_chat_send_allowed_same_audit_chain(fresh):
    _, raw = _svc_login(fresh)
    token = jbody(raw)["token"]
    st, raw2 = post(fresh, "/api/chat", token=token,
                    body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    body = jbody(raw2)
    assert st == 200 and body["status"] == "resolved" and body["billable"] is True
    rows = [r for r in audit_rows() if r["request_id"] == body["request_id"]]
    # 与人类同链路（D9 接线后=同走执行器；契约 §6 例外一恰 4 行）
    assert [r["step"] for r in rows] == ["received", "judged", "refund", "metered"]


def test_svc_admin_users_forbidden(fresh):
    _, raw = _svc_login(fresh)
    token = jbody(raw)["token"]
    st, raw2 = get(fresh, "/api/tenant/users", token=token)
    body = jbody(raw2)
    assert st == 403
    assert body["error"]["code"] == "E_FORBIDDEN"
    assert set(body["error"]) == ENVELOPE_KEYS
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 1
    assert denied[0]["detail"]["error_code"] == "E_FORBIDDEN"


def test_svc_chat_validation_same_contract(fresh):
    # svc 主体与人类走同一包络：空 text 422 E_VALIDATION 且不写审计
    _, raw = _svc_login(fresh)
    token = jbody(raw)["token"]
    st, raw2 = post(fresh, "/api/chat", token=token, body={"session_id": None, "text": "  "})
    assert st == 422 and jbody(raw2)["error"]["code"] == "E_VALIDATION"
    assert audit_rows() == []


def test_svc_cross_tenant_session_404(fresh):
    # svc_after_sales_2 的 token 访问 tenant 1 真实会话 → 404 E_CROSS_TENANT + denied
    t1_token = login(fresh, "agent_1", "Agent-Demo-2026")
    st0, raw0 = post(fresh, "/api/chat", token=t1_token,
                     body={"session_id": None, "text": "我要退款"})
    t1_session = jbody(raw0)["session_id"]
    st, raw = _svc_login(fresh, client_id="svc_after_sales_2")
    svc2_token = jbody(raw)["token"]
    st, raw2 = post(fresh, "/api/chat", token=svc2_token,
                    body={"session_id": t1_session, "text": "我要退款"})
    assert st == 404 and jbody(raw2)["error"]["code"] == "E_CROSS_TENANT"
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == 1
    assert denied[0]["tenant_id"] == "retail_demo_2"  # svc 的租户已知则记
