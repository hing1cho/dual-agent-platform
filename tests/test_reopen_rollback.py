"""B-S8 T02 24h 重开回滚测试（时钟注入边界 + billable 重放误差 0，specs.md S2）。

口径：specs/m3-batch-bs8s9 specs.md S2 + design §1（重开回滚=reducer 事件重放，
recompute 扩展）+ FR-B05（办结口径=处理完成且 24h 未重开）。
- 办结后 24h 内重开：状态回滚（reopened=处理中口径）+ billable_events 对应
  resolution 事件回滚（SEC1 S6=after_sales 归因粒度：回滚集合=refunds.
  after_sales_id 关联 request——夹具补 refunds 绑定行）；办结计数
  （billable_events 行数）= 重算计数
  （recompute(audit, tenant, exclude_requests={回滚 request_id})），误差 0；
  排除粒度=request_id（归因 request 集合；同会话重放后的新办结仍计入）；
- 边界：now-办结=23h59m59s → 回滚；24h00m00s+1s → 不回滚（转人工通道，
  IllegalTransition，计数不变）。
"""
import datetime
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apps.service.recompute import recompute  # noqa: E402
from base.workflow.closure import (  # noqa: E402
    IllegalTransition,
    apply_event,
    create_after_sales,
    get_after_sales,
    reopen_after_sales,
)

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）
TENANT = "retail_demo_1"
SESSION = "sess-rb-01"
TENANT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "data", "tenants", "retail_demo_1.db")


def _tmp_db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "t.db"))
    from base.workflow.closure import ensure_schema
    ensure_schema(db)
    # 计费表（切片 1 种子 schema 的 billable_events 形状；回滚目标表）
    db.execute("CREATE TABLE billable_events("
               " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
               " session_id TEXT, event_type TEXT, created_at TEXT)")
    return db


def _write_audit(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _judged_row(req_id, status="resolved"):
    return {"ts": "2026-11-14T12:00:00.000+08:00", "request_id": req_id,
            "tenant_id": TENANT, "session_id": SESSION, "step": "judged",
            "detail": {"status": status, "intent": "refund"}}


def _drive_to_closed(db, closed_at):
    """建单并驱动到 closed（注入时钟逐步推进）+refunds 归因行（SEC1 S6：回滚
    集合=refunds.after_sales_id 关联 request）+落 1 条 resolution 计费事件
    （模拟该会话办结判定时的 metered 记录）。"""
    create_after_sales(db, "AS-RB-001", SESSION, "SO-1-001",
                       opened_at=closed_at - datetime.timedelta(hours=4))
    apply_event(db, "AS-RB-001", "accept", closed_at - datetime.timedelta(hours=4))
    apply_event(db, "AS-RB-001", "verify", closed_at - datetime.timedelta(hours=3))
    apply_event(db, "AS-RB-001", "process", closed_at - datetime.timedelta(hours=1))
    apply_event(db, "AS-RB-001", "close", closed_at)
    db.execute("INSERT INTO refunds(request_id, after_sales_id, amount_cents,"
               " status, initiator, created_at) VALUES('req-rb-0001', 'AS-RB-001',"
               " 2400, 'executed', 'U-1-002', ?)",
               (closed_at.isoformat(timespec="seconds"),))
    db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
               " created_at) VALUES('req-rb-0001', ?, 'resolution', ?)",
               (SESSION, closed_at.isoformat(timespec="seconds")))
    db.commit()


def test_reopen_within_window_rolls_back_billable_exact_zero(tmp_path):
    """24h 内重开：回滚至处理中口径 + 计费回滚；重放计数=重算计数，误差 0。"""
    audit = str(tmp_path / "audit.jsonl")
    closed_at = T0 - datetime.timedelta(hours=1)
    db = _tmp_db(tmp_path)
    _drive_to_closed(db, closed_at)
    _write_audit(audit, [_judged_row("req-rb-0001")])
    # 回滚前：办结计数=重算计数=1
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 1
    assert recompute(audit, TENANT) == 1
    # 重开（办结后 1h，窗内）
    info = reopen_after_sales(db, "AS-RB-001", T0)
    assert info["state"] == "reopened"
    assert info["rolled_back"] == ["req-rb-0001"]
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 0
    # 重放口径：重算排除已回滚 request → 与 billable 行数一致，误差 0
    recount = recompute(audit, TENANT, exclude_requests={"req-rb-0001"})
    assert recount == 0
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == recount
    db.close()


def test_reopen_boundary_23h59m59s_rolls_back(tmp_path):
    """边界：办结后 23h59m59s 重开 → 回滚。"""
    closed_at = T0
    now = closed_at + datetime.timedelta(hours=23, minutes=59, seconds=59)
    db = _tmp_db(tmp_path)
    _drive_to_closed(db, closed_at)
    _write_audit(str(tmp_path / "audit.jsonl"), [_judged_row("req-rb-0001")])
    info = reopen_after_sales(db, "AS-RB-001", now)
    assert info["state"] == "reopened" and info["rolled_back"] == ["req-rb-0001"]
    db.close()


