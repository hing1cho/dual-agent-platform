"""T04 审计/trace 白嫖接线测试（specs/a-m1-skeleton specs.md S1 第三 THEN/S5，TDD 先写先红）。

T03 已接线 chat 成功路径审计/trace（received→judged→responded+judge 子 spans）；
本文件补齐可观测取证据面：
- denied 路径双侧集合相等（B-S3 C02 对账不变式）：每 denied request_id 恰 1 行
  审计 denied+恰 1 行 trace（单主 span status=denied），两侧 request_id 集合相等；
- /factory/api/trace/{request_id}（B 侧同端点同构：dashboard:view 鉴权、本租户限定、
  不存在或他租户→404 E_CROSS_TENANT 逐字节一致+denied 1 行）；
- verify_traces 全量对账（factory 行入既有对账口径=白嫖形状机器证明）；
- 计量形状不变式（A M4-1 T08 语义反转=检查加严，specs/a-m4-1-cpq S9+
  CHANGE-PLAN-A4-CPQ-v1 ②授权：D-A2 零计量裁定解除）：resolved 恰 1 行
  metered(resolution)；escalated/unresolved/denied 恒无 metered。
"""
import json
import os
import re
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state, start_server,
    stop_server,
)


def _norm(raw: bytes) -> bytes:
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def _trace_rows():
    path = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
    if not os.path.exists(path):
        return []
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


def _clear_logs():
    """fixture 级双清（同 _accept_lib.clear_logs 语义）：集合比较需审计/trace 同一
    清场视野——reset_state 只清 audit，trace 跨测试累积会使全量集合比较失真
    （0013 课三 runner 清场职责的测试侧镜像；不动共享 tests/helpers）。"""
    for name in ("audit.jsonl", "trace.jsonl"):
        p = os.path.join(REPO_ROOT, "logs", name)
        if os.path.exists(p):
            os.remove(p)


@pytest.fixture()
def fresh(base):
    reset_state()
    _clear_logs()
    return base


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def test_denied_paths_audit_and_trace_sets_equal(fresh):
    """三条 denied 路径（401 无 token/403 越权/404 跨租户）各自：审计恰 1 行+trace 恰
    1 行（单主 span denied）；双侧 request_id 集合相等（C02 对账不变式）。"""
    # 401：无 token 打 factory chat
    st1, raw1 = post(fresh, "/factory/api/chat", body={"session_id": None, "text": "图纸"})
    assert st1 == 401 and jbody(raw1)["error"]["code"] == "E_AUTH"
    rid_401 = jbody(raw1)["error"]["request_id"]
    # 403：approver 打 knowledge:manage（B 域 RBAC 拒绝；approver 矩阵不含）
    approver = login(fresh, "approver_1", "AP-Demo-2026")
    st2, raw2 = post(fresh, "/api/knowledge/documents", token=approver,
                     body={"doc_type": "faq", "title": "t", "content": "c"})
    assert st2 == 403 and jbody(raw2)["error"]["code"] == "E_FORBIDDEN"
    rid_403 = jbody(raw2)["error"]["request_id"]
    # 404：B 凭据打 factory trace（跨租户；factory trace 端点为 T04 新增，红阶段 404 形状不同）
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw0 = post(fresh, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "图纸查询"})
    factory_rid = jbody(raw0)["request_id"]
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    st3b, raw3b = get(fresh, f"/factory/api/trace/{factory_rid}", token=agent1)
    assert st3b == 404 and jbody(raw3b)["error"]["code"] == "E_CROSS_TENANT"
    rid_404 = jbody(raw3b)["error"]["request_id"]

    rows = audit_rows()
    traces = _trace_rows()
    for rid in (rid_401, rid_403, rid_404):
        a_rows = [r for r in rows if r["request_id"] == rid]
        t_rows = [r for r in traces if r["request_id"] == rid]
        assert len(a_rows) == 1 and a_rows[0]["step"] == "denied", rid
        assert len(t_rows) == 1, rid
        main = [s for s in t_rows[0]["spans"] if ":" not in s["name"]]
        assert len(main) == 1 and main[0]["step"] == "denied"
        assert main[0]["status"] == "denied"
        assert t_rows[0]["session_id"] is None  # denied 行 session_id=null（C02）
    # 双侧 request_id 集合相等（全量对账：本 fixture 内全部写入）
    audit_ids = {r["request_id"] for r in rows}
    trace_ids = {r["request_id"] for r in traces}
    assert audit_ids == trace_ids
    assert _denied_count() == 3


