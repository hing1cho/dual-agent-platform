"""REF1 T01/T02 labels 真值回流测试（TDD：先写先红；口径=specs/refactor1-batch specs.md S1）。

- labels 只增表（7 列）+ensure_labels_table 幂等；source 四枚举越界 ValueError；
- reopen 端点可选 body.reopen_reason → 回滚照旧（M3 语义零改动）+labels 自动写
  一行(source=reopen, label=reopen_reason, labeler=principal)；缺省=占位
  「（未提供原因）」——三类真值不允许蒸发；
- approve 争议处置带可选 resolution → labels(source=approve, label=resolution)；
- POST /api/labels 直录（RBAC labels:write=admin+agent；viewer/svc 403+denied
  审计；source 非法 422 不写审计；跨租户 request 404 存在性不泄漏+1 行 denied）；
- synthetic 口径（spec 显式推导，交审计定性）：人工触发/人工直录行=0（人工真值，
  D5「人工真值/标注角色」列语义），重放回写行=1（S1 第 4 条 J1 判据「重放行全部
  synthetic=1」）。
"""
import datetime
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.workflow.labels import (  # noqa: E402
    LABEL_SOURCES,
    REOPEN_PLACEHOLDER,
    ensure_labels_table,
    write_label,
)
from tests.helpers import (  # noqa: E402
    BASE,
    audit_rows,
    jbody,
    login,
    post,
    reset_state,
    start_server,
    stop_server,
)

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）
TENANT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "data", "tenants", "retail_demo_1.db")

EXPECTED_LABEL_COLUMNS = ["id", "request_id", "source", "label", "labeler",
                          "created_at", "synthetic"]


# ============ 模块级：表迁移 + 写入函数 ============

def test_labels_table_migration_idempotent(tmp_path):
    """只增表幂等：两次 ensure 行为零变化，列形状 7 列逐字。"""
    db = sqlite3.connect(str(tmp_path / "t.db"))
    ensure_labels_table(db)
    ensure_labels_table(db)  # 幂等
    cols = [r[1] for r in db.execute("PRAGMA table_info(labels)").fetchall()]
    assert cols == EXPECTED_LABEL_COLUMNS
    assert db.execute("SELECT COUNT(*) FROM labels").fetchone()[0] == 0
    db.close()


def test_write_label_row_shape(tmp_path):
    """写入行形状完整：id=LBL- 前缀、created_at=注入钟、synthetic 显式。"""
    db = sqlite3.connect(str(tmp_path / "t.db"))
    info = write_label(db, source="抽检", label="判定正确（人工抽检）",
                       labeler="U-admin-01", now=T0, request_id="req-x",
                       synthetic=0)
    assert info["id"].startswith("LBL-")
    row = db.execute("SELECT id, request_id, source, label, labeler, created_at,"
                     " synthetic FROM labels").fetchone()
    assert row[1] == "req-x" and row[2] == "抽检"
    assert row[3] == "判定正确（人工抽检）" and row[4] == "U-admin-01"
    assert row[5] == T0.isoformat(timespec="seconds") and row[6] == 0
    db.close()


def test_write_label_source_enum_guard(tmp_path):
    """source 越界 → ValueError 不落库（四枚举=reopen/approve/escalation_closed/抽检）。"""
    assert set(LABEL_SOURCES) == {"reopen", "approve", "escalation_closed", "抽检"}
    db = sqlite3.connect(str(tmp_path / "t.db"))
    with pytest.raises(ValueError):
        write_label(db, source="乱写", label="x", labeler="U-1", now=T0)
    with pytest.raises(ValueError):
        write_label(db, source="escalation", label="x", labeler="U-1", now=T0)
    assert db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='labels'"
                      ).fetchone()[0] == 0  # 越界路径零副作用（表都不建）
    db.close()


def test_write_label_reopen_placeholder_constant():
    """reopen 缺省原因占位常量=「（未提供原因）」（S1 逐字）。"""
    assert REOPEN_PLACEHOLDER == "（未提供原因）"


# ============ API 级：reopen/approve 自动回写 + 直录端点 ============

def _seed_closed_after_sales(closed_at: datetime.datetime) -> None:
    """向 retail_demo_1.db 插入 closed 工单（closed_at 注入=真实 now-1h，窗内）。"""
    from base.workflow.closure import apply_event, create_after_sales, ensure_schema
    db = sqlite3.connect(TENANT_DB)
    try:
        ensure_schema(db)
        create_after_sales(db, "AS-LBL-001", "sess-lbl-01", "SO-1-001",
                           opened_at=closed_at - datetime.timedelta(hours=2))
        apply_event(db, "AS-LBL-001", "accept", closed_at - datetime.timedelta(hours=2))
        apply_event(db, "AS-LBL-001", "verify", closed_at - datetime.timedelta(hours=1))
        apply_event(db, "AS-LBL-001", "process", closed_at - datetime.timedelta(minutes=30))
        apply_event(db, "AS-LBL-001", "close", closed_at)
    finally:
        db.close()


