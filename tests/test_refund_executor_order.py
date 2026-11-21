"""S3 订单级退款唯一守卫+绑定+状态回写（SEC1 T02，specs/sec1-safety-hardening
specs.md S3/design §1；审计 ROUND1/ROUND2 Must 3）。

对抗面（S12 义务；审计探针 ③=同订单二次退款 duplicate 零新 executed 行）：
- 幂等语义从 request 级扩为 **request 级 ∧ 订单级**双重：同订单已有 executed
  退款行 → 新请求 duplicate，零新写（防重复退款）；
- 成功路 orders.status 回写 refunded（执行结果可查库，不只有审计行）；
- refunds.after_sales_id 绑定售后单（chat 路缺省=executor 内建 after_sales 行，
  消 after_sales_id=None——审计 ROUND2 2.2 证据面）；显式 after_sales_id 保持
  透传绑定（既有消费者语义零改动）；
- 失败路不变（rolled_back/disputed 语义）；rolled_back 不拦后续重试（守卫只挡
  executed）；request 级幂等优先于订单级（既有语义逐字）。
全部注入 now（契约 §3）。
"""
import datetime
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from base.orders.refund_executor import execute_refund  # noqa: E402
from base.workflow.closure import ensure_schema  # noqa: E402

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)
ORDER_ID = "SO-1-001"


def _db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "t.db"))
    db.execute("CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT,"
               " status TEXT, amount_cents INTEGER, created_at TEXT,"
               " synthetic INTEGER DEFAULT 1)")
    db.execute("INSERT INTO orders(id, product_id, status, amount_cents,"
               " created_at, synthetic) VALUES('SO-1-001', 'P-1-001', '已发货',"
               " 2400, '2026-11-14T00:00:00', 1)")
    ensure_schema(db)
    return db


def test_same_order_second_refund_duplicate_zero_new_row(tmp_path):
    """S3 订单级守卫：同订单二次退款 → duplicate，零新 executed 行（探针 ③）。"""
    db = _db(tmp_path)
    r1 = execute_refund(db, "req-ord-0001", None, ORDER_ID, 2400, T0)
    assert r1["status"] == "executed"
    r2 = execute_refund(db, "req-ord-0002", None, ORDER_ID, 2400,
                        T0 + datetime.timedelta(minutes=1))
    assert r2["status"] == "duplicate"
    rows = db.execute("SELECT request_id, status FROM refunds").fetchall()
    assert len(rows) == 1 and rows[0] == ("req-ord-0001", "executed")
    db.close()


def test_request_level_idempotency_precedes_order_guard(tmp_path):
    """request 级幂等优先（既有语义逐字）：同 request 无论订单状态一律拒绝。"""
    db = _db(tmp_path)
    execute_refund(db, "req-ord-0003", None, ORDER_ID, 2400, T0)
    r2 = execute_refund(db, "req-ord-0003", None, ORDER_ID, 2400, T0)
    assert r2["status"] == "duplicate"
    assert db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 1
    db.close()


def test_rolled_back_does_not_block_retry(tmp_path):
    """守卫只挡 executed：失败回滚行（rolled_back）不拦后续重试。"""
    db = _db(tmp_path)
    r1 = execute_refund(db, "req-ord-0004", None, "SO-9-999", 2400, T0)
    assert r1["status"] == "failed"  # rolled_back + dispute 入队
    # 订单随后存在（重试语义）
    db.execute("INSERT INTO orders(id, product_id, status, amount_cents,"
               " created_at, synthetic) VALUES('SO-9-999', 'P-1-001', '已发货',"
               " 2400, '2026-11-14T00:00:00', 1)")
    db.commit()
    r2 = execute_refund(db, "req-ord-0005", None, "SO-9-999", 2400,
                        T0 + datetime.timedelta(minutes=1))
    assert r2["status"] == "executed"
    statuses = [x[0] for x in db.execute(
        "SELECT status FROM refunds ORDER BY created_at").fetchall()]
    assert statuses == ["rolled_back", "executed"]
    db.close()


def test_orders_status_written_back_on_success(tmp_path):
    """S3：成功路 orders.status 回写 refunded（执行结果查库可证）。"""
    db = _db(tmp_path)
    r = execute_refund(db, "req-ord-0006", None, ORDER_ID, 2400, T0)
    assert r["status"] == "executed"
    assert db.execute("SELECT status FROM orders WHERE id=?",
                      (ORDER_ID,)).fetchone()[0] == "refunded"
    db.close()


