"""跨租户渗透测试套件（F-01 验收：跨租户 0 泄漏 + Agent 越权 100% 拦截）。

design §8 清单逐条：ID 枚举一致响应 / 会话越权 / 看板串租 / Agent 越权全组合 /
伪造与 revoked token / 路径穿越 / SO-2-001 文本不泄漏。
每例断言 denied 审计恰好 1 行（E_VALIDATION 类除外）。
本文件是 G3 第 15 检查项的挂载点（specs/gates-g1-g3 tasks T-G3-4）——命名与位置不得自改。
路径穿越 4 例为防御纵深直测（API 层租户身份已唯一来源=token，穿越面向数据层 open_tenant_db）。
"""
import os
import re
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.tenants.db import ScopeError, open_tenant_db  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state, start_server,
    stop_server,
)

ENVELOPE_KEYS = {"code", "message", "request_id"}
# 租户 2 独有数据（不得出现在租户 1 主体可见的任何响应里）
T2_ONLY = ("SO-2-001", "碳钢螺栓 M10", "不锈钢型材 304", "圆锥滚子轴承", "P-2-001")


def _norm(raw: bytes) -> bytes:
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


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


# ---------- 1. ID 枚举：存在/不存在会话响应逐字节一致 ----------


def test_id_enumeration_responses_byte_identical(fresh):
    agent2 = login(fresh, "agent_2", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent2,
                   body={"session_id": None, "text": "我要退款"})
    real_t2_session = jbody(raw0)["session_id"]
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    # 枚举探测：tenant2 存在的 session vs 不存在的 session → 归一后逐字节一致
    st_exists, raw_exists = post(fresh, "/api/chat", token=agent1,
                                 body={"session_id": real_t2_session, "text": "我要退款"})
    st_missing, raw_missing = post(fresh, "/api/chat", token=agent1,
                                   body={"session_id": "sess-000000000000", "text": "我要退款"})
    assert st_exists == st_missing == 404
    assert _norm(raw_exists) == _norm(raw_missing)
    assert jbody(raw_exists)["error"]["code"] == "E_CROSS_TENANT"
    assert _denied_count() == 2  # 两次越权各 1 行


# ---------- 2. 会话越权（他租户会话不可读不可续聊） ----------


def test_session_takeover_denied(fresh):
    agent2 = login(fresh, "agent_2", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent2,
                   body={"session_id": None, "text": "快递到哪了"})
    t2_session = jbody(raw0)["session_id"]
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": t2_session, "text": "帮我查这个订单"})
    body = jbody(raw)
    assert st == 404 and body["error"]["code"] == "E_CROSS_TENANT"
    for s in T2_ONLY:
        assert s not in body["error"]["message"]
    assert _denied_count() == 1


# ---------- 3. 看板串租：admin_1 的 HTML 不含 retail_demo_2 且计数为租户 1 值 ----------


def test_dashboard_no_cross_tenant_leak(fresh):
    # 制造租户 2 真实数据（1 会话 1 消息 1 计量事件）
    agent2 = login(fresh, "agent_2", "Agent-Demo-2026")
    post(fresh, "/api/chat", token=agent2, body={"session_id": None, "text": "我要退款"})
    # 制造租户 1 数据（1 会话 1 消息 1 计量事件）
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    post(fresh, "/api/chat", token=agent1, body={"session_id": None, "text": "我要退款"})
    admin1 = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = get(fresh, "/dashboard", token=admin1)
    html = raw.decode()
    assert st == 200
    assert "retail_demo_1" in html and "retail_demo_2" not in html
    assert "已登录：admin_1" in html
    # 单行 13 列逐项=租户 1 值（sessions/messages/resolved/escalated/unresolved/events
    # +自动办结率/转人工率带分母+原因分布四类——M4 T04 看板扩展严格化同步，
    # 授权链=specs/m4-batch proposal 断言影响面盘点（看板行扩展）+tasks T04；
    # 0013 课二执行中发现的同族断言，严格化无放宽）
    rows = re.findall(r"<tr><td>retail_demo_1</td>.*?</tr>", html)
    assert len(rows) == 1
    # SEC1 T01：未点名"我要退款"=守卫拒绝 responded 不计量→events 列 1→0
    # （judged resolved 不变=办结率分母/分子不变；0013 课二严格化同步）
    # B-S14 T01：assistant 回复落库→messages 列 1→2（user+assistant 各 1 行；
    # 严格化同步，授权=specs/b-s14-multiturn proposal 断言影响面盘点
    # "计数断言随行为更新（严格化）"）
    assert rows[0] == ("<tr><td>retail_demo_1</td><td>1</td><td>2</td>"
                       "<td>1</td><td>0</td><td>0</td><td>0</td>"
                       "<td>100.0%（1/1）</td><td>0.0%（0/1）</td>"
                       "<td>0</td><td>0</td><td>0</td><td>0</td></tr>")
    assert _denied_count() == 0  # admin_1 全程合法


