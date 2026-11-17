"""T06 计量与重算测试（TDD：先写先红）。

S3：resolved → billable_events +1；escalated/unresolved → +0；
recompute（stateless reducer 预演）数 = billable_events 行数，不一致要能被发现。
"""
import datetime
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

T_FIX = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）


def mini_db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE billable_events(id INTEGER PRIMARY KEY AUTOINCREMENT, "
               "request_id TEXT, session_id TEXT, event_type TEXT, created_at TEXT)")
    return db


def write_audit(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _judged(rid, tenant, status):
    return {"ts": "2026-11-14T00:00:00", "request_id": rid, "tenant_id": tenant,
            "session_id": "s", "step": "judged", "detail": {"status": status, "intent": None}}


def test_resolved_increments_once():
    from base.billing.meter import record_event
    db = mini_db()
    record_event(db, "req-1", "sess-1", "resolution", now=T_FIX)
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 1
    # 行形状断言严格化（specs/m4-batch proposal 断言影响面盘点，tasks T01 授权）：
    # 契约 §1 BE- 生效——计量行必须带 billing_id=BE-<uuid 前 12 位>（只增列，
    # 自增 PK 保留兼容既有行）；BE- 格式细节断言在 tests/test_billing.py。
    row = db.execute("SELECT request_id, session_id, event_type, billing_id "
                     "FROM billable_events").fetchone()
    assert row[:3] == ("req-1", "sess-1", "resolution")
    assert isinstance(row[3], str) and row[3].startswith("BE-") and len(row[3]) == 15


def test_escalated_and_unresolved_do_not_increment():
    from base.billing.meter import record_event
    db = mini_db()
    record_event(db, "req-1", "sess-1", "escalated", now=T_FIX)
    record_event(db, "req-2", "sess-1", "unresolved", now=T_FIX)
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 0


def test_recompute_matches_events(tmp_path):
    from base.billing.meter import record_event
    from apps.service.recompute import recompute
    db = mini_db()
    audit = str(tmp_path / "audit.jsonl")
    write_audit(audit, [_judged("r1", "t1", "resolved"),
                        _judged("r2", "t1", "escalated"),
                        _judged("r3", "t1", "resolved")])
    record_event(db, "r1", "s", "resolution", now=T_FIX)
    record_event(db, "r3", "s", "resolution", now=T_FIX)
    assert recompute(audit, "t1") == 2
    assert recompute(audit, "t1") == db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]


def test_recompute_detects_mismatch_and_filters_tenant(tmp_path):
    from base.billing.meter import record_event
    from apps.service.recompute import recompute
    db = mini_db()
    audit = str(tmp_path / "audit.jsonl")
    write_audit(audit, [_judged("r1", "t1", "resolved"),
                        _judged("r2", "t1", "resolved"),
                        _judged("r3", "t2", "resolved"),  # 其他租户，不计入 t1
                        {"ts": "t", "request_id": "r4", "tenant_id": "t1", "session_id": "s",
                         "step": "responded", "detail": {"status": "escalated"}},  # 非 judged 行
                        {"ts": "t", "request_id": "r5", "tenant_id": "t1", "session_id": "s",
                         "step": "received", "detail": {"text_len": 4}}])  # received 不算
    record_event(db, "r1", "s", "resolution", now=T_FIX)  # 表里只有 1 行，审计有 2 条 resolved → 可发现差异
    assert recompute(audit, "t1") == 2
    assert recompute(audit, "t1") != db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
    assert recompute(audit, "t2") == 1  # 租户过滤生效
