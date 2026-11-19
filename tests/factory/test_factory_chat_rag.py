"""T04 chat RAG 接线+审计形状测试（specs/a-m3-qa-eval S4/design §2；TDD 先写先红）。

- fallback 态（judge unresolved）→ RAG 答案段：答出=resolved+citations+审计恰 4 行
  received→judged→retrieved→responded（retrieved detail={"k","refused"}；judged
  detail 零改动；responded detail 增 refused+citations）；拒答=refused+ticket_id+
  工单落库（幂等复用）+responded detail 增 refused+ticket_id；
- trace：主 span 投影==审计步序（RAG 路径 4 行投影）+子 span retrieve:*；
- pack 命中路径（intent/escalation/block）行为与审计**逐位不变**（3 行回归+
  responded detail 无 refused 键+judged detail escalation_reason 形状不变）；
- 响应体合成标注字段不缺席（铁律 1）；答出不建工单（S3 拒答才建单）。

评测语料经 gen_factory_qa_eval.import_truth_corpus 注入 factory_demo.db（与 runner
步骤 0 同函数——T05 断言映射一致）；test_factory_chat.py 既有 fallback 用例断言
严格化同步（3→4 行+工单副作用）随本任务绿拍（T04 预授权，只增不减）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(REPO_ROOT := os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))), "scripts"))

from scripts.gen_factory_qa_eval import import_truth_corpus  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state, start_server,
    stop_server)

TENANT = "factory_demo"
PACK_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs", "machining_query.json")
CASES_PATH = os.path.join(REPO_ROOT, "data", "factory", "qa_eval", "cases.json")
DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    conn = sqlite3.connect(DB_PATH)
    try:
        import_truth_corpus(conn, TENANT)  # 评测语料（runner 步骤 0 同函数）
    finally:
        conn.close()
    return base


def _cases(status, index=0):
    cases = json.load(open(CASES_PATH, encoding="utf-8"))["cases"]
    return [c for c in cases if c["expected_status"] == status][index]


def _rows_of(rid):
    return [r for r in audit_rows() if r["request_id"] == rid]


def _steps_of(rid):
    return [r["step"] for r in _rows_of(rid)]


def _tickets():
    conn = sqlite3.connect(DB_PATH)
    try:
        return conn.execute(
            "SELECT id, tenant_id, query_text, status, created_request_id,"
            " created_at FROM factory_replenish_tickets ORDER BY id").fetchall()
    finally:
        conn.close()


def _trace_row(rid):
    path = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
    rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    mine = [r for r in rows if r.get("request_id") == rid]
    assert len(mine) == 1  # flush 恰 1 行
    return mine[0]


# ---------- S4：RAG 答出路径 ----------


def test_chat_rag_answer_resolved_citations_4_rows(fresh):
    c = _cases("resolved")
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": c["query_text"]})
    assert st == 200
    body = jbody(raw)
    assert body["status"] == "resolved" and body["refused"] is False
    assert body["citations"] and isinstance(body["citations"], list)
    assert {x["doc_id"] for x in body["citations"]} == set(c["expected_citations"])
    assert all(set(x) == {"doc_id", "version", "seq", "process"}
               for x in body["citations"])
    assert body["answer"] and body["mode"] == "rule_stand_in"
    assert body["billable"] is False and body["synthetic"] is True  # 铁律 1
    rid = body["request_id"]
    # 审计恰 4 行（fallback 态 RAG 路径形状，S4）
    assert _steps_of(rid) == ["received", "judged", "retrieved", "responded"]
    judged = [r for r in _rows_of(rid) if r["step"] == "judged"][0]
    assert judged["detail"] == {"status": "unresolved", "intent": None}  # 零改动
    retrieved = [r for r in _rows_of(rid) if r["step"] == "retrieved"][0]
    assert retrieved["detail"]["refused"] is False
    assert isinstance(retrieved["detail"]["k"], int)
    responded = [r for r in _rows_of(rid) if r["step"] == "responded"][0]
    assert responded["detail"]["status"] == "resolved"
    assert responded["detail"]["refused"] is False
    assert responded["detail"]["citations"] == body["citations"]
    assert _tickets() == []  # 答出不建工单（S3 拒答才建单）
    # trace：主 span 投影==审计步序（4 行）+子 span retrieve:*
    row = _trace_row(rid)
    main_steps = [s["step"] for s in row["spans"] if ":" not in s["name"]]
    assert main_steps == ["received", "judged", "retrieved", "responded"]
    child = [s for s in row["spans"] if s["name"].startswith("retrieve:")]
    assert len(child) == 1 and child[0]["step"] == "retrieved"


# ---------- S4：拒答路径（工单落库+幂等） ----------


def test_chat_rag_refusal_ticket_4_rows(fresh):
    c = _cases("unresolved")
    token = login(fresh, "approver_1", "AP-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": c["query_text"]})
    assert st == 200
    body = jbody(raw)
    assert body["status"] == "unresolved" and body["refused"] is True
    assert body["citations"] == []
    assert body["ticket_id"]
    pack = json.load(open(PACK_PATH, encoding="utf-8"))
    assert body["answer"] == pack["fallback_answer"]  # 话术复用零新增
    assert body["mode"] == "rule_stand_in" and body["synthetic"] is True
    rid = body["request_id"]
    assert _steps_of(rid) == ["received", "judged", "retrieved", "responded"]
    retrieved = [r for r in _rows_of(rid) if r["step"] == "retrieved"][0]
    assert retrieved["detail"]["refused"] is True
    responded = [r for r in _rows_of(rid) if r["step"] == "responded"][0]
    assert responded["detail"]["status"] == "unresolved"
    assert responded["detail"]["refused"] is True
    assert responded["detail"]["ticket_id"] == body["ticket_id"]
    rows = _tickets()
    assert len(rows) == 1
    assert rows[0][0] == body["ticket_id"] and rows[0][2] == c["query_text"]
    assert rows[0][3] == "open" and rows[0][4] == rid  # created_request_id 溯源
    assert _trace_row(rid)["spans"] and [s["step"] for s in
                                         _trace_row(rid)["spans"]
                                         if ":" not in s["name"]] == \
        ["received", "judged", "retrieved", "responded"]


def test_chat_rag_refusal_idempotent_ticket_reuse(fresh):
    """S3：同租户同 query 重复拒答=幂等复用 open 工单（不重复建行）。"""
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    text = _cases("unresolved")["query_text"]
    _, raw1 = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": text})
    b1 = jbody(raw1)
    _, raw2 = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": text})
    b2 = jbody(raw2)
    assert b1["refused"] is True and b2["refused"] is True
    assert b2["ticket_id"] == b1["ticket_id"]  # 复用既有 open 工单
    rows = _tickets()
    assert len(rows) == 1
    assert rows[0][4] == b1["request_id"]  # created_request_id=首次请求


# ---------- S4：pack 命中路径逐位不变（回归） ----------


def test_pack_intent_path_unchanged_3_rows(fresh):
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    with open(PACK_PATH, encoding="utf-8") as f:
        template = json.load(f)["intents"][0]["answer_template"]
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "帮我查图纸"})
    body = jbody(raw)
    assert st == 200 and body["status"] == "resolved"
    assert body["answer"] == template  # pack 驱动逐字
    assert "refused" not in body and "citations" not in body  # 响应体逐位不变
    rid = body["request_id"]
    assert _steps_of(rid) == ["received", "judged", "responded"]  # 恰 3 行
    responded = [r for r in _rows_of(rid) if r["step"] == "responded"][0]
    assert responded["detail"] == {"status": "resolved"}  # detail 零改动
    assert not [s for s in _trace_row(rid)["spans"]
                if s["name"].startswith("retrieve:")]  # 零 retrieve 子 span
    assert _tickets() == []


def test_pack_escalation_path_unchanged_3_rows(fresh):
    token = login(fresh, "approver_1", "AP-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "这个太贵了，我要投诉"})
    body = jbody(raw)
    assert body["status"] == "escalated"
    rid = body["request_id"]
    assert _steps_of(rid) == ["received", "judged", "responded"]
    judged = [r for r in _rows_of(rid) if r["step"] == "judged"][0]
    assert judged["detail"]["escalation_reason"] == "客户主动"  # 形状不变
    assert _tickets() == []  # pack 路径零工单副作用