def test_factory_trace_endpoint_own_tenant(fresh):
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw0 = post(fresh, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "图纸查询"})
    rid = jbody(raw0)["request_id"]
    st, raw = get(fresh, f"/factory/api/trace/{rid}", token=ke)
    assert st == 200
    row = jbody(raw)
    assert row["request_id"] == rid and row["tenant_id"] == "factory_demo"
    assert row["answer_source"] == "rule_stand_in"
    assert _denied_count() == 0  # 合法查询零 denied


def test_factory_trace_endpoint_missing_byte_identical_to_cross_tenant(fresh):
    """存在性不泄漏：他租户 trace 与不存在 trace 响应归一后逐字节一致+各 1 行 denied。"""
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    st_x, raw_x = get(fresh, "/factory/api/trace/sess-000000000000", token=agent1)
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw0 = post(fresh, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "图纸查询"})
    factory_rid = jbody(raw0)["request_id"]
    st_y, raw_y = get(fresh, f"/factory/api/trace/{factory_rid}", token=agent1)
    assert st_x == st_y == 404
    assert jbody(raw_x)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw_x) == _norm(raw_y)
    assert _denied_count() == 2


def test_verify_traces_reconciliation_covers_factory_rows(fresh):
    """verify_traces 全量对账（factory 行+B 行混合日志）：rc=0 OK——白嫖形状机器证明。"""
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    post(fresh, "/factory/api/chat", token=ke,
         body={"session_id": None, "text": "图纸查询"})
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    post(fresh, "/api/chat", token=agent1, body={"session_id": None, "text": "我要退款"})
    post(fresh, "/factory/api/chat", body={"text": "no-token"})  # denied 路径入对账
    r = subprocess.run([sys.executable, os.path.join("scripts", "verify_traces.py")],
                       cwd=REPO_ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-500:]
    assert "OK" in r.stdout


def test_zero_metering_invariant_all_factory_requests(fresh):
    """计量形状不变式（A M4-1 T08 语义反转=检查加严，方向性=只增不减无放宽）：
    resolved 恰 1 行 metered(resolution)；escalated/unresolved/denied 恒无
    metered——F-08 判定联动逐位（只有 resolved 进计量）。"""
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    rids = []
    for text in ("图纸查询", "这个太贵了，我要投诉", "今天食堂吃什么"):
        _, raw = post(fresh, "/factory/api/chat", token=ke,
                      body={"session_id": None, "text": text})
        rids.append(jbody(raw)["request_id"])
    _, raw = post(fresh, "/factory/api/chat", body={"text": "no-token"})
    rids.append(jbody(raw)["error"]["request_id"])
    for i, rid in enumerate(rids):
        rows = [r for r in audit_rows() if r["request_id"] == rid]
        steps = [r["step"] for r in rows]
        metered = [r for r in rows if r["step"] == "metered"]
        if i == 0:  # resolved：恰 1 行 metered（加严面）
            assert steps == ["received", "judged", "metered"], rid
            assert len(metered) == 1 and \
                metered[0]["detail"] == {"event_type": "resolution"}, rid
        else:  # escalated/unresolved/denied：恒无 metered（逐位不变）
            assert "metered" not in steps, rid


def test_b_trace_endpoint_zero_regression(fresh):
    """对照冒烟：B 侧 trace 端点行为零回归（B trace 归 B 租户，A 凭据 404）。"""
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")
    _, raw0 = post(fresh, "/api/chat", token=agent1,
                   body={"session_id": None, "text": "我要退款"})
    b_rid = jbody(raw0)["request_id"]
    st, raw = get(fresh, f"/api/trace/{b_rid}", token=agent1)
    assert st == 200 and jbody(raw)["request_id"] == b_rid
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st2, raw2 = get(fresh, f"/api/trace/{b_rid}", token=ke)
    assert st2 == 404 and jbody(raw2)["error"]["code"] == "E_CROSS_TENANT"