def _labels_rows():
    db = sqlite3.connect(TENANT_DB)
    try:
        ensure_labels_table(db)  # 幂等：零行路径（表未建）下查询合法
        return db.execute("SELECT id, request_id, source, label, labeler, created_at,"
                          " synthetic FROM labels ORDER BY id").fetchall()
    finally:
        db.close()


def _login_all():
    return {
        "admin": login(BASE, "admin_1", "Admin-Demo-2026"),
        "agent": login(BASE, "agent_1", "Agent-Demo-2026"),
        "viewer": login(BASE, "viewer_1", "Viewer-Demo-2026"),
    }


def test_reopen_endpoint_auto_label_with_reason():
    """reopen 带 reopen_reason：回滚照旧（响应键形状零改动）+labels 自动 1 行。"""
    reset_state()
    _seed_closed_after_sales(datetime.datetime.now() - datetime.timedelta(hours=1))
    main = start_server()
    try:
        tokens = _login_all()
        st, raw = post(BASE, "/api/after_sales/AS-LBL-001/reopen", token=tokens["admin"],
                       body={"reopen_reason": "客户称问题未解决"})
        body = jbody(raw)
        # 回滚照旧（M3 语义零改动：响应键/值形状不变）
        assert st == 200 and body["state"] == "reopened"
        assert body["after_sales_id"] == "AS-LBL-001"
        assert body["synthetic"] is True
        assert set(body) == {"after_sales_id", "state", "session_id", "rolled_back",
                             "synthetic", "request_id"}
        rows = _labels_rows()
        assert len(rows) == 1
        assert rows[0][2] == "reopen" and rows[0][3] == "客户称问题未解决"
        assert rows[0][4] != "" and rows[0][6] == 0  # 人工事件回写=人工真值
    finally:
        stop_server(main)


def test_reopen_endpoint_auto_label_without_reason_placeholder():
    """reopen 缺省 reason：labels 写占位「（未提供原因）」——真值不允许蒸发。"""
    reset_state()
    _seed_closed_after_sales(datetime.datetime.now() - datetime.timedelta(hours=1))
    main = start_server()
    try:
        tokens = _login_all()
        st, raw = post(BASE, "/api/after_sales/AS-LBL-001/reopen", token=tokens["admin"],
                       body={})
        assert st == 200 and jbody(raw)["state"] == "reopened"
        rows = _labels_rows()
        assert len(rows) == 1 and rows[0][2] == "reopen"
        assert rows[0][3] == REOPEN_PLACEHOLDER
    finally:
        stop_server(main)


