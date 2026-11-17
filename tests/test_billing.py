"""T01 BE- 计费事件 ID 测试（TDD：先写先红；specs/m4-batch specs.md S1/design §1）。

授权链=specs/m4-batch tasks T01（proposal 断言影响面盘点：test_meter 行形状严格化
随本任务）。口径：
- 契约 §1 BE- 生效（自 B-S10/M4 计费真实化起生效）：billable_events 只增列
  billing_id TEXT，record_event 生成 BE-<uuid4.hex[:12]>；自增 PK 保留（兼容既有行）；
- 迁移幂等：ALTER TABLE ADD COLUMN 只增列 + UNIQUE 索引；旧 schema 表/新 schema 表
  /表不存在三种形态重复调用零副作用；
- 防刷=计量表 request_id 唯一（UNIQUE 索引，迁移幂等）：同 request 重复计量违反
  约束必须失败（IntegrityError），不许静默双记。
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _seed_shape_db():
    """切片 1 种子 schema 的 billable_events 形状（无 billing_id 列——迁移对象）。"""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE billable_events("
               " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
               " session_id TEXT, event_type TEXT, created_at TEXT)")
    return db


def _columns(db):
    return {r[1] for r in db.execute("PRAGMA table_info(billable_events)")}


def test_record_event_writes_billing_id_be_prefix():
    """record_event 落 billing_id=BE-<12 位>（契约 §1 BE- 生效）。"""
    from base.billing.meter import record_event
    db = _seed_shape_db()
    record_event(db, "req-be-0001", "sess-be-0001", "resolution")
    row = db.execute("SELECT request_id, session_id, event_type, billing_id "
                     "FROM billable_events").fetchone()
    assert row[:3] == ("req-be-0001", "sess-be-0001", "resolution")
    billing_id = row[3]
    assert isinstance(billing_id, str) and billing_id.startswith("BE-")
    body = billing_id[len("BE-"):]
    assert len(body) == 12 and all(c in "0123456789abcdef" for c in body)


def test_billing_ids_unique_across_events():
    """多次计量事件 billing_id 互不相同（ID 一经生成不可复用，契约 §1）。"""
    from base.billing.meter import record_event
    db = _seed_shape_db()
    for i in range(20):
        record_event(db, f"req-uniq-{i:04d}", "sess-uniq", "resolution")
    ids = [r[0] for r in db.execute(
        "SELECT billing_id FROM billable_events ORDER BY id")]
    assert len(ids) == 20 and len(set(ids)) == 20
    assert all(i.startswith("BE-") for i in ids)


def test_migration_adds_column_idempotent_old_schema():
    """旧 schema 表：ensure_schema 加列幂等（调用两次零副作用、数据保留）。"""
    from base.billing.meter import ensure_schema
    db = _seed_shape_db()
    db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
               " created_at) VALUES('req-old-1', 's', 'resolution', '2026-11-14T00:00:00')")
    db.commit()
    ensure_schema(db)
    ensure_schema(db)  # 幂等：第二次调用不报错不加列
    assert "billing_id" in _columns(db)
    row = db.execute("SELECT request_id, billing_id FROM billable_events").fetchone()
    assert row[0] == "req-old-1" and row[1] is None  # 既有行 billing_id 为 NULL（兼容）
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 1


def test_migration_new_schema_and_missing_table_idempotent():
    """已含 billing_id 的表与不存在的表：ensure_schema 幂等。"""
    from base.billing.meter import ensure_schema
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE billable_events("
               " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
               " session_id TEXT, event_type TEXT, created_at TEXT,"
               " billing_id TEXT)")
    ensure_schema(db)
    assert "billing_id" in _columns(db)
    db2 = sqlite3.connect(":memory:")
    assert _columns(db2) == set()  # 表不存在
    ensure_schema(db2)
    assert "billing_id" in _columns(db2)  # 建表即含新列
    record_missing_ok = db2.execute(
        "SELECT sql FROM sqlite_master WHERE name='billable_events'").fetchone()[0]
    assert "billing_id" in record_missing_ok


def test_duplicate_request_id_rejected_by_unique_index():
    """防刷：同 request 重复计量违反 UNIQUE 约束（IntegrityError，不静默双记）。"""
    from base.billing.meter import record_event
    db = _seed_shape_db()
    record_event(db, "req-dup-1", "sess-dup", "resolution")
    try:
        record_event(db, "req-dup-1", "sess-dup", "resolution")
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("同 request 重复计量未被 UNIQUE 约束拦截（防刷失效）")
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 1


def test_non_resolution_event_no_row_no_billing_id():
    """非 resolution 事件类型不计量（既有口径回归守护：escalated/unresolved）。"""
    from base.billing.meter import record_event
    db = _seed_shape_db()
    record_event(db, "req-esc-1", "sess-esc", "escalated")
    record_event(db, "req-unr-1", "sess-esc", "unresolved")
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 0
