"""T05 渗透反题+行业权限矩阵穷举（specs/a-m1-skeleton specs.md S3/S2 出口判据，TDD）。

S3 跨租户 0 泄漏（出口判据）——A↔B 互访全组合：
- A 凭据（knowledge_engineer/approver/admin_f1）×B 资源（session/trace/labels）：
  404 E_CROSS_TENANT 归一逐字节一致（存在性不泄漏）+denied 恰 1 行/次；labels 对
  无 labels:write 角色=403（RBAC 拦截先于资源解析，404 语义不适用）；
- B 凭据（agent/admin/viewer/svc）×A 资源（session/trace）：404 逐字节一致+denied；
  viewer×chat=403（chat:send ✗ 矩阵）、svc×trace=403（白名单机制不变）；
- 域误用反题（D-A1 E6 拒载）：A 凭据×B chat 新会话→B 侧既有映射 E_INTERNAL（B 零
  改动，无 B 形执行痕迹）；B 凭据×factory chat 新会话→404 E_CROSS_TENANT（工厂侧
  包前置守卫=零写入）。
S2 行业权限矩阵穷举（FR-A01 端点级）：A 三角色×chat/dashboard 放行 200、labels
403/404 分型；**knowledge:manage/search 端点级排除**（factory_demo.db 无知识表，
A M2 知识管道接入时补端点级用例；矩阵级穷举=tests/factory/test_factory_rbac.py）。
labels 无 A 侧端点（A M1 无 labels 域）→反向组合 N/A（如实登记）。
"""
import os
import re
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state, start_server,
    stop_server,
)

FACTORY_CREDENTIALS = [("knowledge_engineer_1", "KE-Demo-2026"),
                       ("approver_1", "AP-Demo-2026"),
                       ("admin_f1", "Admin-Demo-2026")]


def _norm(raw: bytes) -> bytes:
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def _clear_logs():
    """同 test_factory_observability：集合/计数断言需审计+trace 同一清场视野。"""
    for name in ("audit.jsonl", "trace.jsonl"):
        p = os.path.join(REPO_ROOT, "logs", name)
        if os.path.exists(p):
            os.remove(p)


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _factory_db():
    return sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db"))


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    _clear_logs()
    return base


def _b_session(fresh):
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "我要退款"})
    return jbody(raw0)["session_id"]


def _a_session(fresh):
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw0 = post(fresh, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "图纸查询"})
    return jbody(raw0)["session_id"]


# ---------- 1. A 凭据 × B 资源（session/trace/labels） ----------


def test_a_creds_b_session_404_byte_identical(fresh):
    b_session = _b_session(fresh)
    for username, password in FACTORY_CREDENTIALS:
        token = login(fresh, username, password)
        st1, raw1 = post(fresh, "/api/chat", token=token,
                         body={"session_id": b_session, "text": "帮我查"})
        st2, raw2 = post(fresh, "/api/chat", token=token,
                         body={"session_id": "sess-000000000000", "text": "帮我查"})
        assert st1 == st2 == 404, username
        assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
        assert _norm(raw1) == _norm(raw2), username  # 存在性不泄漏逐字节
    assert _denied_count() == 6  # 3 角色 × (存在+不存在) 各 1 行


def test_a_creds_b_trace_404_byte_identical(fresh):
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "我要退款"})
    b_rid = jbody(raw0)["request_id"]
    for username, password in FACTORY_CREDENTIALS:
        token = login(fresh, username, password)
        st1, raw1 = get(fresh, f"/api/trace/{b_rid}", token=token)
        st2, raw2 = get(fresh, "/api/trace/sess-000000000000", token=token)
        assert st1 == st2 == 404, username
        assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
        assert _norm(raw1) == _norm(raw2), username
    assert _denied_count() == 6


def test_a_creds_b_labels_matrix(fresh):
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "我要退款"})
    b_rid = jbody(raw0)["request_id"]
    # labels:write ✗（knowledge_engineer/approver）→403 RBAC 拦截（先于资源解析）
    for username, password in FACTORY_CREDENTIALS[:2]:
        token = login(fresh, username, password)
        st, raw = post(fresh, "/api/labels", token=token,
                       body={"source": "抽检", "label": "x"})
        assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN", username
    assert _denied_count() == 2
    # admin_f1（labels:write ✓）×B request_id →404 跨租户（存在性不泄漏）
    admin = login(fresh, "admin_f1", "Admin-Demo-2026")
    st1, raw1 = post(fresh, "/api/labels", token=admin,
                     body={"source": "抽检", "label": "x", "request_id": b_rid})
    st2, raw2 = post(fresh, "/api/labels", token=admin,
                     body={"source": "抽检", "label": "x", "request_id": "req-000000000000"})
    assert st1 == st2 == 404 and jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw1) == _norm(raw2)
    assert _denied_count() == 4
    # admin_f1 无 rid →本租户直录 200（RBAC 精确放行对照：不是全拒，矩阵精确；
    # labels 直录=控制面机制自租户作用域，行业无关 F-13）
    st3, raw3 = post(fresh, "/api/labels", token=admin,
                     body={"source": "抽检", "label": "机加工抽检（合成演示数据）"})
    assert st3 == 200 and jbody(raw3)["ok"] is True
    assert _denied_count() == 4  # 直录成功零 denied


