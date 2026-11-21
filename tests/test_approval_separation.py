"""B-S8 T04 审批分离测试（F-07，specs.md S4 / design §3）。

铁律 7：发起与审批角色分离，自批自签在权限层禁止（E7）。
- approve_refund：权限校验（authorize admin:approve，仅 admin 用户）+ 绑定校验
  （发起主体≠审批主体；initiator 缺失 fail closed）双重防线，全组合拦截；
- RBAC 加行：admin:approve 仅 admin（授权=specs/m3-batch-bs8s9 design §6）；
- 端点 POST /api/refunds/{request_id}/approve：admin:approve 鉴权 + 403 denied
  审计 + 自批自签 403。
"""
import datetime
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.tenants.rbac import authorize  # noqa: E402
from base.workflow.approval import ApprovalError, approve_refund  # noqa: E402

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）


def _user(pid, role="admin"):
    return {"principal_type": "user", "principal_id": pid, "role": role,
            "actions": None}


def _svc(pid="SA-X", actions=("chat:send",)):
    return {"principal_type": "service", "principal_id": pid, "role": None,
            "actions": list(actions)}


def _db(initiator):
    """内存库：一张已执行退款行（initiator=发起主体）。"""
    db = sqlite3.connect(":memory:")
    from base.workflow.closure import ensure_schema
    ensure_schema(db)
    # SEC1 T09 状态守卫：审批合法域=争议态——夹具对齐（绑定/权限断言不变）
    db.execute("INSERT INTO refunds(request_id, after_sales_id, amount_cents,"
               " status, initiator, created_at)"
               " VALUES('req-ap-0001', 'AS-AP-001', 5000, 'disputed', ?,"
               " '2026-11-14T12:00:00')", (initiator,))
    db.commit()
    return db


# ---------- RBAC 矩阵：admin:approve 仅 admin 用户；service 白名单不含 ----------

def test_admin_approve_admin_only():
    assert authorize(_user("U-admin", "admin"), "admin:approve") is True
    assert authorize(_user("U-agent", "agent"), "admin:approve") is False
    assert authorize(_user("U-viewer", "viewer"), "admin:approve") is False
    # 机制级硬拒：service 白名单即使误配 admin:approve 也拒绝（铁律 7 零例外）
    assert authorize(_svc(actions=["admin:approve"]), "admin:approve") is False
    # SEC1 T03（S4）：quote:approve 同款机制级硬拒——service 白名单误配也拒绝
    #（审计 Must 8：svc 持 quote:approve 可签发报价=铁律 7 缺口修复）
    assert authorize(_svc(actions=["quote:approve"]), "quote:approve") is False
    assert authorize(_svc(actions=["chat:send", "quote:approve"]),
                     "quote:approve") is False


# ---------- 模块级：自批自签全组合拦截 ----------

def test_self_approval_denied(tmp_path):
    """同一主体发起并审批 → ApprovalError，状态不被修改。"""
    db = _db("U-admin-1")
    try:
        with pytest.raises(ApprovalError):
            approve_refund(db, "req-ap-0001", _user("U-admin-1"), T0)
        assert db.execute("SELECT status FROM refunds").fetchone()[0] == "disputed"  # SEC1 状态守卫
    finally:
        db.close()


def test_cross_principal_approval_allowed(tmp_path):
    """发起=admin_1、审批=admin_2 → 放行，状态置 approved。"""
    db = _db("U-admin-1")
    try:
        result = approve_refund(db, "req-ap-0001", _user("U-admin-2"), T0)
        assert result["status"] == "approved"
        assert db.execute("SELECT status FROM refunds WHERE request_id="
                          "'req-ap-0001'").fetchone()[0] == "approved"
    finally:
        db.close()


def test_non_admin_approver_denied(tmp_path):
    """agent/viewer 审批 → 无 admin:approve，拒绝（权限层，先于绑定校验）。"""
    db = _db("U-admin-1")
    try:
        with pytest.raises(ApprovalError):
            approve_refund(db, "req-ap-0001", _user("U-agent-1", "agent"), T0)
        with pytest.raises(ApprovalError):
            approve_refund(db, "req-ap-0001", _user("U-viewer-1", "viewer"), T0)
        assert db.execute("SELECT status FROM refunds").fetchone()[0] == "disputed"  # SEC1 状态守卫
    finally:
        db.close()


