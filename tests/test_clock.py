"""T11 端到端可替换时钟测试（TDD：先写先红；specs/m4-batch design §10；tasks T11；
D2=A 用户拍板 2026-11-17）。

授权链=specs/m4-batch tasks T11+proposal 决策点 D2=A（超出计划会话推荐的用户裁量，
逐字留痕=proposal 决策点表）。口径：
- base/clock.py=唯一取钟点：env CLOCK_SOURCE（缺省 real；=fixed 读 CLOCK_FIXED_TS
  ISO 字符串，解析失败=启动即错 fail closed；非法值 fail closed）；
- 装配层收拢：main.py 全部 datetime.now() 调用点改调 clock.now()（_now_ts/会话与
  消息时间戳/reopen/approve/退款接线/对账单端点/计量注入）；业务层既有注入参数
  零改动（reducer/执行器/交接单不变）；
- grep 口径=四业务目录（workflow/orders/eval/billing）零 datetime.now 维持；
  base/clock.py=时钟源边界（不在 grep 目录内，地位同装配层豁免但集中单点）；
- 测试价值：固定钟端到端可复现（reopen 24h 窗/对账 24h 窗跨真实日期边界）；
  缺省 real=既有行为逐字（run_eval/验收零回归佐证）。
"""
import datetime
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TENANT1_DB = os.path.join(REPO, "data", "tenants", "retail_demo_1.db")
AUDIT = os.path.join(REPO, "logs", "audit.jsonl")
FIXED_NOW = datetime.datetime(2026, 11, 20, 12, 0, 0)  # 固定钟（晚于真实日期）


# ============ 单元：时钟源三形态 ============

def test_real_default_when_env_unset(monkeypatch):
    monkeypatch.delenv("CLOCK_SOURCE", raising=False)
    monkeypatch.delenv("CLOCK_FIXED_TS", raising=False)
    from base import clock
    got = clock.now()
    delta = abs((got - datetime.datetime.now()).total_seconds())
    assert delta < 5, "缺省 real=系统钟"


def test_fixed_source_returns_injected(monkeypatch):
    monkeypatch.setenv("CLOCK_SOURCE", "fixed")
    monkeypatch.setenv("CLOCK_FIXED_TS", FIXED_NOW.isoformat(timespec="seconds"))
    from base import clock
    assert clock.now() == FIXED_NOW


def test_fixed_parse_failure_fails_closed(monkeypatch):
    monkeypatch.setenv("CLOCK_SOURCE", "fixed")
    monkeypatch.setenv("CLOCK_FIXED_TS", "not-a-timestamp")
    from base import clock
    with pytest.raises(RuntimeError):
        clock.now()


def test_invalid_source_fails_closed(monkeypatch):
    monkeypatch.setenv("CLOCK_SOURCE", "bogus")
    from base import clock
    with pytest.raises(RuntimeError):
        clock.now()


# ============ 端到端：固定钟跨真实日期边界（reopen 24h 窗+对账 24h 窗） ============

def _seed_scenario(db_path, audit_path):
    """种子：两工单（1h 前/25h 前办结）+两条计量（36h 前/16h 前）+审计对。"""
    from base.workflow.closure import ensure_schema as _ens, create_after_sales, \
        apply_event
    db = sqlite3.connect(db_path)
    try:
        _ens(db)
        for as_id, hours_ago in (("AS-CLK-IN", 1), ("AS-CLK-OUT", 25)):
            closed_at = FIXED_NOW - datetime.timedelta(hours=hours_ago)
            create_after_sales(db, as_id, f"sess-{as_id.lower()}", "SO-1-001",
                               opened_at=(closed_at - datetime.timedelta(hours=1))
                               .isoformat(timespec="seconds"))
            for ev, ts in (("accept", closed_at - datetime.timedelta(hours=1)),
                           ("verify", closed_at - datetime.timedelta(minutes=50)),
                           ("process", closed_at - datetime.timedelta(minutes=40)),
                           ("close", closed_at)):
                apply_event(db, as_id, ev, ts)
        from base.billing.meter import ensure_schema as _mens
        _mens(db)
        for rid, created in (("req-clk-mat", FIXED_NOW - datetime.timedelta(hours=36)),
                             ("req-clk-pend", FIXED_NOW - datetime.timedelta(hours=16))):
            db.execute("INSERT INTO billable_events(request_id, session_id,"
                       " event_type, created_at, billing_id)"
                       " VALUES(?, 'sess-clk', 'resolution', ?, ?)",
                       (rid, created.isoformat(timespec="seconds"), f"BE-{rid[-6:]}"))
        db.commit()
    finally:
        db.close()
    with open(audit_path, "w", encoding="utf-8") as f:
        for rid, created in (("req-clk-mat", FIXED_NOW - datetime.timedelta(hours=36)),
                             ("req-clk-pend", FIXED_NOW - datetime.timedelta(hours=16))):
            for step, detail in (("judged", {"status": "resolved", "intent": "refund"}),
                                 ("metered", {"event_type": "resolution"})):
                f.write(json.dumps({"ts": created.isoformat(timespec="seconds"),
                                    "request_id": rid, "tenant_id": "retail_demo_1",
                                    "session_id": "sess-clk", "step": step,
                                    "detail": detail}, ensure_ascii=False) + "\n")


