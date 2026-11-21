"""S1/S2 退款执行守卫+订单解析口径对抗测试（SEC1 T01，specs/sec1-safety-hardening
specs.md S1/S2/design §1；审计探针=验收命令，EVIDENCE.md 2.2 同款）。

对抗面（S12 义务，逐 ID 清单=EXECUTION-NOTES §1.5）：
- 否定/疑问/无关词含"退"→**零退款写路径**（refunds/orders 零新写）+审计恰 3 行
  received→judged→responded（无 refund 无 metered）+judged.detail.intent=refund
  （判定主干零触碰：guard=judged 落盘后、执行器前，编排层消费判定结果）；
- 点名订单 SO-1-005 → 退 SO-1-005（非首单；答案/审计 refund 行指向解析订单）；
- 未点名/不存在/跨租户形态/不可退状态 → 转人工话术（存在性不泄漏）+零写路径；
- pack refund_guard 词表加载（词进包、机制进控制面，solutions/0003）；
- machining pack（无 refund_guard 键、无 refund intent）guard 零影响。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.packs.loader import load_pack as base_load_pack  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state, start_server,
    stop_server,
)

PACK_PATH = os.path.join(REPO_ROOT, "apps", "service", "packs",
                         "retail_aftersales.json")
MACHINING_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs",
                              "machining_query.json")
TENANT1_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")

GUARD_ANSWER = "该请求需人工核对订单信息（合成演示数据），已转人工处理。"


def _pack():
    from apps.service.judge import load_pack
    return load_pack(PACK_PATH)


def _rows_for(rid):
    return [r for r in audit_rows() if r.get("request_id") == rid]


def _steps(rid):
    return [r["step"] for r in _rows_for(rid)]


def _tenant_counts():
    db = sqlite3.connect(TENANT1_DB)
    try:
        from base.workflow.closure import ensure_schema
        ensure_schema(db)
        n_refunds = db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0]
        n_orders = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        s1 = db.execute("SELECT status FROM orders WHERE id='SO-1-001'").fetchone()
        return n_refunds, n_orders, s1[0]
    finally:
        db.close()


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


# ============ 单元层：pack 词表加载 + 纯函数 ============


def test_retail_pack_has_refund_guard_slots():
    """词进包（0003）：retail pack 增 refund_guard 词表+refund_guard_answer 话术。"""
    pack = _pack()
    assert isinstance(pack.get("refund_guard"), list) and pack["refund_guard"]
    assert all(isinstance(k, str) and k for k in pack["refund_guard"])
    assert isinstance(pack.get("refund_guard_answer"), str) \
        and pack["refund_guard_answer"].strip()
    assert "合成演示数据" in pack["refund_guard_answer"]  # 铁律 1


def test_refund_guard_negation_rejects():
    from apps.service.refund_guard import refund_guard
    g = refund_guard("我不要退款", _pack())
    assert g["ok"] is False and g["reason"] == "refund_guard_hit"
    assert g["keyword"]


def test_refund_guard_question_rejects():
    from apps.service.refund_guard import refund_guard
    g = refund_guard("能退吗？", _pack())
    assert g["ok"] is False and g["reason"] == "refund_guard_hit"


def test_refund_guard_clean_refund_text_passes():
    from apps.service.refund_guard import refund_guard
    g = refund_guard("我要退款 订单 SO-1-005", _pack())
    assert g["ok"] is True and g["reason"] is None


def test_refund_guard_pack_without_wordlist_ok():
    """machining pack（无 refund_guard 键）→ 守卫零影响（A 侧无 refund intent）。"""
    from apps.service.refund_guard import refund_guard
    pack = base_load_pack(MACHINING_PATH, expect_platform="factory")
    assert "refund_guard" not in pack
    assert refund_guard("帮我查图纸", pack)["ok"] is True


def test_parse_order_id_first_match_and_none():
    from apps.service.refund_guard import parse_order_id
    assert parse_order_id("我要退款 订单 SO-1-005") == "SO-1-005"
    assert parse_order_id("退款 SO-2-001，谢谢") == "SO-2-001"
    assert parse_order_id("查一下 SO-1-003 和 SO-1-002") == "SO-1-003"  # 首个命中
    assert parse_order_id("我要退款") is None
    assert parse_order_id("这个能退货吗") is None
    assert parse_order_id("后退一步") is None


# ============ runtime 层：guard 拒绝=零退款写路径（审计探针 ①） ============


def _assert_guarded(body, rid):
    """guard 拒绝统一形状：200 resolved+billable false+话术+恰 3 行+judged
    intent=refund+零 refunds/orders 新写+orders 状态零改动。"""
    assert body["status"] == "resolved"      # 判定认了意图（judged 零触碰）
    assert body["billable"] is False         # 执行被守卫拦下，账面零计费
    assert body["answer"] == GUARD_ANSWER
    assert _steps(rid) == ["received", "judged", "responded"]
    judged = [r for r in _rows_for(rid) if r["step"] == "judged"][0]
    assert judged["detail"]["intent"] == "refund"
    responded = [r for r in _rows_for(rid) if r["step"] == "responded"][0]
    assert responded["detail"]["executed"] is False   # 诚实：执行未发生
    assert responded["detail"]["refund_guard_reason"]
    n_refunds, n_orders, s1 = _tenant_counts()
    assert n_refunds == 0 and n_orders == 50 and s1 == "已发货"


def test_negation_never_refunds(fresh):
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我不要退款"})
    assert st == 200
    _assert_guarded(jbody(raw), jbody(raw)["request_id"])


def test_question_never_refunds(fresh):
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "能退吗？"})
    assert st == 200
    _assert_guarded(jbody(raw), jbody(raw)["request_id"])


def test_unrelated_word_with_ret_never_refunds(fresh):
    """审计探针："后退一步" 不再触发退款（含"退"但无动作语义）。"""
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "后退一步"})
    assert st == 200
    _assert_guarded(jbody(raw), jbody(raw)["request_id"])


def test_unnamed_order_manual_handoff(fresh):
    """S2：未点名订单=转人工不执行（恒首单语义退役）。"""
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款"})
    assert st == 200
    _assert_guarded(jbody(raw), jbody(raw)["request_id"])


def test_missing_order_manual_handoff_no_leak(fresh):
    """S2：不存在订单=转人工（不编造；审计探针形态）。"""
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "退款 SO-9-999"})
    assert st == 200
    body = jbody(raw)
    assert body["answer"] == GUARD_ANSWER
    assert "SO-9-999" not in body["answer"]
    assert _steps(body["request_id"]) == ["received", "judged", "responded"]
    n_refunds, _n, _s = _tenant_counts()
    assert n_refunds == 0


def test_cross_tenant_order_shape_no_leak(fresh):
    """S2：跨租户订单形态（租户 1 点名 SO-2-001）=同包络转人工，存在性不泄漏。"""
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-2-001"})
    assert st == 200
    body = jbody(raw)
    assert body["answer"] == GUARD_ANSWER
    assert "SO-2-001" not in body["answer"] and "SO-1-001" not in body["answer"]
    n_refunds, _n, _s = _tenant_counts()
    assert n_refunds == 0


def test_refunding_status_order_manual_handoff(fresh):
    """S2 状态可退校验：退款中订单（SO-1-004）点名 → 转人工零执行。"""
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-004"})
    assert st == 200
    body = jbody(raw)
    assert body["answer"] == GUARD_ANSWER and body["billable"] is False
    assert _steps(body["request_id"]) == ["received", "judged", "responded"]
    n_refunds, _n, _s = _tenant_counts()
    assert n_refunds == 0


# ============ runtime 层：点名订单退该单（审计探针 ②） ============


def test_named_order_refunds_that_order(fresh):
    """Must 2（用户拍板=解析订单号）：点名 SO-1-005 → 退 SO-1-005 非 SO-1-001。"""
    token = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-005"})
    assert st == 200
    body = jbody(raw)
    rid = body["request_id"]
    assert body["status"] == "resolved" and body["billable"] is True
    assert body["answer"] == ("已为您登记退款诉求（合成演示）。"
                              "订单 SO-1-005 当前状态：已完成。")
    assert _steps(rid) == ["received", "judged", "refund", "metered"]
    refund_row = [r for r in _rows_for(rid) if r["step"] == "refund"][0]
    assert refund_row["detail"] == {"order_id": "SO-1-005",
                                    "amount_cents": 7500,
                                    "status": "executed",
                                    "after_sales_id": refund_row["detail"]["after_sales_id"]}
    assert refund_row["tenant_id"] == "retail_demo_1"  # SEC1 S10 行级租户在场
    db = sqlite3.connect(TENANT1_DB)
    try:
        rows = db.execute("SELECT amount_cents, status FROM refunds"
                          ).fetchall()
    finally:
        db.close()
    assert rows == [(7500, "executed")]