def test_service_principal_approval_denied(tmp_path):
    """svc 审批 → service 白名单不含 admin:approve，一律拒绝（svc 发起同理）。"""
    db = _db("SA-X")
    try:
        with pytest.raises(ApprovalError):  # svc 发起 + svc 审批
            approve_refund(db, "req-ap-0001", _svc("SA-X"), T0)
        db.execute("UPDATE refunds SET initiator='U-admin-1' WHERE request_id="
                   "'req-ap-0001'")
        db.commit()
        with pytest.raises(ApprovalError):  # 用户发起 + svc 审批（白名单误配也拒）
            approve_refund(db, "req-ap-0001", _svc("SA-X", actions=["admin:approve"]),
                           T0)
        assert db.execute("SELECT status FROM refunds").fetchone()[0] == "disputed"  # SEC1 状态守卫
    finally:
        db.close()


def test_missing_initiator_fail_closed(tmp_path):
    """发起主体不可证（initiator 缺失）→ fail closed 拒绝。"""
    db = _db(None)
    try:
        with pytest.raises(ApprovalError):
            approve_refund(db, "req-ap-0001", _user("U-admin-2"), T0)
    finally:
        db.close()


def test_unknown_refund_rejected(tmp_path):
    """不存在退款请求 → KeyError（存在性由调用方映射 404）。"""
    db = sqlite3.connect(":memory:")
    from base.workflow.closure import ensure_schema
    ensure_schema(db)
    with pytest.raises(KeyError):
        approve_refund(db, "req-none", _user("U-admin-2"), T0)
    db.close()


# ---------- 端点级：admin:approve 鉴权 + 自批自签 403 + 200 ----------

def test_approve_endpoint_authz_and_self_approval_403():
    """admin_1 自批 403+denied 审计；agent 403（鉴权层）；他租户 admin 404
    （种子=每租户仅 1 admin，正向审批放行路径在模块级 test_cross_principal_
    approval_allowed 全组合验证）。"""
    from tests.helpers import (BASE, audit_rows, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    now = datetime.datetime.now()
    from base.workflow.closure import apply_event, create_after_sales
    db = sqlite3.connect(os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data", "tenants", "retail_demo_1.db"))
    try:
        from base.workflow.closure import ensure_schema
        ensure_schema(db)
        create_after_sales(db, "AS-AP-E2E-001", "sess-ap-e2e", "SO-1-001",
                           opened_at=(now - datetime.timedelta(hours=2))
                           .isoformat(timespec="seconds"))
        apply_event(db, "AS-AP-E2E-001", "accept", now - datetime.timedelta(hours=2))
        db.execute("INSERT INTO refunds(request_id, after_sales_id, amount_cents,"
                   " status, initiator, created_at)"
                   " VALUES('req-ap-e2e-0001', 'AS-AP-E2E-001', 15000,"
                   " 'executed', 'U-1-001', ?)", (now.isoformat(timespec="seconds"),))
        db.commit()
    finally:
        db.close()
    proc = start_server()
    try:
        t_admin1 = login(BASE, "admin_1", "Admin-Demo-2026")
        st1, raw1 = post(BASE, "/api/refunds/req-ap-e2e-0001/approve", token=t_admin1)
        assert st1 == 403 and jbody(raw1)["error"]["code"] == "E_FORBIDDEN"
        denied = [r for r in audit_rows() if r["step"] == "denied"]
        assert any("self_approval" in r["detail"]["reason"] for r in denied)
        st3, _ = post(BASE, "/api/refunds/req-ap-e2e-0001/approve",
                      token=login(BASE, "agent_1", "Agent-Demo-2026"))
        assert st3 == 403
        # 他租户 admin（admin_2=retail_demo_2）：退款行不在其租户库 → 404 存在性不泄漏
        st4, raw4 = post(BASE, "/api/refunds/req-ap-e2e-0001/approve",
                         token=login(BASE, "admin_2", "Admin-Demo-2026"))
        assert st4 == 404 and jbody(raw4)["error"]["code"] == "E_CROSS_TENANT"
    finally:
        stop_server(proc)
