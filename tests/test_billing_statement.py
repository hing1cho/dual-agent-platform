"""T03 月度对账单测试（TDD：先写先红；specs/m4-batch specs.md S1/design §1；tasks T03）。

授权链=specs/m4-batch tasks T03 + proposal 断言影响面盘点（对账单不得引入他租户
字符串=检查 8 扩展语义）+ PRD-B FR-B09/§10（disputed 标记+暂不计入结算；只计价
不收费）。口径：
- 端点 GET /api/billing/statement?month=YYYY-MM（dashboard:view）；月度窗口=自然月；
  逐条 CSV（BE id/session/request/判定 ts/计量 created_at/24h 认账时点/状态）；
- 四态：billable（已认账 created_at+24h≤now）/pending_24h（未到期）/
  rolled_back（audit 有 metered 行而计量表行已删=重开回滚）/disputed（disputes 表
  关联，暂不计入结算——PRD §10②）；
- 汇总=阶梯计价（pricing_tiers JSON [{"up_to":N,"unit_cents":X}] 渐进阶梯，超额档
  递减；末档 up_to=null=溢出价；只计价不收费）；
- 跨租户 404 存在性不泄漏（404 响应体逐字节一致，与 trace 端点同口径）；
  他租户字符串零出现（盘点清单检查 8 扩展）；
- 影子期免费：对账单月度含影子期说明行（零计量会话不入逐条）。
"""
import datetime
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

NOW = datetime.datetime(2026, 11, 16, 12, 0, 0)
MONTH = "2026-11"
TENANT = "retail_demo_1"


def _audit_row(rid, step, ts, tenant=TENANT, status="resolved"):
    return {"ts": ts, "request_id": rid, "tenant_id": tenant,
            "session_id": "sess-st-1", "step": step,
            "detail": {"status": status, "intent": "refund"}
            if step == "judged" else
            ({"event_type": "resolution"} if step == "metered"
             else {"status": status})}


def _pair(rid, ts, tenant=TENANT):
    return [_audit_row(rid, "judged", ts, tenant),
            _audit_row(rid, "metered", ts, tenant)]


def _rows(billing_id, rid, created_at, session="sess-st-1"):
    return {"billing_id": billing_id, "request_id": rid, "session_id": session,
            "created_at": created_at}


