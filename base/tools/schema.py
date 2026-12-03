"""工具链本地沙库 DDL 与种子（真实 SQLite 写，不做外部 API 伪调用）。

所有新表都挂在 per-tenant DB；ensure_tool_schema 幂等。
种子只填沙库基线数据：物流轨迹与 E 卡余额，便于只读工具返回可核验事实。
"""
from __future__ import annotations

import hashlib
import json

from base import clock
from base.workflow.closure import iso

DDL = """
CREATE TABLE IF NOT EXISTS tool_call_log(
  id TEXT PRIMARY KEY,
  request_id TEXT,
  tenant_id TEXT,
  session_id TEXT,
  tool TEXT,
  idempotency_key TEXT UNIQUE,
  args_hash TEXT,
  result_json TEXT,
  status TEXT,
  created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_tool_call_log_request ON tool_call_log(request_id);
CREATE INDEX IF NOT EXISTS idx_tool_call_log_idem ON tool_call_log(idempotency_key);

CREATE TABLE IF NOT EXISTS logistics_shipments(
  order_id TEXT PRIMARY KEY,
  tracking_no TEXT,
  carrier TEXT,
  status TEXT,
  eta TEXT,
  actual_delivery TEXT,
  events_json TEXT,
  synthetic INTEGER
);

CREATE TABLE IF NOT EXISTS ecards(
  card_id TEXT PRIMARY KEY,
  owner_ref TEXT,
  balance_cents INTEGER,
  synthetic INTEGER
);

CREATE TABLE IF NOT EXISTS change_requests(
  id TEXT PRIMARY KEY,
  request_id TEXT,
  session_id TEXT,
  kind TEXT,
  order_id TEXT,
  payload_json TEXT,
  status TEXT,
  created_at TEXT,
  synthetic INTEGER
);
CREATE INDEX IF NOT EXISTS idx_change_requests_request ON change_requests(request_id);
CREATE INDEX IF NOT EXISTS idx_change_requests_order ON change_requests(order_id);

CREATE TABLE IF NOT EXISTS service_tickets(
  id TEXT PRIMARY KEY,
  session_id TEXT,
  order_id TEXT,
  service_type TEXT,
  status TEXT,
  scheduled_at TEXT,
  created_at TEXT,
  synthetic INTEGER
);

CREATE TABLE IF NOT EXISTS complaints(
  id TEXT PRIMARY KEY,
  session_id TEXT,
  order_id TEXT,
  severity TEXT,
  summary TEXT,
  status TEXT,
  created_at TEXT,
  synthetic INTEGER
);

CREATE TABLE IF NOT EXISTS cashback_registrations(
  id TEXT PRIMARY KEY,
  session_id TEXT,
  order_id TEXT,
  channel TEXT,
  status TEXT,
  created_at TEXT,
  synthetic INTEGER
);

CREATE TABLE IF NOT EXISTS account_requests(
  id TEXT PRIMARY KEY,
  session_id TEXT,
  action TEXT,
  status TEXT,
  created_at TEXT,
  synthetic INTEGER
);
"""


def _has_table(db, name: str) -> bool:
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def _seed_logistics(db) -> None:
    """按现有订单造可核验的本地物流轨迹；不接承运商 API。

    并发契约：多 worker 首请求可能同时走到 seed；插入用 INSERT OR IGNORE——
    后到者若已 seed 则主键冲突直接跳过，绝不撞 UNIQUE 抛 500。
    """
    if not _has_table(db, "orders"):
        return
    if db.execute("SELECT COUNT(*) FROM logistics_shipments").fetchone()[0]:
        return
    now = clock.now()
    carriers = ["京东快递", "顺丰速运", "中通快递"]
    statuses = ["已揽收", "运输中", "派送中", "已签收"]
    rows = db.execute("SELECT id FROM orders ORDER BY id LIMIT 50").fetchall()
    for i, (order_id,) in enumerate(rows):
        digest = hashlib.sha256(order_id.encode("utf-8")).hexdigest()
        tracking = "SF" + digest[:12].upper()
        status = statuses[i % len(statuses)]
        events = [
            {"time": iso(now), "status": "已创建", "location": "本地沙库",
             "desc": "订单物流档案已登记"},
            {"time": iso(now), "status": status, "location": "本地沙库",
             "desc": f"模拟轨迹：{status}（非承运商实时数据）"},
        ]
        db.execute(
            "INSERT OR IGNORE INTO logistics_shipments"
            "(order_id, tracking_no, carrier, status,"
            " eta, actual_delivery, events_json, synthetic) VALUES(?,?,?,?,?,?,?,1)",
            (order_id, tracking, carriers[i % len(carriers)], status,
             iso(now), iso(now) if status == "已签收" else None,
             json.dumps(events, ensure_ascii=False)))
    db.commit()


def _seed_ecards(db) -> None:
    """按沙库订单号派生 E 卡样例；余额为本地事实，不伪装真实支付账户。

    与 _seed_logistics 同：INSERT OR IGNORE 保证多 worker 并发 seed 幂等。
    """
    if not _has_table(db, "orders"):
        return
    if db.execute("SELECT COUNT(*) FROM ecards").fetchone()[0]:
        return
    rows = db.execute("SELECT id FROM orders ORDER BY id LIMIT 5").fetchall()
    for i, (order_id,) in enumerate(rows):
        card_id = "ECARD-" + hashlib.sha256(order_id.encode()).hexdigest()[:10].upper()
        db.execute("INSERT OR IGNORE INTO ecards(card_id, owner_ref, balance_cents, synthetic)"
                   " VALUES(?,?,?,1)",
                   (card_id, order_id, 5000 + i * 1000))
    db.commit()


def ensure_tool_schema(db) -> None:
    """幂等建表 + 沙库种子。"""
    db.executescript(DDL)
    _seed_logistics(db)
    _seed_ecards(db)
