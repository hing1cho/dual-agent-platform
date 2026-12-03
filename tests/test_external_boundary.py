"""外部动作边界单测：未配置不伪执行、分类转人工、话术明确。"""
from __future__ import annotations

from base.tools.external import (
    EXTERNAL_ACTIONS, boundary_text, can_execute, execute_external, register_adapter,
)
from base.tools.orchestrator import handle_question
from base.tools.taxonomy import classify_text
from base.tools.schema import ensure_tool_schema
import sqlite3
import datetime
import os


def test_external_actions_not_configured_by_default():
    for action in EXTERNAL_ACTIONS:
        assert can_execute(action) is False
        r = execute_external(action, {})
        assert r.status == "not_configured"
        assert r.executed is False and r.can_execute is False
        assert "不支持代办" in r.detail


def test_boundary_text_explicit():
    t = boundary_text("carrier_feedback")
    assert "不支持自动代办" in t and "承运商" in t and "转人工" in t


def test_adapter_injection_executes(monkeypatch):
    from base.tools import external

    class OkAdapter(external.ExternalAdapter):
        name = "test"
        def execute(self, args):
            return True, "已真实调用测试适配器"

    monkeypatch.setitem(external._ADAPTERS, "sms_notify", OkAdapter())
    r = external.execute_external("sms_notify", {})
    assert r.status == "executed" and r.executed is True
    assert "已真实调用" in r.detail


def test_external_question_routes_to_handoff(tmp_path):
    db = sqlite3.connect(tmp_path / "ext.db")
    ensure_tool_schema(db)
    paths = dict(
        audit_path=str(tmp_path / "a.jsonl"),
        trace_path=str(tmp_path / "t.jsonl"),
        state_path=str(tmp_path / "s.state"),
    )
    assert classify_text("帮我向邮政反馈一下这个包裹") == "external_action"
    out = handle_question(db, "帮我向邮政反馈一下这个包裹",
                          request_id="req-ext", tenant_id="retail_demo_1",
                          now=datetime.datetime(2026, 12, 2, 20, 0), **paths)
    assert [s["tool"] for s in out["steps"]] == ["create_handoff"]
    assert db.execute("SELECT COUNT(*) FROM handoffs").fetchone()[0] == 1
    assert "不支持自动代办" in out["answer"]
    assert "未执行任何外部动作" in out["answer"]