def _write_audit(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ============ 阶梯计价纯函数（design §1 汇总） ============

TIERS = [{"up_to": 50, "unit_cents": 99},
         {"up_to": 200, "unit_cents": 79},
         {"up_to": None, "unit_cents": 59}]


def test_tier_cost_progressive_boundaries():
    from base.billing.meter import tier_cost_cents
    assert tier_cost_cents(0, TIERS) == 0
    assert tier_cost_cents(50, TIERS) == 50 * 99        # 恰 up_to 全按首档
    assert tier_cost_cents(51, TIERS) == 50 * 99 + 1 * 79
    assert tier_cost_cents(250, TIERS) == 50 * 99 + 150 * 79 + 50 * 59


def test_tier_cost_single_overflow_tier_and_invalid():
    from base.billing.meter import tier_cost_cents
    assert tier_cost_cents(7, [{"up_to": None, "unit_cents": 99}]) == 7 * 99
    for bad in ([], [{"up_to": 10}], [{"up_to": None, "unit_cents": "x"}],
                [{"up_to": 5, "unit_cents": 99}, {"up_to": 3, "unit_cents": 59}]):
        with pytest.raises(ValueError):
            tier_cost_cents(1, bad)


# ============ 四态逐条推导纯函数（specs.md S1/design §1 状态机） ============

def test_statement_rows_four_states_month_and_tenant(tmp_path):
    """四态+月份过滤+租户过滤+影子不入单。"""
    from apps.service.recompute import statement_rows
    audit = str(tmp_path / "audit.jsonl")
    r_matured = "req-st-mat"
    r_pending = "req-st-pend"
    r_prev = "req-st-prev"     # 10 月计量 → 不入 2026-11 单
    r_rolled = "req-st-rolled"  # 表行已删
    r_disp = "req-st-disp"
    r_shadow = "req-st-shadow"  # 影子：judged resolved 无 metered 行
    other_t = "req-st-other"   # 他租户
    rows = (_pair(r_matured, "2026-11-10T08:00:00")
            + _pair(r_pending, "2026-11-15T13:00:00")
            + _pair(r_prev, "2026-10-20T09:00:00")
            + _pair(r_rolled, "2026-11-12T09:00:00")
            + _pair(r_disp, "2026-11-13T09:00:00")
            + _pair(other_t, "2026-11-14T09:00:00", tenant="retail_demo_2")
            + [_audit_row(r_shadow, "judged", "2026-11-14T10:00:00"),
               _audit_row(r_shadow, "responded", "2026-11-14T10:00:00")])
    _write_audit(audit, rows)
    table = [_rows("BE-aaa", r_matured, "2026-11-10T08:00:00"),
             _rows("BE-bbb", r_pending, "2026-11-15T13:00:00"),
             _rows("BE-ccc", r_prev, "2026-10-20T09:00:00"),
             _rows("BE-eee", r_disp, "2026-11-13T09:00:00")]
    out = statement_rows(audit, TENANT, MONTH, NOW, table,
                         disputed_request_ids={r_disp})
    by_status = {}
    for row in out:
        by_status.setdefault(row["status"], []).append(row["request_id"])
    assert by_status == {"billable": [r_matured], "pending_24h": [r_pending],
                         "rolled_back": [r_rolled], "disputed": [r_disp]}
    rolled = [r for r in out if r["request_id"] == r_rolled][0]
    assert rolled["billing_id"] is None           # 回滚行 BE 不可复原（行已删，如实空）
    assert rolled["ack_at"] == "2026-11-13T09:00:00"  # metered+24h 仍可算
    assert all(r["request_id"] != r_prev for r in out)      # 月份过滤
    assert all(r["request_id"] != other_t for r in out)     # 租户过滤
    assert all(r["request_id"] != r_shadow for r in out)    # 影子不入单（零计量=免费）


def test_statement_rows_ack_boundary_pending_vs_billable():
    """认账边界与 billable_count 同口径（严格 ≥：恰 +24h00m00s=billable）。"""
    from apps.service.recompute import statement_rows
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        audit = os.path.join(d, "audit.jsonl")
        exact = "2026-11-15T12:00:00"  # +24h == NOW → billable
        under = "2026-11-15T12:00:01"  # +24h > NOW → pending
        _write_audit(audit, _pair("req-x-1", exact) + _pair("req-x-2", under))
        table = [_rows("BE-x1", "req-x-1", exact), _rows("BE-x2", "req-x-2", under)]
        out = statement_rows(audit, TENANT, MONTH, NOW, table)
        statuses = {r["request_id"]: r["status"] for r in out}
        assert statuses == {"req-x-1": "billable", "req-x-2": "pending_24h"}


# ============ 端点（HTTP 级；helpers 夹具同 test_reopen_rollback API 级口径） ============

def _matured_seed(db_path, audit_path, rid, billing_id,
                  created="2026-11-16T00:00:00"):
    """落一条已认账计量（表行+audit judged/metered 对，created_at 老于 24h）。"""
    db = sqlite3.connect(db_path)
    try:
        from base.billing.meter import ensure_schema
        ensure_schema(db)
        db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
                   " created_at, billing_id) VALUES(?, 'sess-bill-1', 'resolution',"
                   " ?, ?)", (rid, created, billing_id))
        db.commit()
    finally:
        db.close()
    with open(audit_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(_audit_row(rid, "judged", created)) + "\n")
        f.write(json.dumps(_audit_row(rid, "metered", created)) + "\n")


def _get_statement(base, token, month=MONTH, extra=""):
    from tests.helpers import http
    return http(base, f"/api/billing/statement?month={month}{extra}", token=token)


def _raw_get_statement(base, token, month=MONTH, extra=""):
    """原始字节版（404 逐字节取证）；helpers.http 返回 (status, raw_bytes)。"""
    from tests.helpers import http
    return http(base, f"/api/billing/statement?month={month}{extra}", token=token)


