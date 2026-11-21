"""S6 重开回滚归因粒度（SEC1 T05，specs/sec1-safety-hardening specs.md S6/design
§2；审计 ROUND1 Should 12/ROUND2 Should 16+变更单③ 措辞更正授权）。

对抗面（审计 live 探针：重开一张售后单删掉整个会话计量事件=两条全删）：
- 回滚范围=该 after_sales 单**归因**的计费事件（refunds.after_sales_id↔request_id
  关联，非整 session 全删）；
- 同 session 两单独立重开=只回滚对应单（审计反题转正测）；
- 无 refunds 关联的售后单重开 → rolled_back=[]（无归因证据不回滚，诚实）；
- 对账重算（recompute exclude）同口径，误差 0 判据保持。
"""
import datetime
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apps.service.recompute import recompute  # noqa: E402
from base.workflow.closure import (  # noqa: E402
    ensure_schema,
    apply_event,
    create_after_sales,
    reopen_after_sales,
)

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)
TENANT = "retail_demo_1"
SESSION = "sess-attr-01"


def _db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "t.db"))
    ensure_schema(db)
    db.execute("CREATE TABLE billable_events("
               " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
               " session_id TEXT, event_type TEXT, created_at TEXT)")
    return db


def _write_audit(path, req_ids):
    with open(path, "w", encoding="utf-8") as f:
        for rid in req_ids:
            f.write(json.dumps({
                "ts": "2026-11-14T12:00:00.000+08:00", "request_id": rid,
                "tenant_id": TENANT, "session_id": SESSION, "step": "judged",
                "detail": {"status": "resolved", "intent": "refund"}}) + "\n")


def _create_closed_with_refund(db, as_id, req_id, closed_at):
    """建单→closed+refunds 归因行（after_sales_id 绑定）+计费事件 1 条。"""
    create_after_sales(db, as_id, SESSION, "SO-1-001",
                       opened_at=closed_at - datetime.timedelta(hours=4))
    for ev, ts in (("accept", closed_at - datetime.timedelta(hours=4)),
                   ("verify", closed_at - datetime.timedelta(hours=3)),
                   ("process", closed_at - datetime.timedelta(hours=1)),
                   ("close", closed_at)):
        apply_event(db, as_id, ev, ts)
    db.execute("INSERT INTO refunds(request_id, after_sales_id, amount_cents,"
               " status, initiator, created_at) VALUES(?,?,?,?,?,?)",
               (req_id, as_id, 2400, "executed", "U-1-002",
                closed_at.isoformat(timespec="seconds")))
    db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
               " created_at) VALUES(?, ?, 'resolution', ?)",
               (req_id, SESSION, closed_at.isoformat(timespec="seconds")))
    db.commit()


def test_same_session_two_tickets_reopen_independently(tmp_path):
    """同 session 两单独立重开：重开 A 只回滚 A 的归因事件，B 零波及（审计反题转正测）。"""
    audit = str(tmp_path / "audit.jsonl")
    db = _db(tmp_path)
    closed = T0 - datetime.timedelta(hours=1)
    _create_closed_with_refund(db, "AS-ATTR-A", "req-attr-000a", closed)
    _create_closed_with_refund(db, "AS-ATTR-B", "req-attr-000b", closed)
    _write_audit(audit, ["req-attr-000a", "req-attr-000b"])
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 2
    assert recompute(audit, TENANT) == 2
    info_a = reopen_after_sales(db, "AS-ATTR-A", T0)
    assert info_a["rolled_back"] == ["req-attr-000a"]  # 只回滚对应单
    rows = {r[0] for r in db.execute(
        "SELECT request_id FROM billable_events").fetchall()}
    assert rows == {"req-attr-000b"}  # B 零波及
    # 重算同口径（排除 A 的归因 request）→ 与表内剩余行一致，误差 0
    assert recompute(audit, TENANT,
                     exclude_requests=info_a["rolled_back"]) == 1
    # 独立重开 B：只回滚 B
    info_b = reopen_after_sales(db, "AS-ATTR-B", T0)
    assert info_b["rolled_back"] == ["req-attr-000b"]
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 0
    assert recompute(audit, TENANT,
                     exclude_requests=set(info_a["rolled_back"])
                     | set(info_b["rolled_back"])) == 0
    db.close()


def test_unattributed_ticket_reopens_without_rollback(tmp_path):
    """无 refunds 关联的售后单重开 → rolled_back=[]（无归因证据不回滚，零误删）。"""
    audit = str(tmp_path / "audit.jsonl")
    db = _db(tmp_path)
    closed = T0 - datetime.timedelta(hours=1)
    create_after_sales(db, "AS-ATTR-C", SESSION, "SO-1-002",
                       opened_at=closed - datetime.timedelta(hours=4))
    for ev, ts in (("accept", closed - datetime.timedelta(hours=4)),
                   ("verify", closed - datetime.timedelta(hours=3)),
                   ("process", closed - datetime.timedelta(hours=1)),
                   ("close", closed)):
        apply_event(db, "AS-ATTR-C", ev, ts)
    db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
               " created_at) VALUES('req-attr-000x', ?, 'resolution', ?)",
               (SESSION, closed.isoformat(timespec="seconds")))
    db.commit()
    _write_audit(audit, ["req-attr-000x"])
    info = reopen_after_sales(db, "AS-ATTR-C", T0)
    assert info["rolled_back"] == []  # 零归因=零回滚（审计探针反题转正测）
    assert db.execute("SELECT COUNT(*) FROM billable_events"
                      ).fetchone()[0] == 1  # 会话内他事件零波及
    db.close()


def test_reopen_api_returns_attributed_rollback(tmp_path):
    """API 级（胶水随实现）：reopen 端点 rolled_back=归因 request 列表。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    db = sqlite3.connect(os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data", "tenants", "retail_demo_1.db"))
    try:
        ensure_schema(db)
        db.execute("CREATE TABLE IF NOT EXISTS billable_events("
                   " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
                   " session_id TEXT, event_type TEXT, created_at TEXT)")
        now = datetime.datetime.now()
        closed = now - datetime.timedelta(hours=1)
        _create_closed_with_refund(db, "AS-ATTR-API-A", "req-attr-api-000a",
                                   closed)
        _create_closed_with_refund(db, "AS-ATTR-API-B", "req-attr-api-000b",
                                   closed)
    finally:
        db.close()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/after_sales/AS-ATTR-API-A/reopen",
                       token=token)
        body = jbody(raw)
        assert st == 200, f"窗内重开应 200: {st} {raw[:200]!r}"
        assert body["state"] == "reopened"
        assert body["rolled_back"] == ["req-attr-api-000a"]  # 只回滚对应单
        st2, raw2 = post(BASE, "/api/after_sales/AS-ATTR-API-B/reopen",
                         token=token)
        body2 = jbody(raw2)
        assert st2 == 200 and body2["rolled_back"] == ["req-attr-api-000b"]
    finally:
        stop_server(proc)
