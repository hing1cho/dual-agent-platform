"""B-S8 T02 24h 重开回滚测试（时钟注入边界 + billable 重放误差 0，specs.md S2）。

口径：specs/m3-batch-bs8s9 specs.md S2 + design §1（重开回滚=reducer 事件重放，
recompute 扩展）+ FR-B05（办结口径=处理完成且 24h 未重开）。
- 办结后 24h 内重开：状态回滚（reopened=处理中口径）+ billable_events 对应
  resolution 事件回滚；办结计数（billable_events 行数）= 重算计数
  （recompute(audit, tenant, exclude_requests={回滚 request_id})），误差 0；
  排除粒度=request_id（回滚只回滚对应那次办结判定；同会话重放后的新办结仍计入）；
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


def _tmp_db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "t.db"))
    from base.workflow.closure import ensure_schema
    ensure_schema(db)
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
    """建单并驱动到 closed（注入时钟逐步推进），并落 1 条 resolution 计费事件
    （模拟该会话办结判定时的 metered 记录）。"""
    create_after_sales(db, "AS-RB-001", SESSION, "SO-1-001",
                       opened_at=closed_at - datetime.timedelta(hours=4))
    apply_event(db, "AS-RB-001", "accept", closed_at - datetime.timedelta(hours=4))
    apply_event(db, "AS-RB-001", "verify", closed_at - datetime.timedelta(hours=3))
    apply_event(db, "AS-RB-001", "process", closed_at - datetime.timedelta(hours=1))
    apply_event(db, "AS-RB-001", "close", closed_at)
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
