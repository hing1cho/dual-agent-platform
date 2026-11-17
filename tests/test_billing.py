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
import datetime
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

T_FIX = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）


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
    record_event(db, "req-be-0001", "sess-be-0001", "resolution", now=T_FIX)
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
        record_event(db, f"req-uniq-{i:04d}", "sess-uniq", "resolution", now=T_FIX)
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
    record_event(db, "req-dup-1", "sess-dup", "resolution", now=T_FIX)
    try:
        record_event(db, "req-dup-1", "sess-dup", "resolution", now=T_FIX)
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("同 request 重复计量未被 UNIQUE 约束拦截（防刷失效）")
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 1


def test_non_resolution_event_no_row_no_billing_id():
    """非 resolution 事件类型不计量（既有口径回归守护：escalated/unresolved）。"""
    from base.billing.meter import record_event
    db = _seed_shape_db()
    record_event(db, "req-esc-1", "sess-esc", "escalated", now=T_FIX)
    record_event(db, "req-unr-1", "sess-esc", "unresolved", now=T_FIX)
    assert db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0] == 0


# ============ T02 可计费重算器（specs/m4-batch specs.md S1/design §1；tasks T02） ============
# 授权链=specs/m4-batch tasks T02。口径：
# - 可计费=judged resolved（tenant 匹配）∧ 计量行存在（audit step=metered；影子期
#   零计量=无 metered 行即不计）∧ 计量时点+24h≤now（严格 ≥，恰 24h00m00s 计入）
#   ∧ request 不在重开回滚集合；
# - 注入 now（契约 §3 时钟注入铁律）；纯函数可重放；
# - 对账口径（#13 收紧/FR-B09）：可计费数（重算）=计量表认账行数（created_at+24h≤now
#   的剩余行）误差 0。


