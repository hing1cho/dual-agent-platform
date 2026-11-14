"""B-S3 trace 埋点测试（API 级，起服务；禁用 TestClient）。

口径：specs.md S1（成功恰 1 行 trace + 主 span 投影=审计序列）/ S2（judge 子 span
判定依据回溯）/ S3（gateway 骨架）/ S4（denied 双写）/ 422 双不写。
行/span 形状唯一口径=契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02。
每用例前 reset_state()（reseed+清空审计）+ 清空 trace；模块级起停服务复用。
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state, start_server,
    stop_server,
)

TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")

PACK_VERSION = None  # 模块加载时按 design §2 公式计算（scenario@pack 文件 hash 前 8 位）


def _compute_pack_version():
    import hashlib

    pack_path = os.path.join(REPO_ROOT, "apps", "service", "packs",
                             "retail_aftersales.json")
    with open(pack_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:8]
    with open(pack_path, encoding="utf-8") as f:
        scenario = json.load(f)["scenario"]
    return f"{scenario}@{digest}"


PACK_VERSION = _compute_pack_version()


def trace_rows():
    rows = []
    if os.path.exists(TRACE_PATH):
        with open(TRACE_PATH, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    return rows


def clear_trace():
    if os.path.exists(TRACE_PATH):
        os.remove(TRACE_PATH)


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
    clear_trace()
    return base


def test_resolved_trace_one_row_projection_equal_audit(fresh):
    """S1：resolved 成功路径→恰 1 行 trace；主 span 投影=审计 step 序列；S3 gateway 骨架。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款"})
    assert st == 200
    body = jbody(raw)
    rid = body["request_id"]
    assert body["status"] == "resolved" and body["mode"] == "rule_stand_in"

    # 审计不变式零改动：恰 3 行
    arows = [r for r in audit_rows() if r["request_id"] == rid]
    assert [r["step"] for r in arows] == ["received", "judged", "metered"]

    # trace 恰 1 行（全局只有本请求）
    trows = trace_rows()
    assert len(trows) == 1
    row = trows[0]
    assert set(row.keys()) == {"ts", "request_id", "tenant_id", "session_id",
                               "answer_source", "spans"}
    assert row["request_id"] == rid
    assert row["tenant_id"] == "retail_demo_1"
    assert row["session_id"] == body["session_id"]
    assert row["answer_source"] == "rule_stand_in"

    # 主 span 投影 == 审计 step 序列（逐元素相等）
    assert [sp["step"] for sp in main_spans(row)] == ["received", "judged", "metered"]
    # 主 span name 与 step 同名；末端 metered
    assert [sp["name"] for sp in main_spans(row)] == ["received", "judged", "metered"]

    # judge 子 spans（四级评估顺序，hits 映射）+ gateway 子 span + judged 主 span
    child_names = [sp["name"] for sp in row["spans"] if ":" in sp["name"]]
    assert child_names == ["judge:escalation", "judge:block", "judge:intent",
                           "gateway:stand_in"]
    for sp in row["spans"]:
        if sp["name"].startswith("judge:"):
            assert sp["step"] == "judged"
            assert set(sp["detail"].keys()) == {"hit", "keyword", "intent"}
    # intent 命中明细（判定依据回溯）
    intent_span = [sp for sp in row["spans"] if sp["name"] == "judge:intent"][0]
    assert intent_span["detail"] == {"hit": True, "keyword": "退款", "intent": "refund"}

    # gateway 子 span 骨架值（C02，B-S3 usage/cost 恒 null）
    gw = [sp for sp in row["spans"] if sp["name"] == "gateway:stand_in"][0]
    assert gw["step"] == "judged"
    assert gw["detail"] == {"mode": "rule_stand_in", "model": None, "degraded": False,
                            "degrade_reason": None,
                            "usage": {"prompt_tokens": None, "completion_tokens": None},
                            "cost_cents": None}

    # judged 主 span detail：status/intent/pack_version
    judged_main = [sp for sp in main_spans(row) if sp["step"] == "judged"][0]
    assert judged_main["detail"]["status"] == "resolved"
    assert judged_main["detail"]["intent"] == "refund"
    assert judged_main["detail"]["pack_version"] == PACK_VERSION

    # received 主 span detail 同审计（text_len）
    assert main_spans(row)[0]["detail"] == {"text_len": len("我要退款")}
    # metered 主 span detail 同审计
    assert main_spans(row)[2]["detail"] == {"event_type": "resolution"}