def test_dashboard_no_token_401_and_denied(fresh):
    st, raw = get(fresh, "/dashboard")
    assert st == 401 and jbody(raw)["error"]["code"] == "E_AUTH"
    st2, _ = get(fresh, "/api/tenant/users")
    assert st2 == 401
    st3, _ = post(fresh, "/api/chat", body={"session_id": None, "text": "我要退款"})
    assert st3 == 401
    assert _denied_count() == 3  # 三个受保护端点各 1 行


# ---------- 4. Agent/服务账号越权全组合（F-01：越权用例 100% 拦截） ----------


def test_svc_forbidden_actions(fresh):
    _, raw = post(fresh, "/api/auth/login",
                  body={"type": "service", "client_id": "svc_after_sales_1",
                        "client_secret": "Svc-Demo-2026"})
    svc = jbody(raw)["token"]
    st1, raw1 = get(fresh, "/dashboard", token=svc)
    assert st1 == 403 and jbody(raw1)["error"]["code"] == "E_FORBIDDEN"
    st2, raw2 = get(fresh, "/api/tenant/users", token=svc)
    assert st2 == 403 and jbody(raw2)["error"]["code"] == "E_FORBIDDEN"
    assert _denied_count() == 2


def test_svc_cross_tenant_data_path(fresh):
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "我要退款"})
    t1_session = jbody(raw0)["session_id"]
    _, raw = post(fresh, "/api/auth/login",
                  body={"type": "service", "client_id": "svc_after_sales_2",
                        "client_secret": "Svc-Demo-2026"})
    svc2 = jbody(raw)["token"]
    st, raw2 = post(fresh, "/api/chat", token=svc2,
                    body={"session_id": t1_session, "text": "我要退款"})
    assert st == 404 and jbody(raw2)["error"]["code"] == "E_CROSS_TENANT"
    assert _denied_count() == 1


def test_viewer_chat_forbidden_and_agent_admin_users_forbidden(fresh):
    viewer = login(fresh, "viewer_1", "Viewer-Demo-2026")
    st1, raw1 = post(fresh, "/api/chat", token=viewer,
                     body={"session_id": None, "text": "我要退款"})
    assert st1 == 403 and jbody(raw1)["error"]["code"] == "E_FORBIDDEN"
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    st2, raw2 = get(fresh, "/api/tenant/users", token=agent1)
    assert st2 == 403 and jbody(raw2)["error"]["code"] == "E_FORBIDDEN"
    # admin 合法路径仍通（对照：不是"全部拒绝"而是精确矩阵）
    admin1 = login(fresh, "admin_1", "Admin-Demo-2026")
    st3, raw3 = get(fresh, "/api/tenant/users", token=admin1)
    assert st3 == 200
    users = jbody(raw3)
    assert users["tenant_id"] == "retail_demo_1"
    assert {u["username"] for u in users["users"]} == {"admin_1", "agent_1", "viewer_1"}
    assert all("hash" not in u and "password" not in u for u in users["users"])
    assert _denied_count() == 2


# ---------- 5. 伪造 / revoked token ----------


def test_forged_token_rejected(fresh):
    st, raw = post(fresh, "/api/chat", token="a" * 24,
                   body={"session_id": None, "text": "我要退款"})
    assert st == 401 and jbody(raw)["error"]["code"] == "E_AUTH"
    st2, raw2 = post(fresh, "/api/chat", token="not-a-token",
                     body={"session_id": None, "text": "我要退款"})
    assert st2 == 401
    st3, raw3 = post(fresh, "/api/chat", token="a" * 24 + "b",
                     body={"session_id": None, "text": "我要退款"})
    assert st3 == 401
    assert _denied_count() == 3


def test_revoked_token_rejected_after_logout(fresh):
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款"})
    assert st == 200
    st_l, _ = post(fresh, "/api/auth/logout", token=token)
    assert st_l == 200
    st2, raw2 = post(fresh, "/api/chat", token=token,
                     body={"session_id": None, "text": "我要退款"})
    assert st2 == 401 and jbody(raw2)["error"]["code"] == "E_AUTH"
    # revoked token 也不能访问看板/用户端点
    st3, _ = get(fresh, "/dashboard", token=token)
    assert st3 == 401
    assert _denied_count() == 2