# ---------- 2. B 凭据 × A 资源（session/trace） ----------


def test_b_creds_a_session_404_byte_identical(fresh):
    a_session = _a_session(fresh)
    for username, password in [("agent_1", "Agent-Demo-2026"),
                               ("admin_1", "Admin-Demo-2026")]:
        token = login(fresh, username, password)
        st1, raw1 = post(fresh, "/factory/api/chat", token=token,
                         body={"session_id": a_session, "text": "帮我查"})
        st2, raw2 = post(fresh, "/factory/api/chat", token=token,
                         body={"session_id": "sess-000000000000", "text": "帮我查"})
        assert st1 == st2 == 404, username
        assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
        assert _norm(raw1) == _norm(raw2), username
    # viewer_1（chat:send ✗）→403 矩阵拦截（先于资源解析）
    viewer = login(fresh, "viewer_1", "Viewer-Demo-2026")
    st3, raw3 = post(fresh, "/factory/api/chat", token=viewer,
                     body={"session_id": a_session, "text": "帮我查"})
    assert st3 == 403 and jbody(raw3)["error"]["code"] == "E_FORBIDDEN"
    # svc（白名单含 chat:send）→域守卫 404（RBAC 放行但包平台不符）
    _, svgraw = post(fresh, "/api/auth/login",
                     body={"type": "service", "client_id": "svc_after_sales_1",
                           "client_secret": "Svc-Demo-2026"})
    svc = jbody(svgraw)["token"]
    st4, raw4 = post(fresh, "/factory/api/chat", token=svc,
                     body={"session_id": a_session, "text": "帮我查"})
    assert st4 == 404 and jbody(raw4)["error"]["code"] == "E_CROSS_TENANT"
    assert _denied_count() == 6  # agent/admin 各 2 + viewer 1 + svc 1（404 亦计 denied）


def test_b_creds_a_trace_404_byte_identical(fresh):
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw0 = post(fresh, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "图纸查询"})
    a_rid = jbody(raw0)["request_id"]
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    st1, raw1 = get(fresh, f"/factory/api/trace/{a_rid}", token=agent1)
    st2, raw2 = get(fresh, "/factory/api/trace/sess-000000000000", token=agent1)
    assert st1 == st2 == 404 and _norm(raw1) == _norm(raw2)
    assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    viewer = login(fresh, "viewer_1", "Viewer-Demo-2026")
    st3, raw3 = get(fresh, f"/factory/api/trace/{a_rid}", token=viewer)
    assert st3 == 404 and jbody(raw3)["error"]["code"] == "E_CROSS_TENANT"  # dashboard:view ✓ 租户不符
    _, svgraw = post(fresh, "/api/auth/login",
                     body={"type": "service", "client_id": "svc_after_sales_1",
                           "client_secret": "Svc-Demo-2026"})
    svc = jbody(svgraw)["token"]
    st4, raw4 = get(fresh, f"/factory/api/trace/{a_rid}", token=svc)
    assert st4 == 403 and jbody(raw4)["error"]["code"] == "E_FORBIDDEN"  # svc 白名单不含 dashboard:view
    assert _denied_count() == 4  # agent 2 + viewer 1 + svc 1


# ---------- 3. 域误用反题（D-A1：E6 错装拒载两向） ----------


def test_a_creds_b_chat_new_session_e6_rejects(fresh):
    """A 凭据×B chat 新会话：B 侧既有映射 E_INTERNAL（B 零改动，E6 错装拒载——
    machining_query 不在 B 注册表）；无 B 形执行痕迹（零审计行/零消息/零计量）。"""
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=ke,
                   body={"session_id": None, "text": "帮我查图纸"})
    assert st == 500 and jbody(raw)["error"]["code"] == "E_INTERNAL"
    rid = jbody(raw)["error"]["request_id"]
    assert [r for r in audit_rows() if r["request_id"] == rid] == []  # 零 B 形审计（received 前拒载）
    db = _factory_db()
    try:
        assert db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
    finally:
        db.close()
    assert _denied_count() == 0  # 500 非安全事件（契约 §6）


def test_b_creds_a_chat_new_session_404_zero_write(fresh):
    """B 凭据×factory chat 新会话：工厂侧包前置守卫→404 E_CROSS_TENANT+denied 1 行；
    包加载先于会话写入=工厂库零写入（D-A1 设计）。"""
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=agent1,
                   body={"session_id": None, "text": "帮我查图纸"})
    assert st == 404 and jbody(raw)["error"]["code"] == "E_CROSS_TENANT"
    assert _denied_count() == 1
    db = _factory_db()
    try:
        assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    finally:
        db.close()


# ---------- 4. 行业权限矩阵穷举（S2/FR-A01 端点级） ----------


