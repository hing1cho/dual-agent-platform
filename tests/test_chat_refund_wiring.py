"""D9 退款执行器接线测试（M3 补充任务包 T01，specs/m3-supplement specs.md S1）。

runtime 级（起服务；禁用 TestClient）。口径=契约 §6 例外一（CHANGE-PLAN-M3-ADJ-v1
C03 登记）：退款路径恰 4 行审计 received→judged→refund→metered/responded；超限不进
执行器（零 refund 事件）；trace 主 span 投影与审计序列逐元素相等（refund 主 span 插
judged 主 span 之后）。三路：成功记账（resolved+metered）/超限转人工（escalated+
responded）/失败回滚+幂等拒绝——chat 路径订单恒存在（judge 渲染与执行器读同一首行），
失败/幂等经接线函数直调构造（注入点=入参，与执行器测试"引用不存在订单"同源；不引入
故障框架）。授权链：CHANGE-PLAN-M3-ADJ-v1 C04 + proposal D1（用户拍板=A）。
"""
import datetime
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

TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
TENANT1_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")


def trace_rows():
    rows = []
    if os.path.exists(TRACE_PATH):
        with open(TRACE_PATH, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    return rows


def main_spans(row):
    """主 span 投影：过滤 name 含 ':' 的子 span（C02 对账不变式）。"""
    return [sp for sp in row["spans"] if ":" not in sp["name"]]


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    if os.path.exists(TRACE_PATH):
        os.remove(TRACE_PATH)
    return base


def test_refund_success_runtime(fresh):
    """成功路：resolved+metered+退款记账 executed+审计恰 4 行+trace 投影对账；
    话术=登记完成口径（桩话术移除，D1=A 期望口径）。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    assert st == 200
    body = jbody(raw)
    rid = body["request_id"]
    assert body["status"] == "resolved" and body["billable"] is True
    # 话术=登记完成口径（模板去桩句；不含桩话术提示；SEC1 S2=点名订单渲染）
    assert body["answer"] == ("已为您登记退款诉求（合成演示）。"
                              "订单 SO-1-001 当前状态：已发货。")
    assert "演示桩" not in body["answer"]

    # 退款记账：refunds 1 行 executed（SO-1-001 / 2400 分 / initiator=发起主体）
    db = sqlite3.connect(TENANT1_DB)
    try:
        rows = db.execute("SELECT request_id, after_sales_id, order_id,"
                          " amount_cents, status, initiator FROM refunds"
                          ).fetchall()
        # SEC1 S3：after_sales_id 绑定 executor 内建售后单行（消 None=审计证据面）
        assert len(rows) == 1
        assert rows[0][0] == rid and rows[0][1]
        assert rows[0][2] == "SO-1-001"  # order_id 列承载（订单级守卫/归因键）
        assert rows[0][3] == 2400 and rows[0][4] == "executed"
        assert rows[0][5] == "U-1-002"  # initiator=principal_id（审批分离绑定校验主体口径）
        as_row = db.execute("SELECT id, order_id FROM after_sales WHERE id=?",
                            (rows[0][1],)).fetchone()
        assert as_row is not None and as_row[1] == "SO-1-001"
    finally:
        db.close()

    # 审计恰 4 行（契约 §6 例外一）：received→judged→refund→metered
    arows = [r for r in audit_rows() if r["request_id"] == rid]
    assert [r["step"] for r in arows] == ["received", "judged", "refund", "metered"]
    assert len(audit_rows()) == 4  # 全文件恰 4 行（login 不写审计）
    refund_rows = [r for r in arows if r["step"] == "refund"]
    assert refund_rows[0]["detail"] == {
        "order_id": "SO-1-001", "amount_cents": 2400, "status": "executed",
        "after_sales_id": rows[0][1]}  # SEC1 S10/变更单④ 加字段（与 S3 绑定同源）

    # trace 恰 1 行；主 span 投影与审计序列逐元素相等；refund 主 span 同 detail
    trows = trace_rows()
    assert len(trows) == 1
    row = trows[0]
    assert row["request_id"] == rid
    assert [sp["step"] for sp in main_spans(row)] == \
        ["received", "judged", "refund", "metered"]
    refund_span = [sp for sp in row["spans"] if sp["name"] == "refund"]
    assert len(refund_span) == 1
    assert refund_span[0]["step"] == "refund"
    assert refund_span[0]["detail"] == refund_rows[0]["detail"]


def test_refund_over_limit_runtime(fresh):
    """超限路（契约 §6：不进执行器、零 refund 事件）：escalated+responded，
    refunds/disputes 零写入；话术=转人工口径。构造=直改库首行金额（真实数据注入）。"""
    db = sqlite3.connect(TENANT1_DB)
    try:
        db.execute("UPDATE orders SET amount_cents=99999 WHERE id='SO-1-001'")
        db.commit()
    finally:
        db.close()
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    assert st == 200
    body = jbody(raw)
    rid = body["request_id"]
    assert body["status"] == "escalated" and body["billable"] is False
    assert "转人工" in body["answer"] and "合成演示数据" in body["answer"]

    # 零退款写入 + 零 refund 事件：审计恰 3 行 received→judged→responded
    # （超限不进执行器：refunds/disputes 表可不存在——零写入意图不变式）
    db = sqlite3.connect(TENANT1_DB)
    try:
        tables = {r[0] for r in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "refunds" not in tables or \
            db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 0
        assert "disputes" not in tables or \
            db.execute("SELECT COUNT(*) FROM disputes").fetchone()[0] == 0
    finally:
        db.close()
    arows = [r for r in audit_rows() if r["request_id"] == rid]
    assert [r["step"] for r in arows] == ["received", "judged", "responded"]
    assert not [r for r in arows if r["step"] == "refund"]
    # trace 主 span 投影=审计序列（无 refund span）
    trows = [r for r in trace_rows() if r["request_id"] == rid]
    assert [sp["step"] for sp in main_spans(trows[0])] == \
        ["received", "judged", "responded"]


def test_refund_failure_disputed_direct_wiring(fresh):
    """失败路：订单缺失（测试构造）→ refunds=rolled_back+disputes 入队+refunded
    审计行；话术=已转人工核对；状态=escalated（responded，不计量）。"""
    reset_state()
    db = sqlite3.connect(TENANT1_DB)
    try:
        db.execute("DELETE FROM orders WHERE id='SO-1-001'")
        db.commit()
    finally:
        db.close()
    now = datetime.datetime(2026, 11, 15, 12, 0, 0)
    pack = chat_mod._tenant_pack("retail_demo_1")[0]
    status, answer, detail = chat_mod._chat_refund_wiring(
        sqlite3.connect(TENANT1_DB), "req-wiringfail001", "retail_demo_1",
        "SO-1-999", 2400,
        initiator="agent_1", answer="占位答案", now=now, pack=pack)
    assert status == "escalated"
    assert "转人工" in answer and "合成演示数据" in answer
    assert detail == {"order_id": "SO-1-999", "amount_cents": 2400,
                      "status": "rolled_back"}
    db = sqlite3.connect(TENANT1_DB)
    try:
        assert db.execute("SELECT status FROM refunds WHERE request_id=?",
                          ("req-wiringfail001",)).fetchone()[0] == "rolled_back"
        assert db.execute("SELECT COUNT(*) FROM disputes WHERE request_id=?",
                          ("req-wiringfail001",)).fetchone()[0] == 1
    finally:
        db.close()
    # 执行器审计 refund 行（rolled_back）落盘
    refund_rows = [r for r in audit_rows()
                   if r["request_id"] == "req-wiringfail001"]
    assert [r["step"] for r in refund_rows] == ["refund"]
    assert refund_rows[0]["detail"]["status"] == "rolled_back"


def test_refund_duplicate_direct_wiring(fresh):
    """幂等路：同 request 重复 → 拒绝+话术明示已登记过+零新写入（契约 §6：无
    refund 事件——执行器幂等分支零写）。"""
    reset_state()
    now = datetime.datetime(2026, 11, 15, 12, 0, 0)
    pack = chat_mod._tenant_pack("retail_demo_1")[0]
    db = sqlite3.connect(TENANT1_DB)
    try:
        status1, answer1, detail1 = chat_mod._chat_refund_wiring(
            db, "req-wiringdup0001", "retail_demo_1", "SO-1-001", 2400,
            initiator="agent_1", answer="占位答案", now=now, pack=pack)
        status2, answer2, detail2 = chat_mod._chat_refund_wiring(
            db, "req-wiringdup0001", "retail_demo_1", "SO-1-001", 2400,
            initiator="agent_1", answer="占位答案", now=now, pack=pack)
    finally:
        db.close()
    assert status1 == "resolved" and detail1["status"] == "executed"
    assert status2 == "escalated"
    assert "已登记" in answer2 and "合成演示数据" in answer2
    assert detail2 is None  # 幂等零新写：无 refund 审计事件
    db = sqlite3.connect(TENANT1_DB)
    try:
        assert db.execute("SELECT COUNT(*) FROM refunds WHERE request_id=?",
                          ("req-wiringdup0001",)).fetchone()[0] == 1
    finally:
        db.close()
    dup_refund_rows = [r for r in audit_rows()
                       if r["request_id"] == "req-wiringdup0001"
                       and r["step"] == "refund"]
    assert len(dup_refund_rows) == 1  # 仅首 executed 一行，重放零新 refund 行
