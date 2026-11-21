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
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state, start_server,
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
    # SEC1 S2 口径：退款路径投影用点名订单（未点名=守卫转人工 3 行）
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    assert st == 200
    body = jbody(raw)
    rid = body["request_id"]
    assert body["status"] == "resolved" and body["mode"] == "rule_stand_in"

    # 审计不变式（契约 §6 例外一，D9 接线）：退款路径恰 4 行
    arows = [r for r in audit_rows() if r["request_id"] == rid]
    assert [r["step"] for r in arows] == ["received", "judged", "refund", "metered"]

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

    # 主 span 投影 == 审计 step 序列（逐元素相等；refund 主 span 插 judged 后）
    assert [sp["step"] for sp in main_spans(row)] == \
        ["received", "judged", "refund", "metered"]
    # 主 span name 与 step 同名；末端 metered
    assert [sp["name"] for sp in main_spans(row)] == \
        ["received", "judged", "refund", "metered"]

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
    assert main_spans(row)[0]["detail"] == {"text_len": len("我要退款 订单 SO-1-001")}
    # refund 主 span detail 同审计 refund 行（D9 接线，契约 §6 例外一）
    refund_span = [sp for sp in main_spans(row) if sp["step"] == "refund"][0]
    assert refund_span["detail"] == {"order_id": "SO-1-001", "amount_cents": 2400,
                                     "status": "executed",
                                     "after_sales_id": refund_span["detail"]["after_sales_id"]}
    # metered 主 span detail 同审计
    assert main_spans(row)[3]["detail"] == {"event_type": "resolution"}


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


# ---------- T03 trace 查询端点（specs.md S6 / design §4） ----------

def _norm(raw: bytes) -> bytes:
    """归一 request_id 后逐字节比较（存在性不泄漏，同 test_middleware）。"""
    import re
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def test_trace_endpoint_200_full_spans_for_own_tenant(fresh):
    """S6：dashboard:view 有效 token 查本租户 trace→200 返回完整 trace 行 JSON。"""
    admin = login(fresh, "admin_1", "Admin-Demo-2026")
    agent = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=agent,
                   body={"session_id": None, "text": "我要退款"})
    rid = jbody(raw)["request_id"]

    st, raw = get(fresh, f"/api/trace/{rid}", token=admin)
    assert st == 200
    row = jbody(raw)
    assert set(row.keys()) == {"ts", "request_id", "tenant_id", "session_id",
                               "answer_source", "spans"}
    assert row["request_id"] == rid and row["tenant_id"] == "retail_demo_1"
    assert isinstance(row["spans"], list) and len(row["spans"]) >= 5
    # 返回内容与 trace.jsonl 落盘行一致（原样）
    assert row == trace_rows()[-1]


def test_trace_endpoint_viewer_can_read_own_tenant(fresh):
    """S6：viewer 有 dashboard:view（切片 2 矩阵）→可查本租户 trace。"""
    agent = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=agent,
                   body={"session_id": None, "text": "我要退款"})
    rid = jbody(raw)["request_id"]
    viewer = login(fresh, "viewer_1", "Viewer-Demo-2026")
    st, raw = get(fresh, f"/api/trace/{rid}", token=viewer)
    assert st == 200 and jbody(raw)["request_id"] == rid


def test_trace_endpoint_cross_tenant_and_missing_identical_404(fresh):
    """S6：他租户 rid 与不存在 rid→404 E_CROSS_TENANT 两响应体逐字节一致+各 1 行 denied 审计。"""
    admin = login(fresh, "admin_1", "Admin-Demo-2026")
    t1 = login(fresh, "agent_1", "Agent-Demo-2026")
    t2 = login(fresh, "agent_2", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=t1, body={"session_id": None, "text": "我要退款"})
    rid1 = jbody(raw)["request_id"]
    st, raw = post(fresh, "/api/chat", token=t2, body={"session_id": None, "text": "我要退款"})
    rid2 = jbody(raw)["request_id"]

    n_denied_before = len([r for r in audit_rows() if r["step"] == "denied"])

    # 本租户仍 200（对照）
    assert get(fresh, f"/api/trace/{rid1}", token=admin)[0] == 200
    # 他租户 → 404 E_CROSS_TENANT
    st2, raw2 = get(fresh, f"/api/trace/{rid2}", token=admin)
    assert st2 == 404
    assert jbody(raw2)["error"]["code"] == "E_CROSS_TENANT"
    # 不存在 → 404，与"他租户"逐字节一致（归一 request_id 后）
    st3, raw3 = get(fresh, "/api/trace/req-000000000000", token=admin)
    assert st3 == 404
    assert _norm(raw2) == _norm(raw3)
    # 伪造 request_id 格式 → 404 一致响应
    st4, raw4 = get(fresh, "/api/trace/not-a-request-id", token=admin)
    assert st4 == 404
    assert _norm(raw4) == _norm(raw3)

    # 每个 404 查询（他租户/不存在/伪造格式）恰 1 行 denied 审计 + 对应 1 行 denied trace
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert len(denied) == n_denied_before + 3
    assert all(r["detail"]["error_code"] == "E_CROSS_TENANT"
               for r in denied[n_denied_before:])
    trace_denied = [r for r in trace_rows() if r["request_id"] not in (rid1, rid2)]
    assert len(trace_denied) == 3
    assert all(r["spans"][0]["status"] == "denied" for r in trace_denied)


def test_trace_endpoint_service_account_403(fresh):
    """S6：service account（无 dashboard:view）→403 E_FORBIDDEN + denied 审计。"""
    agent = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=agent,
                   body={"session_id": None, "text": "我要退款"})
    rid = jbody(raw)["request_id"]

    st, raw = post(fresh, "/api/auth/login",
                   body={"type": "service", "client_id": "svc_after_sales_1",
                         "client_secret": "Svc-Demo-2026"})
    assert st == 200
    sa_token = jbody(raw)["token"]

    st, raw = get(fresh, f"/api/trace/{rid}", token=sa_token)
    assert st == 403
    assert jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    denied = [r for r in audit_rows() if r["step"] == "denied"]
    assert denied and denied[-1]["detail"]["error_code"] == "E_FORBIDDEN"
    assert denied[-1]["request_id"] == jbody(raw)["error"]["request_id"]