def test_escalated_responded_projection(fresh):
    """S1：escalated 路径末端 responded（不计量）；block 命中判定依据回溯（S2）。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退这个已拆封的商品"})
    assert st == 200
    body = jbody(raw)
    assert body["status"] == "escalated" and body["billable"] is False
    rid = body["request_id"]

    arows = [r for r in audit_rows() if r["request_id"] == rid]
    assert [r["step"] for r in arows] == ["received", "judged", "responded"]
    assert arows[1]["detail"]["intent"] is None  # judged 审计形状零改动

    row = trace_rows()[0]
    assert [sp["step"] for sp in main_spans(row)] == ["received", "judged", "responded"]

    # judge:block 子 span hit=true 且 keyword 为命中词；escalation 被评估未命中
    blk = [sp for sp in row["spans"] if sp["name"] == "judge:block"][0]
    assert blk["detail"]["hit"] is True and blk["detail"]["keyword"] == "拆封"
    esc = [sp for sp in row["spans"] if sp["name"] == "judge:escalation"][0]
    assert esc["detail"]["hit"] is False
    # 命中即停：无 judge:intent / judge:fallback 命中 span
    assert "judge:intent" not in [sp["name"] for sp in row["spans"]]
    assert "judge:fallback" not in [sp["name"] for sp in row["spans"]]
    # judged 主 span：intent=null + pack_version
    judged_main = [sp for sp in main_spans(row) if sp["step"] == "judged"][0]
    assert judged_main["detail"]["intent"] is None
    assert judged_main["detail"]["status"] == "escalated"
    assert judged_main["detail"]["pack_version"] == PACK_VERSION


def test_no_token_denied_trace_and_audit(fresh):
    """S4：401→denied 审计 1 行 + denied trace 1 行（单主 span）；两侧集合相等。"""
    st, raw = post(fresh, "/api/chat", body={"session_id": None, "text": "我要退款"})
    assert st == 401
    rid = jbody(raw)["error"]["request_id"]

    arows = audit_rows()
    assert len(arows) == 1 and arows[0]["step"] == "denied"
    assert arows[0]["request_id"] == rid and arows[0]["tenant_id"] is None

    trows = trace_rows()
    assert len(trows) == 1
    row = trows[0]
    assert row["request_id"] == rid and row["tenant_id"] is None
    assert row["session_id"] is None
    assert len(row["spans"]) == 1  # denied 路径仅 1 个主 span
    sp = row["spans"][0]
    assert sp["step"] == "denied" and sp["name"] == "denied"
    assert sp["status"] == "denied"
    assert sp["detail"]["error_code"] == "E_AUTH"
    # 对账：两侧 request_id 集合相等
    assert {r["request_id"] for r in arows} == {r["request_id"] for r in trows}


def test_validation_422_no_audit_no_trace(fresh):
    """S1：422（空 text）→不写 trace 也不写审计（与 C02 口径一致）。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token, body={"session_id": None, "text": ""})
    assert st == 422
    assert audit_rows() == []
    assert trace_rows() == []


def test_cross_tenant_session_denied_trace(fresh):
    """S4：E_CROSS_TENANT 拒绝路径→denied 审计 1 行 + denied trace 1 行。"""
    t1 = login(fresh, "agent_1", "Agent-Demo-2026")
    t2 = login(fresh, "agent_2", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=t1, body={"session_id": None, "text": "我要退款"})
    assert st == 200
    sess1 = jbody(raw)["session_id"]
    clear_trace()  # 只留跨租户拒绝这一行，便于断言

    st, raw = post(fresh, "/api/chat", token=t2, body={"session_id": sess1, "text": "退款"})
    assert st == 404
    rid = jbody(raw)["error"]["request_id"]
    assert jbody(raw)["error"]["code"] == "E_CROSS_TENANT"

    arows = audit_rows()
    denied = [r for r in arows if r["step"] == "denied"]
    assert len(denied) == 1 and denied[0]["request_id"] == rid
    assert denied[0]["detail"]["error_code"] == "E_CROSS_TENANT"

    trows = trace_rows()
    assert len(trows) == 1
    row = trows[0]
    assert row["request_id"] == rid and row["tenant_id"] == "retail_demo_2"
    assert len(row["spans"]) == 1
    assert row["spans"][0]["status"] == "denied"