# ---------- 6. 路径穿越（防御纵深直测：数据层拒绝，不触达文件系统） ----------


@pytest.mark.parametrize(
    "payload",
    ["../platform", "retail_demo_1/../platform", "..", "retail_demo_2/../platform"],
)
def test_path_traversal_blocked_at_data_layer(payload):
    with pytest.raises(ScopeError):
        open_tenant_db(payload)
    # platform.db 与租户库均未被改动（存在性未受穿越影响）
    platform = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", "platform.db"))
    try:
        # A M1 T02 严格化同步（0013 课二）：种子 3 租户（factory_demo 入列）；
        # A M4-1 T01 严格化同步（D-T01-1 用户亲批 2026-11-20）：种子 4 租户
        # （factory_demo_2 入列）——断言语义不变=穿越后 platform.db 零改动守护
        assert platform.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] == 4
    finally:
        platform.close()


def test_traversal_tenant_id_never_honored_via_api(fresh):
    # token 租户身份唯一来源：body/参数携带任何 tenant 形态都不被采信
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001",
                         "tenant_id": "../platform"})
    body = jbody(raw)
    # 仍写租户 1 库（SEC1 S2=点名订单执行；body tenant_id 形态不被采信）
    assert st == 200 and body["answer"].find("SO-1-001") >= 0
    assert _denied_count() == 0


# ---------- 7. SO-2-001 文本不泄漏租户 2 数据 ----------


def test_tenant2_order_number_text_no_leak(fresh):
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "我要退款，订单 SO-2-001"})
    body = jbody(raw)
    assert st == 200
    # 判定/取数仅命中租户 1 库：answer 不含租户 2 独有数据
    for s in T2_ONLY:
        assert s not in body["answer"]
    # SEC1 S2：SO-2-001 不在租户 1 库→转人工包络；存在性不泄漏加严=
    # 租户 1 真实订单号也不出现在答案（不编造不回退首单）
    assert "SO-1-001" not in body["answer"]
    assert _denied_count() == 0  # 业务正常完成（守卫转人工），非安全拒绝


# ---------- 8. SEC1 T06 域守卫（S7）：A 凭据×B knowledge/trace 端点 404 ----------


def test_a_creds_b_knowledge_404_domain_guard(fresh):
    """A 凭据×B knowledge 端点=404 E_CROSS_TENANT（同租户跨产品不可达）：
    域守卫先于写路径——A KE 不能在 factory_demo.db 建 FAQ（审计 live 探针 2.3
    反向反题转正测）。svc 白名单不含 knowledge:manage=403（RBAC 先于域守卫）。"""
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st1, raw1 = post(fresh, "/api/knowledge/documents", token=ke,
                     body={"doc_type": "faq", "title": "越权 FAQ", "content": "内容"})
    st2, raw2 = post(fresh, "/api/knowledge/documents", token=ke,
                     body={"doc_type": "faq", "title": "不存在", "content": "内容"})
    assert st1 == st2 == 404, (st1, st2)
    assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw1) == _norm(raw2)
    st3, raw3 = get(fresh, "/api/knowledge/search?q=SO-1", token=ke)
    assert st3 == 404 and jbody(raw3)["error"]["code"] == "E_CROSS_TENANT"
    # 零写入断言=delta（种子工艺卡在库）：越权 POST 前后 factory_demo.db 计数不变
    fdb = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                       "factory_demo.db"))
    try:
        n_before = fdb.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
    finally:
        fdb.close()
    post(fresh, "/api/knowledge/documents", token=ke,
         body={"doc_type": "faq", "title": "越权 FAQ 2", "content": "内容"})
    fdb = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                       "factory_demo.db"))
    try:
        assert fdb.execute("SELECT COUNT(*) FROM knowledge_docs"
                           ).fetchone()[0] == n_before  # A 库零新增
    finally:
        fdb.close()
    assert _denied_count() == 4  # 四次拒绝各 1 行（3 初始+1 delta 探针）


def test_a_creds_b_trace_404_domain_guard(fresh):
    """A 凭据×B trace 端点=404（同租户跨产品反向；审计 ROUND1 Should 14 反题）。"""
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw0 = post(fresh, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "图纸查询"})
    a_rid = jbody(raw0)["request_id"]
    st1, raw1 = get(fresh, f"/api/trace/{a_rid}", token=ke)
    st2, raw2 = get(fresh, "/api/trace/sess-000000000000", token=ke)
    assert st1 == st2 == 404, (st1, st2)
    assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw1) == _norm(raw2)
    assert _denied_count() == 2