def test_matrix_endpoint_exhaustive_chat_and_dashboard(fresh):
    """A 三角色×{factory chat=chat:send, /dashboard=dashboard:view} 全放行 200；
    knowledge:manage/search 端点级排除登记见文件头（A M2 补）。"""
    for username, password in FACTORY_CREDENTIALS:
        token = login(fresh, username, password)
        st1, raw1 = post(fresh, "/factory/api/chat", token=token,
                         body={"session_id": None, "text": "图纸查询"})
        assert st1 == 200 and jbody(raw1)["status"] == "resolved", username
        import re as _re
        st2, raw2 = get(fresh, "/dashboard", token=token)
        assert st2 == 200, username
        html = raw2.decode()
        assert "factory_demo" in html and "retail_demo" not in html  # 本租户渲染零他租户
    assert _denied_count() == 0


def test_b_dashboard_zero_regression_no_factory_leak(fresh):
    """对照：B admin 看板零回归——factory 流量不入 B 看板（隔离双向证明）。"""
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    post(fresh, "/factory/api/chat", token=ke,
         body={"session_id": None, "text": "图纸查询"})
    admin1 = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = get(fresh, "/dashboard", token=admin1)
    html = raw.decode()
    assert st == 200
    assert "retail_demo_1" in html and "factory_demo" not in html
    assert "DWG-M01" not in html and "法兰盘" not in html  # A 域内容零泄漏


# ---------- 5. SEC1 T06 域守卫（S7）：同租户跨产品不可达（A knowledge/trace） ----------


def test_b_creds_a_knowledge_404_domain_guard(fresh):
    """B 凭据×A knowledge 端点=404 E_CROSS_TENANT（同租户跨产品不可达）：
    域守卫先于写路径——B admin（retail_demo_1）不能在 retail_demo_1.db 建
    process_card（审计 live 探针 2.3 反题转正测）。"""
    admin1 = login(fresh, "admin_1", "Admin-Demo-2026")  # B admin 持 knowledge:manage
    st1, raw1 = post(fresh, "/factory/api/knowledge/documents", token=admin1,
                     body={"title": "越权工艺卡", "content": "工序路线：下料",
                           "fields": {"工序路线": "下料"}})
    st2, raw2 = post(fresh, "/factory/api/knowledge/documents", token=admin1,
                     body={"title": "不存在租户", "content": "工序路线：下料",
                           "fields": {"工序路线": "下料"}})
    assert st1 == st2 == 404, (st1, st2)
    assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw1) == _norm(raw2)  # 存在性不泄漏
    st3, raw3 = get(fresh, "/factory/api/knowledge/search?q=TK", token=admin1)
    assert st3 == 404 and jbody(raw3)["error"]["code"] == "E_CROSS_TENANT"
    # 零写入断言=delta（种子知识文档在库）：越权 POST 前后两库计数不变
    fdb = _factory_db()
    rdb = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                       "retail_demo_1.db"))
    try:
        f_before = fdb.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        r_before = rdb.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
    finally:
        fdb.close()
        rdb.close()
    admin1b = login(fresh, "admin_1", "Admin-Demo-2026")
    post(fresh, "/factory/api/knowledge/documents", token=admin1b,
         body={"title": "越权工艺卡 2", "content": "工序路线：下料",
               "fields": {"工序路线": "下料"}})
    fdb = _factory_db()
    rdb = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                       "retail_demo_1.db"))
    try:
        assert fdb.execute("SELECT COUNT(*) FROM knowledge_docs"
                           ).fetchone()[0] == f_before  # A 库零新增
        assert rdb.execute("SELECT COUNT(*) FROM knowledge_docs"
                           ).fetchone()[0] == r_before  # B 库零写入
    finally:
        fdb.close()
        rdb.close()
    assert _denied_count() == 4  # 四次拒绝各 1 行（3 初始+1 delta 探针）


def test_a_creds_own_domain_knowledge_still_200(fresh):
    """域内对照：A 凭据×A knowledge 端点照常可用（守卫=精确拒绝非全拒）。"""
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(fresh, "/factory/api/knowledge/documents", token=ke,
                   body={"title": "域内工艺卡（合成演示数据）",
                         "content": "零件号：TK-SEC1-0001\n工序路线：下料",
                         "fields": {"零件号": "TK-SEC1-0001", "名称": "域内卡",
                                    "工序路线": "下料"}})
    assert st == 200 and jbody(raw)["status"] == "draft"
    st2, raw2 = get(fresh, "/factory/api/knowledge/search?q=TK-SEC1", token=ke)
    assert st2 == 200 and jbody(raw2)["results"] == []  # draft 零召回
    assert _denied_count() == 0


def test_b_creds_a_trace_404_domain_guard(fresh):
    """B 凭据×A trace 端点=404（同租户跨产品；审计 live 探针 2.5：B token 读
    /factory/api/trace/<B rid>=200 反题转正测）。svc 仍 403（RBAC 先于域守卫）。"""
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "物流到哪了"})
    b_rid = jbody(raw0)["request_id"]
    st1, raw1 = get(fresh, f"/factory/api/trace/{b_rid}", token=agent1)
    st2, raw2 = get(fresh, "/factory/api/trace/sess-000000000000", token=agent1)
    assert st1 == st2 == 404, (st1, st2)
    assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw1) == _norm(raw2)
    assert _denied_count() == 2