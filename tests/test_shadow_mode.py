"""T05 影子开关+chat 标注测试（TDD：先写先红；specs/m4-batch specs.md S3/design §3；
tasks T05）。

授权链=specs/m4-batch tasks T05（C04 强制消费项：FR-B10 影子模式，B-S12 前置）。
口径：
- tenant_config 只增列 shadow_mode INTEGER DEFAULT 0 + shadow_threshold REAL
  DEFAULT 0.8（幂等迁移）；
- chat 链 shadow_mode=1：响应体 "shadow": true、answer 前缀"影子建议（不对外发送，
  合成演示数据）"、零计量（无 metered 审计行/零 billable_events 写入）、零副作用
  （退款执行器跳过=零 refunds 写入；dry-run 只建议不执行）；
- 缺省 0=既有行为逐字（响应无 shadow 键/billable 照旧/审计照旧——eval 60 条不受
  影响，run_eval 零回归佐证）；
- 影子 resolved 审计形状=received→judged→responded（responded 不计量既有 step，
  detail={"status":...} 形状零改动，契约 §6 不新增 step）。
"""
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLATFORM_DB = os.path.join(REPO, "data", "tenants", "platform.db")
TENANT1_DB = os.path.join(REPO, "data", "tenants", "retail_demo_1.db")
AUDIT = os.path.join(REPO, "logs", "audit.jsonl")
SHADOW_PREFIX = "影子建议（不对外发送，合成演示数据）"


def _set_shadow(tenant, mode):
    from base.workflow.shadow import ensure_shadow_columns
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        ensure_shadow_columns(conn)
        conn.execute("UPDATE tenant_config SET shadow_mode=? WHERE tenant_id=?",
                     (mode, tenant))
        conn.commit()
    finally:
        conn.close()


def _audit_rows(rid):
    rows = []
    if os.path.exists(AUDIT):
        with open(AUDIT, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    row = json.loads(line)
                    if row.get("request_id") == rid:
                        rows.append(row)
    return rows


def test_shadow_columns_migration_idempotent_defaults():
    """只增列幂等：两列齐全、既有行默认 0/0.8、重复调用零副作用。"""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE tenant_config(tenant_id TEXT PRIMARY KEY,"
                 " gateway_mode TEXT)")
    conn.execute("INSERT INTO tenant_config(tenant_id, gateway_mode)"
                 " VALUES('t1', 'rule_stand_in')")
    from base.workflow.shadow import ensure_shadow_columns
    ensure_shadow_columns(conn)
    ensure_shadow_columns(conn)  # 幂等
    cols = {r[1] for r in conn.execute("PRAGMA table_info(tenant_config)")}
    assert {"shadow_mode", "shadow_threshold"} <= cols
    row = conn.execute("SELECT shadow_mode, shadow_threshold FROM tenant_config"
                       " WHERE tenant_id='t1'").fetchone()
    assert row == (0, 0.8)  # 缺省 0=既有行为逐字


def test_shadow_chat_annotation_and_zero_metering():
    """shadow_mode=1：响应 shadow=true+前缀+billable=false+零计量+零退款副作用。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    _set_shadow("retail_demo_1", 1)
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "resolved"
        assert body.get("shadow") is True
        assert body["answer"].startswith(SHADOW_PREFIX)
        assert body["billable"] is False
        rows = _audit_rows(body["request_id"])
        assert [r["step"] for r in rows] == ["received", "judged", "responded"]
        assert not any(r["step"] == "metered" for r in rows)
        assert not any(r["step"] == "refund" for r in rows)  # 零退款事件（零副作用）
        db = sqlite3.connect(TENANT1_DB)
        try:
            from base.workflow.closure import ensure_schema as _ens
            _ens(db)
            n_events = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
            n_refunds = db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0]
        finally:
            db.close()
        assert n_events == 0 and n_refunds == 0  # 零计量+执行器跳过
    finally:
        stop_server(proc)


def test_shadow_escalated_also_annotated():
    """影子模式 escalated：shadow=true+前缀+responded（不计量天然成立）。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    _set_shadow("retail_demo_1", 1)
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要投诉"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "escalated"
        assert body.get("shadow") is True
        assert body["answer"].startswith(SHADOW_PREFIX)
        assert body["billable"] is False
        rows = _audit_rows(body["request_id"])
        assert [r["step"] for r in rows] == ["received", "judged", "responded"]
    finally:
        stop_server(proc)


def test_default_shadow_off_zero_change():
    """缺省 0=既有行为逐字：响应无 shadow 键、billable=true、审计 3 行含 metered。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "resolved"
        assert "shadow" not in body  # 响应形状零改动（无 shadow 键）
        assert body["billable"] is True
        assert not body["answer"].startswith(SHADOW_PREFIX)
        rows = _audit_rows(body["request_id"])
        assert [r["step"] for r in rows] == ["received", "judged", "refund",
                                             "metered"]  # D9 退款路径照旧
        db = sqlite3.connect(TENANT1_DB)
        try:
            n_events = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
        finally:
            db.close()
        assert n_events == 1  # 计量照旧
    finally:
        stop_server(proc)