def test_statement_endpoint_csv_summary_tiers_disputed_shadow_note():
    """200 CSV：合成标注+四态逐条+汇总（阶梯计价）+disputed 关联+影子说明行。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    audit_path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "logs", "audit.jsonl")
    db_path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "data", "tenants", f"{TENANT}.db")
    # 平台配置：tenant 1 阶梯（首档 1 条 99 分）；tenant 2 争议行引用
    import sqlite3 as _s3
    plat = _s3.connect(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "data", "tenants", "platform.db"))
    try:
        from base.billing.meter import ensure_pricing_column
        ensure_pricing_column(plat)
        plat.execute("UPDATE tenant_config SET pricing_tiers=? WHERE tenant_id=?",
                     (json.dumps([{"up_to": 1, "unit_cents": 99},
                                  {"up_to": None, "unit_cents": 59}]), TENANT))
        plat.commit()
    finally:
        plat.close()
    # 真实 chat 一条（pending 态）+ 注入一条已认账（matured 态）+ disputes 关联行
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "物流到哪了"})
        assert st == 200 and jbody(raw)["status"] == "resolved"
        rid_chat = jbody(raw)["request_id"]
        _matured_seed(db_path, audit_path, "req-bill-mat-1", "BE-mat000001")
        _matured_seed(db_path, audit_path, "req-bill-mat-2", "BE-mat000002",
                      created="2026-11-16T00:30:00")
        db = sqlite3.connect(db_path)
        try:
            from base.workflow.closure import ensure_schema as _ens
            _ens(db)
            db.execute("INSERT INTO disputes(id, request_id, reason, created_at)"
                       " VALUES('D-1', 'req-bill-mat-2', '判定争议（合成演示数据）',"
                       " '2026-11-16T01:00:00')")
            db.commit()
        finally:
            db.close()
        st, raw = _get_statement(BASE, token)
        assert st == 200, f"对账单应 200: {st} {raw[:200]!r}"
        text = raw.decode("utf-8")
        assert "合成演示数据" in text and "只计量不收费" in text
        assert "billing_id,session_id,request_id,judged_ts,metered_created_at,ack_at_24h,status" in text
        assert "BE-mat000001" in text and "billable" in text       # matured 未争议
        assert "BE-mat000002" in text and "disputed" in text       # dispute 关联标记
        assert rid_chat in text and "pending_24h" in text          # chat 条目 pending
        assert "section=summary" in text and "month,2026-11" in text
        assert "billable,1" in text and "disputed,1" in text       # disputed 不计入结算
        assert "pending_24h,1" in text
        assert "total_cents,99" in text  # 结算=1×首档 99 分（disputed 已排除，PRD §10②）
        assert "pricing_tiers," in text  # 阶梯配置渲染（租户级）
        assert "影子期免费" in text                                  # 影子期说明行
        assert "section=disputes" in text and "req-bill-mat-1" in text
        # 他租户字符串零出现（盘点清单检查 8 扩展语义）
        assert "retail_demo_2" not in text and "SO-2-" not in text
    finally:
        stop_server(proc)


def test_statement_endpoint_cross_tenant_404_bytes_and_validation():
    """跨租户 404 逐字节一致（存在性不泄漏）；month 非法 422；无 token 401。"""
    from tests.helpers import (BASE, login, reset_state, start_server,
                               stop_server)
    reset_state()
    proc = start_server()
    try:
        t1 = login(BASE, "admin_1", "Admin-Demo-2026")
        t2 = login(BASE, "admin_2", "Admin-Demo-2026")
        st_a, raw_a = _raw_get_statement(BASE, t1, extra="&tenant_id=retail_demo_2")
        st_b, raw_b = _raw_get_statement(BASE, t2, extra="&tenant_id=retail_demo_3")
        assert st_a == 404 and st_b == 404
        # 逐字节一致（存在性不泄漏）——归一 request_id 后逐字节，同
        # test_trace_api._norm 既有口径（每请求 request_id 唯一，非泄漏字段）
        import re as _re
        norm = lambda b: _re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', b)
        assert norm(raw_a) == norm(raw_b)
        err = json.loads(raw_a)
        assert err["error"]["code"] == "E_CROSS_TENANT"
        st_c, _ = _get_statement(BASE, t1, extra="&tenant_id=retail_demo_1")
        assert st_c == 200  # 本租户显式指名放行
        st_d, raw_d = _get_statement(BASE, t1, month="2026-13")
        assert st_d == 422 and json.loads(raw_d)["error"]["code"] == "E_VALIDATION"
        st_e, raw_e = _get_statement(BASE, t1, month="not-a-month")
        assert st_e == 422
        from tests.helpers import http as _http
        st_no, _raw_no = _http(BASE, f"/api/billing/statement?month={MONTH}")
        assert st_no == 401
    finally:
        stop_server(proc)