def _write_rows(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _audit_pair(rid, tenant, metered_ts, status="resolved"):
    """一组完整计量留痕：judged resolved + metered 行（同 request_id）。"""
    return [
        {"ts": metered_ts, "request_id": rid, "tenant_id": tenant,
         "session_id": "s", "step": "judged",
         "detail": {"status": status, "intent": "refund"}},
        {"ts": metered_ts, "request_id": rid, "tenant_id": tenant,
         "session_id": "s", "step": "metered", "detail": {"event_type": "resolution"}},
    ]


NOW = datetime.datetime(2026, 11, 16, 12, 0, 0)


def test_billable_counts_matured_only(tmp_path):
    """计量时点+24h≤now 才可计费：25h 前→计；1h 前→pending 不计。"""
    from apps.service.recompute import billable_count
    audit = str(tmp_path / "audit.jsonl")
    old = (NOW - datetime.timedelta(hours=25)).isoformat(timespec="seconds")
    fresh = (NOW - datetime.timedelta(hours=1)).isoformat(timespec="seconds")
    _write_rows(audit, _audit_pair("req-old-1", "t1", old)
                + _audit_pair("req-new-1", "t1", fresh))
    assert billable_count(audit, "t1", NOW) == 1


def test_billable_boundary_exactly_24h_is_billable():
    """边界：计量时点+恰 24h00m00s → 可计费（严格 ≥）；23h59m59s → 不可计费。"""
    from apps.service.recompute import billable_count
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        audit = os.path.join(d, "audit.jsonl")
        exact = (NOW - datetime.timedelta(hours=24)).isoformat(timespec="seconds")
        _write_rows(audit, _audit_pair("req-b-1", "t1", exact))
        assert billable_count(audit, "t1", NOW) == 1
        just_under = (NOW - datetime.timedelta(hours=23, minutes=59, seconds=59)
                      ).isoformat(timespec="seconds")
        _write_rows(audit, _audit_pair("req-b-2", "t1", just_under))
        assert billable_count(audit, "t1", NOW) == 0


def test_billable_ignores_missing_metered_row_shadow():
    """影子期零计量口径：judged resolved 但无 metered 行（影子拦截）→ 不计，
    对账不破（audit 重算与计量表剩余行天然一致）。"""
    from apps.service.recompute import billable_count
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        audit = os.path.join(d, "audit.jsonl")
        old = (NOW - datetime.timedelta(hours=25)).isoformat(timespec="seconds")
        shadow = [
            {"ts": old, "request_id": "req-sh-1", "tenant_id": "t1",
             "session_id": "s", "step": "judged",
             "detail": {"status": "resolved", "intent": "faq"}},
            {"ts": old, "request_id": "req-sh-1", "tenant_id": "t1",
             "session_id": "s", "step": "responded", "detail": {"status": "resolved"}},
        ]
        _write_rows(audit, _audit_pair("req-m-1", "t1", old) + shadow)
        assert billable_count(audit, "t1", NOW) == 1


def test_billable_excludes_reopened_rolled_back():
    """重开回滚排除：exclude 集合内 request 不计（同会话新办结仍计入）。"""
    from apps.service.recompute import billable_count
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        audit = os.path.join(d, "audit.jsonl")
        old = (NOW - datetime.timedelta(hours=25)).isoformat(timespec="seconds")
        _write_rows(audit, _audit_pair("req-rb-1", "t1", old)
                    + _audit_pair("req-ok-1", "t1", old))
        assert billable_count(audit, "t1", NOW,
                              reopen_rolled_back={"req-rb-1"}) == 1
        assert billable_count(audit, "t1", NOW) == 2


def test_billable_tenant_filter_and_aware_ts():
    """租户过滤 + 带 tz audit ts（.astimezone 形状）按本地墙钟归一（契约 §3 naive）。"""
    from apps.service.recompute import billable_count
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        audit = os.path.join(d, "audit.jsonl")
        old_aware = (NOW - datetime.timedelta(hours=25)).isoformat() + "+08:00"
        _write_rows(audit, _audit_pair("req-tz-1", "t1", old_aware)
                    + _audit_pair("req-tz-2", "t2", old_aware))
        assert billable_count(audit, "t1", NOW) == 1
        assert billable_count(audit, "t2", NOW) == 1


def test_billable_matches_matured_table_rows_reconciliation():
    """对账（FR-B09 收紧/误差 0）：重算数==计量表认账行数（matured 剩余行）。
    覆盖四态：matured/pending_24h/rolled_back（表行已删）/shadow（无计量行）。"""
    from apps.service.recompute import billable_count
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        audit = os.path.join(d, "audit.jsonl")
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE billable_events("
                   " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
                   " session_id TEXT, event_type TEXT, created_at TEXT,"
                   " billing_id TEXT)")
        old = (NOW - datetime.timedelta(hours=25)).isoformat(timespec="seconds")
        fresh = (NOW - datetime.timedelta(hours=1)).isoformat(timespec="seconds")
        # matured：judged+metered+表行（created_at 老于 24h）
        _write_rows(audit, _audit_pair("req-mat-1", "t1", old)
                    + _audit_pair("req-pend-1", "t1", fresh)          # pending_24h
                    + _audit_pair("req-rb-1", "t1", old)              # rolled_back
                    + [{"ts": old, "request_id": "req-sh-1", "tenant_id": "t1",
                        "session_id": "s", "step": "judged",
                        "detail": {"status": "resolved", "intent": "faq"}},
                       {"ts": old, "request_id": "req-sh-1", "tenant_id": "t1",
                        "session_id": "s", "step": "responded",
                        "detail": {"status": "resolved"}}])           # shadow
        db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
                   " created_at, billing_id) VALUES('req-mat-1','s','resolution',?, 'BE-a')"
                   , (old,))
        db.execute("INSERT INTO billable_events(request_id, session_id, event_type,"
                   " created_at, billing_id) VALUES('req-pend-1','s','resolution',?, 'BE-b')"
                   , (fresh,))
        # req-rb-1 表行已被重开回滚删除（reopen_after_sales 行删除口径）
        db.commit()
        recounted = billable_count(audit, "t1", NOW, reopen_rolled_back={"req-rb-1"})
        admitted = db.execute(
            "SELECT COUNT(*) FROM billable_events "
            "WHERE created_at<=?",
            ((NOW - datetime.timedelta(hours=24)).isoformat(timespec="seconds"),)
        ).fetchone()[0]
        assert recounted == 1 and admitted == 1 and recounted == admitted  # 误差 0