def test_reopen_boundary_24h00m01s_not_rolled_back(tmp_path):
    """边界：办结后 24h00m00s+1s 重开 → 不回滚（转人工通道），计数不变。"""
    closed_at = T0
    now = closed_at + datetime.timedelta(hours=24, seconds=1)
    db = _tmp_db(tmp_path)
    _drive_to_closed(db, closed_at)
    audit = str(tmp_path / "audit.jsonl")
    _write_audit(audit, [_judged_row("req-rb-0001")])
    with pytest.raises(IllegalTransition):
        reopen_after_sales(db, "AS-RB-001", now)
    assert get_after_sales(db, "AS-RB-001")[3] == "closed"  # 状态未迁移
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 1
    assert recompute(audit, TENANT) == 1  # 重算计数不变，误差 0 保持
    db.close()


def test_reopen_rollback_event_replay_recount(tmp_path):
    """reducer 事件重放口径：回滚后重放再办结 → 新办结计入、旧办结不计，误差 0。"""
    audit = str(tmp_path / "audit.jsonl")
    closed_at = T0 - datetime.timedelta(hours=2)
    db = _tmp_db(tmp_path)
    _drive_to_closed(db, closed_at)
    _write_audit(audit, [_judged_row("req-rb-0001"), _judged_row("req-rb-0002")])
    reopen_after_sales(db, "AS-RB-001", T0)
    # 重放：reopened 再走 process→close → 新办结产生新计费事件（重放可复现）
    apply_event(db, "AS-RB-001", "process", T0 + datetime.timedelta(hours=1))
    apply_event(db, "AS-RB-001", "close", T0 + datetime.timedelta(hours=2))
    db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
               " created_at) VALUES('req-rb-0002', ?, 'resolution', ?)",
               (SESSION, (T0 + datetime.timedelta(hours=2)).isoformat(timespec="seconds")))
    db.commit()
    # 办结计数=1（仅新办结）；重算排除旧 request → 同为 1，误差 0
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 1
    assert recompute(audit, TENANT, exclude_requests={"req-rb-0001"}) == 1
    db.close()


def test_reopen_unknown_ticket_rejected(tmp_path):
    """不存在工单重开拒绝（fail closed，不产生任何写操作）。"""
    db = _tmp_db(tmp_path)
    with pytest.raises(IllegalTransition):
        reopen_after_sales(db, "AS-NOT-EXIST", T0)
    db.close()


# ============ API 级验证（胶水层随实现提交：PLAYBOOK §6 胶水不强制 TDD） ============

def test_reopen_endpoint_window_overwindow_and_unknown():
    """POST /api/after_sales/{id}/reopen：窗内 200+回滚列表；超窗 422；不存在 404。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state, start_server,
                               stop_server)
    reset_state()
    now = datetime.datetime.now()
    db = sqlite3.connect(TENANT_DB)
    try:
        from base.workflow.closure import ensure_schema as _ensure
        _ensure(db)
        db.execute("CREATE TABLE IF NOT EXISTS billable_events("
                   " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
                   " session_id TEXT, event_type TEXT, created_at TEXT)")
        for as_id, hours_ago, req in (("AS-RB-API-001", 1, "req-rb-api-0001"),
                                      ("AS-RB-API-002", 25, "req-rb-api-0002")):
            closed_at = now - datetime.timedelta(hours=hours_ago)
            create_after_sales(db, as_id, f"sess-{as_id.lower()}", "SO-1-001",
                               opened_at=(closed_at - datetime.timedelta(hours=1))
                               .isoformat(timespec="seconds"))
            for ev, ts in (("accept", closed_at - datetime.timedelta(hours=1)),
                           ("verify", closed_at - datetime.timedelta(minutes=50)),
                           ("process", closed_at - datetime.timedelta(minutes=40)),
                           ("close", closed_at)):
                apply_event(db, as_id, ev, ts)
            db.execute("INSERT INTO refunds(request_id, after_sales_id,"
                       " amount_cents, status, initiator, created_at)"
                       " VALUES(?, ?, 2400, 'executed', 'U-1-002', ?)",
                       (req, as_id, closed_at.isoformat(timespec="seconds")))
            db.execute("INSERT INTO billable_events(request_id, session_id,"
                       " event_type, created_at) VALUES(?, ?, 'resolution', ?)",
                       (req, f"sess-{as_id.lower()}",
                        closed_at.isoformat(timespec="seconds")))
        db.commit()
    finally:
        db.close()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/after_sales/AS-RB-API-001/reopen", token=token)
        body = jbody(raw)
        assert st == 200, f"窗内重开应 200: {st} {raw[:200]!r}"
        assert body["state"] == "reopened"
        assert body["rolled_back"] == ["req-rb-api-0001"]
        st2, raw2 = post(BASE, "/api/after_sales/AS-RB-API-002/reopen", token=token)
        assert st2 == 422, f"超窗重开应 422: {st2} {raw2[:200]!r}"
        st3, raw3 = post(BASE, "/api/after_sales/AS-NOT-EXIST/reopen", token=token)
        assert st3 == 404 and jbody(raw3)["error"]["code"] == "E_CROSS_TENANT"
    finally:
        stop_server(proc)
