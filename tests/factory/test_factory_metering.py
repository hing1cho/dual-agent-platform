"""T08 chat 计量接线测试（specs/a-m4-1-cpq specs.md S9/design §6；TDD 先写先红）。

D-A2 解除（方案 B 双事件，CHANGE-PLAN-A4-CPQ-v1 ②，2026-11-20 用户拍板）：
- pack intent 命中 resolved→metered(resolution)（received→judged→metered 恰 3 行，
  B 同款形状）+billable=true；
- RAG 答出 resolved→retrieved 行后接 metered（4 行收尾 metered）；
- escalated（含 block）/unresolved（RAG 拒答）/denied **恒无 metered**（行为逐位
  不变——F-08 判定联动：只有 resolved 进计量）；
- metered detail 形状逐字 {"event_type":"resolution"}；trace 主 span 投影==审计
  步序（metered 主 span 收尾，B 同款）；
- 对账：billable_events 行数==审计 metered 行数按 event_type 误差 0（F-08 验收）；
- A 侧重算器 recompute_by_type 同构独立实现（零宿主域 import）×B recompute
  同一 A 形态 fixture 全等对拍（judge_lite 先例；B 24h 认账窗语义不在对拍域）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state, start_server,
    stop_server,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
PACK_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs", "machining_query.json")


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _rows_of(rid):
    return [r for r in audit_rows() if r["request_id"] == rid]


def _steps_of(rid):
    return [r["step"] for r in _rows_of(rid)]


def _billable_counts():
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute("SELECT event_type, COUNT(*) FROM billable_events"
                            " GROUP BY event_type").fetchall()
    finally:
        conn.close()
    return {k: n for k, n in rows}


def _metered_counts():
    counts = {}
    for r in audit_rows():
        if r["step"] == "metered":
            et = r["detail"]["event_type"]
            counts[et] = counts.get(et, 0) + 1
    return counts


# ---------- pack resolved→metered(resolution) 恰 3 行 ----------


def test_pack_resolved_metered_3_rows(fresh):
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "帮我查图纸"})
    body = jbody(raw)
    assert st == 200 and body["status"] == "resolved"
    assert body["billable"] is True  # D-A2 解除（方案 B）
    assert _steps_of(body["request_id"]) == ["received", "judged", "metered"]
    metered = _rows_of(body["request_id"])[2]
    assert metered["detail"] == {"event_type": "resolution"}  # B 同款形状逐字
    assert metered["session_id"] == body["session_id"]
    # billable_events 对账（resolution）
    assert _billable_counts().get("resolution", 0) >= 1
    assert _metered_counts().get("resolution", 0) >= 1


def test_pack_resolved_trace_projection_ends_metered(fresh):
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw = post(fresh, "/factory/api/chat", token=token,
                  body={"session_id": None, "text": "图纸查询"})
    rid = jbody(raw)["request_id"]
    trace_path = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
    rows = [json.loads(line) for line in open(trace_path, encoding="utf-8")
            if line.strip()]
    mine = [r for r in rows if r.get("request_id") == rid]
    assert len(mine) == 1
    main_steps = [s["step"] for s in mine[0]["spans"] if ":" not in s["name"]]
    assert main_steps == ["received", "judged", "metered"]  # metered 主 span 收尾
    assert _steps_of(rid) == main_steps  # 投影对账不变式


# ---------- RAG 答出→4 行收尾 metered ----------


def test_rag_resolved_4_rows_end_metered(fresh):
    import sys as _sys
    _sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))
    from scripts.gen_factory_qa_eval import import_truth_corpus
    conn = sqlite3.connect(DB_PATH)
    try:
        import_truth_corpus(conn, "factory_demo")
    finally:
        conn.close()
    cases = json.load(open(os.path.join(
        REPO_ROOT, "data", "factory", "qa_eval", "cases.json"),
        encoding="utf-8"))["cases"]
    resolved = [c for c in cases if c["expected_status"] == "resolved"][0]
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": resolved["query_text"]})
    body = jbody(raw)
    assert st == 200 and body["status"] == "resolved" and body["refused"] is False
    assert body["citations"]
    assert body["billable"] is True
    assert _steps_of(body["request_id"]) == ["received", "judged", "retrieved",
                                             "metered"]  # 4 行收尾 metered
    metered = _rows_of(body["request_id"])[3]
    assert metered["detail"] == {"event_type": "resolution"}


# ---------- escalated/unresolved/denied 恒无 metered（逐位不变） ----------


def test_escalated_unresolved_denied_never_metered(fresh):
    token = login(fresh, "approver_1", "AP-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "这个太贵了，我要投诉"})
    body = jbody(raw)
    assert st == 200 and body["status"] == "escalated"
    assert body["billable"] is False
    assert _steps_of(body["request_id"]) == ["received", "judged", "responded"]
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "今天食堂吃什么"})
    body2 = jbody(raw)
    assert body2["status"] == "unresolved" and body2["refused"] is True
    assert body2["billable"] is False
    assert _steps_of(body2["request_id"]) == ["received", "judged", "retrieved",
                                              "responded"]  # 拒答 4 行不变
    st, raw = post(fresh, "/factory/api/chat", body={"text": "no-token"})
    rid = jbody(raw)["error"]["request_id"]
    assert st == 401
    assert _steps_of(rid) == ["denied"]
    # 全局：本 fixture 内 metered 行只属于 resolved（恒无其他路径 metered）
    assert set(_metered_counts()) <= {"resolution"}


# ---------- 对账误差 0（F-08 验收口径） ----------


def test_metering_reconciliation_zero_error(fresh):
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    for text in ("帮我查图纸", "工艺呢", "图纸查询"):
        _, raw = post(fresh, "/factory/api/chat", token=token,
                      body={"session_id": None, "text": text})
        assert jbody(raw)["status"] == "resolved"
    assert _metered_counts() == _billable_counts()  # 按 event_type 误差 0


# ---------- A 侧重算器同构对拍（judge_lite 先例） ----------


def test_recompute_by_type_isomorphic_to_b(tmp_path):
    """同一 A 形态 audit fixture（每 judged resolved 恰 1 行 metered）上
    resolution 计数全等（B 侧 recompute；24h 认账窗=FR-B09 语义不在对拍域）。"""
    from apps.factory.recompute import recompute_by_type
    from apps.service.recompute import recompute as b_recompute
    audit = tmp_path / "audit.jsonl"
    rows = []
    for i in range(7):
        rid = f"req-{i:012d}"
        rows.append({"ts": "2026-11-20T09:00:00", "request_id": rid,
                     "tenant_id": "factory_demo", "session_id": "sess-x",
                     "step": "judged",
                     "detail": {"status": "resolved", "intent": "i"}})
        rows.append({"ts": "2026-11-20T09:00:00", "request_id": rid,
                     "tenant_id": "factory_demo", "session_id": "sess-x",
                     "step": "metered", "detail": {"event_type": "resolution"}})
    # 非 resolved：judged escalated（无 metered）
    rows.append({"ts": "2026-11-20T09:00:00", "request_id": "req-esc000000",
                 "tenant_id": "factory_demo", "session_id": "sess-x",
                 "step": "judged", "detail": {"status": "escalated",
                                              "intent": None}})
    # 他租户 metered（不计入）
    rows.append({"ts": "2026-11-20T09:00:00", "request_id": "req-other0000",
                 "tenant_id": "retail_demo_1", "session_id": "s",
                 "step": "metered", "detail": {"event_type": "resolution"}})
    with open(audit, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    mine = recompute_by_type(str(audit), "factory_demo")
    assert mine == {"resolution": 7}  # 只计在册（零值不补=对账 GROUP BY 同构）
    assert b_recompute(str(audit), "factory_demo") == 7  # 同构全等对拍


def test_recompute_matches_live_reconciliation(fresh):
    """活对账：审计 metered 行数（按 event_type）==billable_events 表行数（F-08）。"""
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    for text in ("帮我查图纸", "工艺呢"):
        _, raw = post(fresh, "/factory/api/chat", token=token,
                      body={"session_id": None, "text": text})
    from apps.factory.recompute import recompute_by_type
    counts = recompute_by_type(os.path.join(REPO_ROOT, "logs", "audit.jsonl"),
                               "factory_demo")
    assert counts == _billable_counts()  # 误差 0