def test_orders_status_not_touched_on_duplicate_or_fail(tmp_path):
    """守卫拒绝/失败路零写：orders.status 不被 duplicate/失败路触碰。"""
    db = _db(tmp_path)
    execute_refund(db, "req-ord-0007", None, ORDER_ID, 2400, T0)
    assert db.execute("SELECT status FROM orders WHERE id=?",
                      (ORDER_ID,)).fetchone()[0] == "refunded"
    db.execute("UPDATE orders SET status='已发货' WHERE id=?",
               ("SO-1-002",))
    db.execute("INSERT INTO orders(id, product_id, status, amount_cents,"
               " created_at, synthetic) VALUES('SO-1-002', 'P-1-001', '已发货',"
               " 2400, '2026-11-14T00:00:00', 1)")
    db.commit()
    # duplicate 路零写
    r2 = execute_refund(db, "req-ord-0008", None, ORDER_ID, 2400, T0)
    assert r2["status"] == "duplicate"
    # 失败路零状态回写（refunds=rolled_back，orders 不动）
    r3 = execute_refund(db, "req-ord-0009", None, "SO-9-999", 2400, T0)
    assert r3["status"] == "failed"
    assert db.execute("SELECT status FROM orders WHERE id='SO-1-002'"
                      ).fetchone()[0] == "已发货"
    db.close()


def test_after_sales_binding_created_when_none(tmp_path):
    """S3：chat 路缺省（after_sales_id=None）→ executor 内建售后单行并绑定
    （消 after_sales_id=None——审计 ROUND2 2.2 证据面）。"""
    db = _db(tmp_path)
    r = execute_refund(db, "req-ord-0010", None, ORDER_ID, 2400, T0)
    assert r["status"] == "executed"
    assert r["after_sales_id"]
    row = db.execute("SELECT after_sales_id FROM refunds WHERE request_id=?",
                     ("req-ord-0010",)).fetchone()
    assert row[0] == r["after_sales_id"] and row[0] != ""
    as_row = db.execute(
        "SELECT id, session_id, order_id, state, opened_at FROM after_sales"
        " WHERE id=?", (r["after_sales_id"],)).fetchone()
    assert as_row is not None
    assert as_row[2] == ORDER_ID  # 售后单关联订单
    assert as_row[3] is None      # 未受理初始态（reducer 初始键 None 对齐）
    db.close()


def test_explicit_after_sales_id_passthrough(tmp_path):
    """显式 after_sales_id 透传绑定（既有消费者语义零改动；不重复建行）。"""
    db = _db(tmp_path)
    r = execute_refund(db, "req-ord-0011", "AS-RF-001", ORDER_ID, 2400, T0)
    assert r["status"] == "executed" and r["after_sales_id"] == "AS-RF-001"
    assert db.execute("SELECT COUNT(*) FROM after_sales").fetchone()[0] == 0
    assert db.execute("SELECT after_sales_id FROM refunds WHERE request_id=?",
                      ("req-ord-0011",)).fetchone()[0] == "AS-RF-001"
    db.close()


def test_recompute_consistency_zero_drift(tmp_path):
    """执行器写路径不触计量对账：refunds/orders/after_sales 写入后，
    billable_events 行数=重算数（误差 0 判据不受 S3 影响）。"""
    from apps.service.recompute import recompute
    audit = str(tmp_path / "audit.jsonl")
    with open(audit, "w", encoding="utf-8") as f:
        f.write('{"ts": "2026-11-14T12:00:00.000+08:00", "request_id":'
                ' "req-ord-0012", "tenant_id": "retail_demo_1",'
                ' "session_id": "s1", "step": "judged",'
                ' "detail": {"status": "resolved", "intent": "refund"}}\n')
    db = _db(tmp_path)
    db.execute("CREATE TABLE billable_events("
               " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
               " session_id TEXT, event_type TEXT, created_at TEXT)")
    db.execute("INSERT INTO billable_events(request_id, session_id,"
               " event_type, created_at) VALUES('req-ord-0012', 's1',"
               " 'resolution', '2026-11-14T12:00:00')")
    db.commit()
    execute_refund(db, "req-ord-0012", None, ORDER_ID, 2400, T0,
                   audit_path=audit)
    n_rows = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
    assert recompute(audit, "retail_demo_1") == n_rows  # 误差 0 保持
    db.close()