def test_approve_endpoint_resolution_label():
    """approve 带 resolution：审批照旧 + labels(source=approve, label=resolution)。"""
    reset_state()
    db = sqlite3.connect(TENANT_DB)
    try:
        from base.workflow.closure import ensure_schema as closure_ensure
        closure_ensure(db)
        # SEC1 状态守卫=审批合法域争议态（disputed 可放行）
        db.execute("INSERT INTO refunds(request_id, after_sales_id, amount_cents,"
                   " status, initiator, created_at) VALUES('req-lbl-ap-01',"
                   " 'AS-LBL-002', 5000, 'disputed', 'U-agent-999',"
                   " '2026-11-18T10:00:00')")
        db.commit()
    finally:
        db.close()
    main = start_server()
    try:
        tokens = _login_all()
        st, raw = post(BASE, "/api/refunds/req-lbl-ap-01/approve", token=tokens["admin"],
                       body={"resolution": "已线下核实，同意退款"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "approved"
        rows = _labels_rows()
        assert len(rows) == 1
        assert rows[0][2] == "approve" and rows[0][3] == "已线下核实，同意退款"
        assert rows[0][6] == 0
    finally:
        stop_server(main)


def test_approve_without_resolution_writes_no_label():
    """approve 不带 resolution：labels 零行（S1 仅「带可选 resolution」时写）。"""
    reset_state()
    db = sqlite3.connect(TENANT_DB)
    try:
        from base.workflow.closure import ensure_schema as closure_ensure
        closure_ensure(db)
        # SEC1 状态守卫=审批合法域争议态（disputed 可放行）
        db.execute("INSERT INTO refunds(request_id, after_sales_id, amount_cents,"
                   " status, initiator, created_at) VALUES('req-lbl-ap-02',"
                   " 'AS-LBL-003', 5000, 'disputed', 'U-agent-999',"
                   " '2026-11-18T10:00:00')")
        db.commit()
    finally:
        db.close()
    main = start_server()
    try:
        tokens = _login_all()
        st, raw = post(BASE, "/api/refunds/req-lbl-ap-02/approve", token=tokens["admin"],
                       body={})
        assert st == 200 and jbody(raw)["status"] == "approved"
        assert _labels_rows() == []
    finally:
        stop_server(main)


def test_post_labels_rbac_full_matrix():
    """直录端点 RBAC 全组合：admin/agent 200；viewer/svc 403+denied 恰 1 行。"""
    reset_state()
    main = start_server()
    try:
        tokens = _login_all()
        st_svc, raw_svc = post(BASE, "/api/auth/login",
                               body={"type": "service", "client_id": "svc_after_sales_1",
                                     "client_secret": "Svc-Demo-2026"})
        svc = jbody(raw_svc)["token"]
        body = {"source": "抽检", "label": "判定正确（人工抽检）"}
        d0 = len([r for r in audit_rows() if r["step"] == "denied"])
        st_a, raw_a = post(BASE, "/api/labels", token=tokens["admin"], body=body)
        assert st_a == 200 and jbody(raw_a)["ok"] is True
        st_g, raw_g = post(BASE, "/api/labels", token=tokens["agent"], body=body)
        assert st_g == 200 and jbody(raw_g)["ok"] is True
        st_v, raw_v = post(BASE, "/api/labels", token=tokens["viewer"], body=body)
        assert st_v == 403 and jbody(raw_v)["error"]["code"] == "E_FORBIDDEN"
        st_s, raw_s = post(BASE, "/api/labels", token=svc, body=body)
        assert st_s == 403 and jbody(raw_s)["error"]["code"] == "E_FORBIDDEN"
        d1 = len([r for r in audit_rows() if r["step"] == "denied"])
        assert d1 == d0 + 2  # viewer/svc 各 1 行 denied（require_auth 机制）
        assert _labels_rows() != []  # 2 行直录成功
    finally:
        stop_server(main)


def test_post_labels_source_invalid_422_no_audit():
    """source 非法 → 422（不写审计，C02 口径：422 非安全事件）。"""
    reset_state()
    main = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        d0 = len(audit_rows())
        st, raw = post(BASE, "/api/labels", token=token,
                       body={"source": "乱写", "label": "x"})
        assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
        st2, raw2 = post(BASE, "/api/labels", token=token,
                         body={"source": "抽检", "label": ""})
        assert st2 == 422  # label 空亦 422
        assert len(audit_rows()) == d0  # 422 不写审计
        assert _labels_rows() == []
    finally:
        stop_server(main)


def test_post_labels_cross_tenant_request_404_existence_not_leaked():
    """跨租户 request 404 存在性不泄漏：他租户真实 rid 与不存在 rid 逐字节一致
    （归一 request_id 后）+各 1 行 denied。"""
    reset_state()
    main = start_server()
    try:
        t2 = login(BASE, "admin_2", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=t2,
                       body={"session_id": None, "text": "我要退款"})
        t2_rid = jbody(raw)["request_id"]
        t1 = login(BASE, "admin_1", "Admin-Demo-2026")
        body = {"source": "抽检", "label": "x", "request_id": t2_rid}
        st_x, raw_x = post(BASE, "/api/labels", token=t1, body=body)
        st_n, raw_n = post(BASE, "/api/labels", token=t1,
                           body={"source": "抽检", "label": "x",
                                 "request_id": "req-000000000000"})
        assert st_x == 404 and st_n == 404
        bx, bn = jbody(raw_x), jbody(raw_n)
        assert bx["error"]["code"] == "E_CROSS_TENANT"
        # 存在性不泄漏：除 request_id 外逐字段一致
        bx["error"].pop("request_id"), bn["error"].pop("request_id")
        assert bx == bn
        denied = [r for r in audit_rows() if r["step"] == "denied"
                  and r.get("detail", {}).get("error_code") == "E_CROSS_TENANT"]
        assert len(denied) == 2  # 两请求各 1 行 denied
        assert _labels_rows() == []
    finally:
        stop_server(main)


def test_post_labels_request_id_optional_row_linked():
    """request_id 可空（case-only 抽检先例 c-blk-005）；非空且属本租户→行关联。"""
    reset_state()
    main = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款"})
        rid = jbody(raw)["request_id"]
        st1, raw1 = post(BASE, "/api/labels", token=token,
                         body={"source": "抽检", "label": "无关联抽检"})
        assert st1 == 200
        st2, raw2 = post(BASE, "/api/labels", token=token,
                         body={"source": "escalation_closed", "label": "升级关闭",
                               "request_id": rid})
        assert st2 == 200
        rows = _labels_rows()
        assert len(rows) == 2
        by_source = {r[2]: r for r in rows}
        assert by_source["抽检"][1] is None
        assert by_source["escalation_closed"][1] == rid
    finally:
        stop_server(main)