def test_fixed_clock_end_to_end_reopen_and_statement(monkeypatch):
    """固定钟端到端（服务进程 env 注入）：reopen 24h 窗=注入钟判定（1h→200/25h→422，
    种子日期 2026-11-19/18 与真实日期无关）；对账单 24h 认账窗=注入钟判定
    （36h→billable、16h→pending_24h），全程可复现。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    from base.workflow.closure import ensure_schema as _ens
    reset_state()
    _seed_scenario(TENANT1_DB, AUDIT)
    monkeypatch.setenv("CLOCK_SOURCE", "fixed")
    monkeypatch.setenv("CLOCK_FIXED_TS", FIXED_NOW.isoformat(timespec="seconds"))
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        # reopen：注入钟 FIXED_NOW 判定窗——1h 前办结→窗内 200；25h 前→422
        st, raw = post(BASE, "/api/after_sales/AS-CLK-IN/reopen", token=token)
        assert st == 200 and jbody(raw)["state"] == "reopened"
        st2, raw2 = post(BASE, "/api/after_sales/AS-CLK-OUT/reopen", token=token)
        assert st2 == 422  # 超窗（注入钟判定，与真实日期无关）
        # 对账单：24h 认账窗=注入钟判定（2026-11 月度）
        import urllib.request
        req = urllib.request.Request(
            BASE + "/api/billing/statement?month=2026-11",
            headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=5) as r:
            text = r.read().decode()
        assert "req-clk-mat" in text and "billable" in text
        assert "req-clk-pend" in text and "pending_24h" in text
        assert "billable,1" in text and "pending_24h,1" in text
    finally:
        stop_server(proc)
    monkeypatch.delenv("CLOCK_SOURCE", raising=False)
    monkeypatch.delenv("CLOCK_FIXED_TS", raising=False)


def test_default_real_end_to_end_message_ts_near_real(monkeypatch):
    """缺省 real 逐字：chat 消息 created_at≈真实时刻（装配层已收拢 clock.now）。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    monkeypatch.delenv("CLOCK_SOURCE", raising=False)
    monkeypatch.delenv("CLOCK_FIXED_TS", raising=False)
    reset_state()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款"})
        assert st == 200
        sid = jbody(raw)["session_id"]
        db = sqlite3.connect(TENANT1_DB)
        try:
            row = db.execute("SELECT created_at FROM messages WHERE session_id=?"
                             " ORDER BY id DESC LIMIT 1", (sid,)).fetchone()
        finally:
            db.close()
        got = datetime.datetime.fromisoformat(row[0])
        delta = abs((got - datetime.datetime.now()).total_seconds())
        assert delta < 600, f"real 模式消息时刻应≈真实钟: {row[0]}"
    finally:
        stop_server(proc)


def test_assembly_layer_zero_datetime_now():
    """装配层收拢断言：apps/service/main.py 零 datetime.now（全部改调 clock.now）；
    base/clock.py=唯一时钟源边界（不在业务 grep 目录）。"""
    main_py = open(os.path.join(REPO, "apps", "service", "main.py"),
                   encoding="utf-8").read()
    assert "datetime.now" not in main_py, "装配层仍有系统取时调用点未收拢"
    clock_py = open(os.path.join(REPO, "base", "clock.py"), encoding="utf-8").read()
    assert "def now(" in clock_py and "CLOCK_SOURCE" in clock_py
