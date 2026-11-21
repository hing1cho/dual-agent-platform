"""B-S8 T03 自动退款执行器测试（≤100 元，五路，specs.md S3 / design §2）。

五路：①成功（≤10000 分且订单存在→executed）②失败回滚（订单缺失=约束冲突测试
构造→refunds 行 rolled_back）③disputed 入队（失败 disputes 表入队；已执行退款
可 open_dispute 置 disputed）④幂等拒绝（同 request 重复请求防刷）⑤超限
（>10000 分 100% 转人工，零写操作）。审计 step=refund（design §2 形状登记：
{"order_id","amount_cents","status"}，契约 §6 新 step=加 step）。
全部走注入 now（契约 §3）。
"""
import datetime
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.orders.refund_executor import (  # noqa: E402
    REFUND_AUTO_LIMIT_CENTS,
    execute_refund,
    open_dispute,
)
from base.workflow.closure import ensure_schema  # noqa: E402

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）
ORDER_ID = "SO-1-001"


def _db(tmp_path):
    """临时租户库：orders 表（切片 1 形状）+ design §1 四表。"""
    db = sqlite3.connect(str(tmp_path / "t.db"))
    db.execute("CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT,"
               " status TEXT, amount_cents INTEGER, created_at TEXT,"
               " synthetic INTEGER DEFAULT 1)")
    db.execute("INSERT INTO orders(id, product_id, status, amount_cents,"
               " created_at, synthetic) VALUES('SO-1-001', 'P-1-001', '已发货',"
               " 8990, '2026-11-14T00:00:00', 1)")
    ensure_schema(db)
    return db


def _audit_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def test_refund_limit_constant_is_100_yuan():
    """阈值常量=10000 分（100 元，契约 §4 整数分）。"""
    assert REFUND_AUTO_LIMIT_CENTS == 10000


def test_road1_success_within_limit(tmp_path):
    """①成功：≤10000 分且订单存在 → refunds 行 executed + 成功结果 + 审计。"""
    db = _db(tmp_path)
    audit = str(tmp_path / "audit.jsonl")
    r = execute_refund(db, "req-rf-0001", "AS-RF-001", ORDER_ID, 5000, T0,
                       audit_path=audit)
    assert r["status"] == "executed"
    row = db.execute("SELECT request_id, after_sales_id, amount_cents, status"
                     " FROM refunds").fetchone()
    assert row == ("req-rf-0001", "AS-RF-001", 5000, "executed")
    refund_rows = [x for x in _audit_rows(audit) if x["step"] == "refund"]
    assert len(refund_rows) == 1
    # SEC1 S10/变更单④：detail 加 after_sales_id（与 S3 绑定同源）+tenant_id 行级
    assert refund_rows[0]["detail"] == {"order_id": ORDER_ID,
                                        "amount_cents": 5000,
                                        "status": "executed",
                                        "after_sales_id": "AS-RF-001"}
    assert refund_rows[0]["tenant_id"] is None  # 直调缺省=不可证（调用点补传另测）
    db.close()


def test_road1_boundary_exactly_limit_executes(tmp_path):
    """边界：金额=10000 分（≤10000 含等于）仍执行。"""
    db = _db(tmp_path)
    r = execute_refund(db, "req-rf-0002", "AS-RF-001", ORDER_ID,
                       REFUND_AUTO_LIMIT_CENTS, T0)
    assert r["status"] == "executed"
    db.close()


def test_road2_failure_rolls_back(tmp_path):
    """②失败回滚：订单缺失（约束冲突，测试构造）→ refunds 行 rolled_back，
    不产生 executed 行。"""
    db = _db(tmp_path)
    audit = str(tmp_path / "audit.jsonl")
    r = execute_refund(db, "req-rf-0003", "AS-RF-001", "SO-9-999", 5000, T0,
                       audit_path=audit)
    assert r["status"] == "failed"
    statuses = [x[0] for x in db.execute("SELECT status FROM refunds").fetchall()]
    assert statuses == ["rolled_back"]
    refund_rows = [x for x in _audit_rows(audit) if x["step"] == "refund"]
    assert refund_rows[0]["detail"]["status"] == "rolled_back"
    db.close()


def test_road3_failure_queues_dispute(tmp_path):
    """③disputed 入队：失败路径 disputes 表入队（reason 可回溯）。"""
    db = _db(tmp_path)
    r = execute_refund(db, "req-rf-0004", "AS-RF-001", "SO-9-999", 5000, T0)
    assert r["status"] == "failed" and r["dispute_id"]
    d = db.execute("SELECT request_id, reason FROM disputes WHERE id=?",
                   (r["dispute_id"],)).fetchone()
    assert d[0] == "req-rf-0004" and d[1]
    db.close()


def test_road3b_executed_refund_can_be_disputed(tmp_path):
    """③b 已执行退款争议：open_dispute → refunds.status=disputed + disputes 入队。"""
    db = _db(tmp_path)
    r = execute_refund(db, "req-rf-0005", "AS-RF-001", ORDER_ID, 5000, T0)
    assert r["status"] == "executed"
    r2 = open_dispute(db, "req-rf-0005", "用户争议金额", T0)
    assert r2["status"] == "disputed" and r2["dispute_id"]
    assert db.execute("SELECT status FROM refunds WHERE request_id=?",
                      ("req-rf-0005",)).fetchone()[0] == "disputed"
    d = db.execute("SELECT request_id, reason FROM disputes").fetchone()
    assert d == ("req-rf-0005", "用户争议金额")
    db.close()


def test_road4_idempotent_duplicate_rejected(tmp_path):
    """④幂等拒绝：同 request 已执行 → 重复请求拒绝，不产生第二行（防刷）。"""
    db = _db(tmp_path)
    execute_refund(db, "req-rf-0006", "AS-RF-001", ORDER_ID, 5000, T0)
    r2 = execute_refund(db, "req-rf-0006", "AS-RF-001", ORDER_ID, 5000,
                        T0 + datetime.timedelta(minutes=1))
    assert r2["status"] == "duplicate"
    assert db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 1
    db.close()


def test_road5_over_limit_never_executes(tmp_path):
    """⑤超限：>10000 分 100% 转人工——不进执行器写路径，零表写入、零审计。"""
    db = _db(tmp_path)
    audit = str(tmp_path / "audit.jsonl")
    r = execute_refund(db, "req-rf-0007", "AS-RF-001", ORDER_ID,
                       REFUND_AUTO_LIMIT_CENTS + 1, T0, audit_path=audit)
    assert r["status"] == "over_limit"
    assert db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM disputes").fetchone()[0] == 0
    assert _audit_rows(audit) == []
    db.close()
