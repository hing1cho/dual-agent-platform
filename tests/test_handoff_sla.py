"""B-S8 T05 转人工交接与 SLA 测试（FR-B06，specs.md S5 / design §4）。

- escalated → handoffs 行（摘要=会话文本截断+判定依据=pack hits）；
- SLA 阈值常量 24h、注入 now：超时 → 审计事件 sla_breach
  （detail={"session_id","hours_overdue"}，design §4 形状）；
  恰 24h 未超（严格大于才超时）；未超时不写审计。
"""
import datetime
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.workflow.handoff import (  # noqa: E402
    HANDOFF_SLA_HOURS,
    check_handoff_sla,
    create_handoff,
    make_summary,
)

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）


def _db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "t.db"))
    from base.workflow.closure import ensure_schema
    ensure_schema(db)
    return db


def _audit_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def test_sla_threshold_constant_is_24h():
    assert HANDOFF_SLA_HOURS == 24


def test_make_summary_truncates_and_keeps_evidence():
    """摘要=会话文本截断（200 字上限）+判定依据（pack hits）在位。"""
    text = "退" * 500
    hits = [{"layer": "escalation", "hit": True, "keyword": "投诉", "intent": None}]
    s = make_summary(text, hits)
    assert "退" * 200 in s and "退" * 201 not in s  # 截断到 200 字
    assert "escalation" in s and "投诉" in s  # 判定依据在位


def test_escalated_creates_handoff_row(tmp_path):
    """escalated 交接单：handoffs 行 id/session/summary/created_at。"""
    db = _db(tmp_path)
    hits = [{"layer": "escalation", "hit": True, "keyword": "投诉", "intent": None}]
    info = create_handoff(db, "sess-hd-01", T0, chat_text="我要投诉并退款" * 30,
                          hits=hits)
    row = db.execute("SELECT id, session_id, created_at FROM handoffs"
                     ).fetchone()
    assert row[0] == info["id"] and row[1] == "sess-hd-01"
    assert row[2] == T0.isoformat(timespec="seconds")
    summary = db.execute("SELECT summary FROM handoffs").fetchone()[0]
    assert "投诉" in summary
    db.close()


def test_sla_not_overdue_no_audit(tmp_path):
    """办结后 23h：未超 SLA → 不写 sla_breach 审计。"""
    audit = str(tmp_path / "audit.jsonl")
    db = _db(tmp_path)
    create_handoff(db, "sess-hd-02", T0 - datetime.timedelta(hours=23),
                   chat_text="客服在哪", hits=[])
    breached, _ = check_handoff_sla(db, "sess-hd-02", T0, tenant_id="retail_demo_1", audit_path=audit)
    assert breached is False
    assert _audit_rows(audit) == []
    db.close()


def test_sla_overdue_writes_breach_audit(tmp_path):
    """办结后 25h：SLA 超时 → sla_breach 审计行，detail 形状逐字。"""
    audit = str(tmp_path / "audit.jsonl")
    db = _db(tmp_path)
    create_handoff(db, "sess-hd-03", T0 - datetime.timedelta(hours=25),
                   chat_text="投诉", hits=[])
    breached, overdue = check_handoff_sla(db, "sess-hd-03", T0, tenant_id="retail_demo_1", audit_path=audit)
    assert breached is True and overdue > 0
    rows = [r for r in _audit_rows(audit) if r["step"] == "sla_breach"]
    assert len(rows) == 1
    assert rows[0]["detail"] == {"session_id": "sess-hd-03",
                                 "hours_overdue": overdue}
    db.close()


def test_sla_boundary_exactly_24h_not_overdue(tmp_path):
    """边界：恰 24h 未超（严格大于才超时）。"""
    audit = str(tmp_path / "audit.jsonl")
    db = _db(tmp_path)
    create_handoff(db, "sess-hd-04", T0 - datetime.timedelta(hours=24),
                   chat_text="查询", hits=[])
    breached, _ = check_handoff_sla(db, "sess-hd-04", T0, tenant_id="retail_demo_1", audit_path=audit)
    assert breached is False
    db.close()


def test_sla_breach_idempotent_per_check_call(tmp_path):
    """同会话两条交接单：各自独立判定（按 handoff created_at）。"""
    audit = str(tmp_path / "audit.jsonl")
    db = _db(tmp_path)
    create_handoff(db, "sess-hd-05", T0 - datetime.timedelta(hours=30),
                   chat_text="早单", hits=[])
    create_handoff(db, "sess-hd-05", T0 - datetime.timedelta(hours=1),
                   chat_text="新单", hits=[])
    breached, overdue = check_handoff_sla(db, "sess-hd-05", T0, tenant_id="retail_demo_1", audit_path=audit)
    assert breached is True and overdue > 0  # 取最早一条（最严口径）
    db.close()
