"""T2 escalation_reason 审计 detail 字段测试（M3 补充任务包，specs/m3-supplement specs.md S2）。

口径=specs/m3-supplement design §2：judged detail（status=escalated）增
escalation_reason ∈ {拦截词, 超权限, 低置信, 客户主动}（判定链既有信号映射；
无法归类=「客户主动」缺省+warn 日志，不许空值）；映射函数放 base/dialogue/router.py
同侧（只增映射函数不碰既有判定）；写入点=audit log 组装处（main.py）。

四类可达性（如实边界）：
- 客户主动（escalation 词命中）/拦截词（block 词命中）：runtime HTTP 可达；
- 超权限（退款金额>自动上限=权限上限，D9 接线预判在 judged 落盘前）：runtime HTTP 可达；
- 低置信（低置信兜底终态=pack fallback_status=escalated 时 fallback 命中）：映射函数/
  组装函数级可达——当前两个场景包 fallback_status 均为 unresolved，runtime 不触发
  （机制就绪≠当前包配置触发，诚实边界，见 RETURN）。
契约 §6 加字段登记（schema 演进只许加字段，合规）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state, start_server,
    stop_server,
)

import apps.service.routers.chat as chat_mod  # noqa: E402
from base.dialogue.router import ESCALATION_REASONS, escalation_reason  # noqa: E402

TENANT1_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")


def judged_row(rid):
    rows = [r for r in audit_rows() if r["request_id"] == rid and r["step"] == "judged"]
    assert len(rows) == 1
    return rows[0]


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


# ---------- 映射函数四类（base/dialogue/router.py，只增函数） ----------

def test_reason_enum_four_categories():
    """枚举域=四类（C04 登记口径）。"""
    assert ESCALATION_REASONS == ("拦截词", "超权限", "低置信", "客户主动")


def test_map_escalation_hit_customer_initiated():
    result = {"status": "escalated", "intent": None,
              "hits": [{"layer": "escalation", "hit": True, "keyword": "投诉",
                        "intent": None}]}
    assert escalation_reason(result) == "客户主动"


def test_map_block_hit_intercept():
    result = {"status": "escalated", "intent": None,
              "hits": [{"layer": "escalation", "hit": False, "keyword": None,
                        "intent": None},
                       {"layer": "block", "hit": True, "keyword": "拆封",
                        "intent": None}]}
    assert escalation_reason(result) == "拦截词"


def test_map_fallback_hit_low_confidence():
    """低置信兜底：fallback 命中且终态=escalated（pack fallback_status=escalated 时）。"""
    result = {"status": "escalated", "intent": None,
              "hits": [{"layer": "escalation", "hit": False, "keyword": None,
                        "intent": None},
                       {"layer": "block", "hit": False, "keyword": None,
                        "intent": None},
                       {"layer": "intent", "hit": False, "keyword": None,
                        "intent": None},
                       {"layer": "fallback", "hit": True, "keyword": None,
                        "intent": None}]}
    assert escalation_reason(result) == "低置信"


def test_map_unclassifiable_returns_none():
    """无法归类（intent 命中/空 hits）→ None（由组装层缺省+warn，不许空值）。"""
    assert escalation_reason({"status": "resolved", "intent": "refund",
                              "hits": [{"layer": "intent", "hit": True,
                                        "keyword": "退款", "intent": "refund"}]}) is None
    assert escalation_reason({"status": "escalated", "intent": None, "hits": []}) is None


# ---------- 组装层（main.py judged detail 组装点）：四类入 detail+缺省+warn ----------

def test_assemble_detail_four_categories_into_judged_detail():
    pack = {"fallback_status": "unresolved"}
    d1 = chat_mod._judged_audit_detail(
        "escalated", None,
        {"status": "escalated", "intent": None,
         "hits": [{"layer": "escalation", "hit": True, "keyword": "投诉",
                   "intent": None}]})
    assert d1["escalation_reason"] == "客户主动"
    d2 = chat_mod._judged_audit_detail(
        "escalated", None,
        {"status": "escalated", "intent": None,
         "hits": [{"layer": "block", "hit": True, "keyword": "拆封",
                   "intent": None}]})
    assert d2["escalation_reason"] == "拦截词"
    d3 = chat_mod._judged_audit_detail(
        "escalated", None,
        {"status": "escalated", "intent": None, "hits": []},
        forced_reason="超权限")
    assert d3["escalation_reason"] == "超权限"
    d4 = chat_mod._judged_audit_detail(
        "escalated", None,
        {"status": "escalated", "intent": None,
         "hits": [{"layer": "fallback", "hit": True, "keyword": None,
                   "intent": None}]})
    assert d4["escalation_reason"] == "低置信"
    # 非 escalated 判定不携带该字段（judged 形状加字段=条件字段）
    d5 = chat_mod._judged_audit_detail(
        "resolved", "refund",
        {"status": "resolved", "intent": "refund",
         "hits": [{"layer": "intent", "hit": True, "keyword": "退款",
                   "intent": "refund"}]})
    assert "escalation_reason" not in d5
    _ = pack


def test_assemble_default_customer_initiated_with_warn(capsys):
    """无法归类 → 缺省「客户主动」+warn 日志（stderr），不许空值。"""
    d = chat_mod._judged_audit_detail(
        "escalated", None, {"status": "escalated", "intent": None, "hits": []})
    assert d["escalation_reason"] == "客户主动"
    err = capsys.readouterr().err
    assert "warn" in err and "客户主动" in err


# ---------- runtime（HTTP）：三类可达路径亲测入 judged detail ----------

def test_runtime_escalation_keyword_customer_initiated(fresh):
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要投诉"})
    assert st == 200 and jbody(raw)["status"] == "escalated"
    row = judged_row(jbody(raw)["request_id"])
    assert row["detail"]["status"] == "escalated"
    assert row["detail"]["escalation_reason"] == "客户主动"


def test_runtime_block_keyword_intercept(fresh):
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退这个已拆封的商品"})
    assert st == 200 and jbody(raw)["status"] == "escalated"
    row = judged_row(jbody(raw)["request_id"])
    assert row["detail"]["status"] == "escalated"
    assert row["detail"]["escalation_reason"] == "拦截词"


def test_runtime_refund_over_limit_over_permission(fresh):
    """超权限：金额>自动上限（权限上限）→ judged=escalated+超权限（D9 预判在
    judged 落盘前）；零 refund 事件（契约 §6：不进执行器）。"""
    db = sqlite3.connect(TENANT1_DB)
    try:
        db.execute("UPDATE orders SET amount_cents=99999 WHERE id='SO-1-001'")
        db.commit()
    finally:
        db.close()
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    # SEC1 S2 口径：超权限预判走点名订单（未点名=守卫 order_not_specified 路径）
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    assert st == 200 and jbody(raw)["status"] == "escalated"
    body = jbody(raw)
    row = judged_row(body["request_id"])
    assert row["detail"]["status"] == "escalated"
    assert row["detail"]["escalation_reason"] == "超权限"
    arows = [r for r in audit_rows() if r["request_id"] == body["request_id"]]
    assert [r["step"] for r in arows] == ["received", "judged", "responded"]


def test_runtime_resolved_judged_has_no_reason_field(fresh):
    """resolved 判定 judged detail 不含 escalation_reason（条件字段）。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "快递到哪了"})
    assert st == 200 and jbody(raw)["status"] == "resolved"
    row = judged_row(jbody(raw)["request_id"])
    assert "escalation_reason" not in row["detail"]


# ---------- 契约常量登记（schema 演进=加字段） ----------

def test_contract_judged_conditional_field_registered():
    from tests.contract import base_schema
    assert "escalation_reason" in base_schema.JUDGED_CONDITIONAL_FIELDS
