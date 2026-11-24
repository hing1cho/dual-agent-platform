"""B-S14 T03 多轮接线+trace（护栏 3 铁律：route/judge/safety 签名与语义零改动）。

授权链=CHANGE-PLAN-B14-L1-v1+specs/b-s14-multiturn specs.md S3/design §3/tasks T03。
口径：
- model_generate 增可选 history=None：None=既有单条 user 行为逐字；非 None=
  messages=[...窗口轮, 当前 user]（role 交替，经 _model_call messages= 通路）；
- 注入点=RAG 段（_rag_segment model 分支）+task/兜底段（reply resolved-model 分支）
  ——proposal「已 resolved 的 RAG/task 答复生成段」口径（design §3 只列 _rag_segment
  为其中之一；task 段补齐=包内不一致如实登记 D-T03-1 交审计定性）；
- 判定只看当前 text：route/judge/safety 签名与语义零改动（结构断言+反题逐位）；
- context_turns=judged 主 span detail 条件字段（仅 mode=model+resolved+窗口非空+
  answer_source=model；审计 judged 行零改动=契约 §6 judged 键集不受影响）。
"""
import inspect
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    BASE, jbody, login, post, reset_state, start_server, stop_server,
)
from tests.test_gateway_model import (  # noqa: E402  既有 mock 形状复用（零改动）
    MOCK_URL, _set_mode, _trace_row, _clear_logs,
)
from tests.helpers import start_mock_server, stop_mock_server  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def main_server():
    """rule 模式 e2e 用普通主服务（无 mock/key 需求；模块级起停复用）。"""
    proc = start_server()
    yield BASE
    stop_server(proc)


def _model_env_and_servers(monkeypatch):
    """monkeypatch 先设 key、再起 mock 端点与主服务（子进程 env 继承；
    test_gateway_model 同款起停纪律：try/finally 必杀）。返回 (mock, main)。"""
    from tests.test_gateway_model import _fresh_model_env
    _fresh_model_env(monkeypatch)
    mock = start_mock_server()
    main = start_server()
    return mock, main


# ============ 护栏 3：判定签名与语义零改动（结构断言） ============

def test_judge_route_safety_signatures_unchanged():
    """route/judge/safety_check 签名参数名与顺序逐字钉死（护栏 3）。"""
    from base.dialogue.router import route
    from apps.service.judge import judge, safety_check
    assert list(inspect.signature(route).parameters) == [
        "text", "db", "pack", "mode", "request_id", "tenant_id", "config"]
    assert list(inspect.signature(judge).parameters) == ["text", "pack", "db"]
    assert list(inspect.signature(safety_check).parameters) == ["text", "pack"]
    # B-S14 加参=只增不减：gateway/reply/model_generate/_model_call 增可选形参
    import base.gateway.gateway as gwmod
    rp = list(inspect.signature(gwmod.reply).parameters)
    assert rp[:8] == ["request_id", "tenant_id", "config", "text", "pack", "db",
                      "trace", "judge_fn"] and rp[8] == "history"
    mg = list(inspect.signature(gwmod.model_generate).parameters)
    assert mg[:7] == ["request_id", "tenant_id", "config", "system", "user_prompt",
                      "function", "validator"] and mg[7:] == ["judge_fn", "history"]
    mc = list(inspect.signature(gwmod._model_call).parameters)
    assert mc[:8] == ["tier", "base_url", "prompt", "tenant_id", "request_id",
                      "api_key", "system", "temperature"] and mc[8:] == ["function", "messages"]


def test_route_judge_sources_zero_model_touch():
    """判定源码零模型参与（既有守卫同族；护栏 3 机器判据）。"""
    router_src = open(os.path.join(REPO, "base", "dialogue", "router.py"),
                      encoding="utf-8").read()
    judge_src = open(os.path.join(REPO, "apps", "service", "judge.py"),
                     encoding="utf-8").read()
    assert "model_generate" not in judge_src
    assert "assemble_window" not in judge_src and "assemble_window" not in router_src


# ============ model_generate history 加参（缺省零改动/非 None 多轮） ============

def test_model_generate_history_default_none_verbatim(monkeypatch):
    """history 缺省 None：user_prompt 通路逐字（既有行为）。"""
    import base.gateway.gateway as gw
    captured = {}

    def fake_call(tier, base_url, prompt, tenant_id, request_id, api_key=None,
                  system=None, temperature=None, function="chat", messages=None):
        captured.update(prompt=prompt, system=system, messages=messages)
        return "答案", {"prompt_tokens": 1, "completion_tokens": 1}, 1

    monkeypatch.setattr(gw, "_model_call", fake_call)
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-TEST-KEY")
    config = {"gateway_mode": "model", "api_key_ref": "MODEL_API_KEY",
              "fast_base_url": MOCK_URL}
    r = gw.model_generate("req-x", "t", config, system="SYS", user_prompt="U",
                          function="router_rag")
    assert r["ok"] is True
    assert captured["prompt"] == "U" and captured["messages"] is None


def test_model_generate_history_builds_multiturn_messages(monkeypatch):
    """history 非 None：messages=[...窗口轮, 当前 user]（role 交替）。"""
    import base.gateway.gateway as gw
    captured = {}

    def fake_call(tier, base_url, prompt, tenant_id, request_id, api_key=None,
                  system=None, temperature=None, function="chat", messages=None):
        captured.update(prompt=prompt, system=system, messages=messages)
        return "答案", {"prompt_tokens": 1, "completion_tokens": 1}, 1

    monkeypatch.setattr(gw, "_model_call", fake_call)
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-TEST-KEY")
    config = {"gateway_mode": "model", "api_key_ref": "MODEL_API_KEY",
              "fast_base_url": MOCK_URL}
    hist = [{"turn_seq": 1, "role": "user", "text": "问1"},
            {"turn_seq": 1, "role": "assistant", "text": "答1"}]
    r = gw.model_generate("req-x", "t", config, system="SYS", user_prompt="U2",
                          function="router_rag", history=hist)
    assert r["ok"] is True
    msgs = captured["messages"]
    assert [(m["role"], m["content"]) for m in msgs] == [
        ("system", "SYS"), ("user", "问1"), ("assistant", "答1"), ("user", "U2")]


def test_model_generate_history_not_mutated(monkeypatch):
    """history 列表不被装配器原地修改（纯函数边界）。"""
    import base.gateway.gateway as gw
    monkeypatch.setattr(gw, "_model_call",
                        lambda *a, **k: ("答案", {"prompt_tokens": 1,
                                                 "completion_tokens": 1}, 1))
    config = {"gateway_mode": "model", "api_key_ref": None,
              "fast_base_url": MOCK_URL}
    hist = [{"turn_seq": 1, "role": "user", "text": "问1"}]
    import copy
    snapshot = copy.deepcopy(hist)
    gw.model_generate("req-x", "t", config, system="S", user_prompt="U",
                      history=hist)
    assert hist == snapshot


# ============ 注入点接线（RAG 段 model 分支） ============

def _fake_route_result():
    return {"segment": "rag", "router_mode": "rules", "task_signal": None,
            "degraded": False, "citations": [],
            "retrieval_hits": [{"doc_id": "D-1", "version": "v1", "seq": 1,
                                "doc_title": "退货政策",
                                "text": "退货政策：7 天无理由（合成演示数据）",
                                "score": 0.9}]}


def test_rag_segment_passes_window_when_model_mode(monkeypatch):
    """mode=model：_rag_segment 装配窗口传入 model_generate。"""
    import apps.service.routers.chat_segments as seg
    captured = {}

    def fake_gen(request_id, tenant_id, config, system=None, user_prompt=None,
                 function="chat", history=None):
        captured.update(history=history)
        return {"ok": True, "answer": "基于片段答案", "parsed": None,
                "tier": "fast", "model": "fast", "degraded": False,
                "degrade_reason": None,
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
                "cost_cents": 1}

    monkeypatch.setattr(seg, "model_generate", fake_gen)
    hist = [{"turn_seq": 1, "role": "user", "text": "问1"},
            {"turn_seq": 1, "role": "assistant", "text": "答1"}]
    result, fragments = seg._rag_segment("req-x", "retail_demo_1",
                                         {"gateway_mode": "model"}, "model",
                                         "那另一件呢", _fake_route_result(),
                                         window=hist)
    assert captured["history"] == hist
    assert result["answer_source"] == "model"


def test_rag_segment_rule_mode_window_ignored(monkeypatch):
    """mode=rule_stand_in：模型零调用（窗口不触发多轮——护栏 3 门控）。"""
    import apps.service.routers.chat_segments as seg
    called = []

    def fake_gen(*a, **k):
        called.append(k)
        raise AssertionError("rule 模式不得调模型")

    monkeypatch.setattr(seg, "model_generate", fake_gen)
    hist = [{"turn_seq": 1, "role": "user", "text": "问1"}]
    result, fragments = seg._rag_segment("req-x", "retail_demo_1",
                                         {"gateway_mode": "rule_stand_in"},
                                         "rule_stand_in", "那另一件呢",
                                         _fake_route_result(), window=hist)
    assert called == []
    assert result["answer_source"] == "rule_stand_in"


# ============ e2e：mode 门控/安全层反题逐位/context_turns 条件字段 ============

def _chat(token, text, session_id=None):
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": session_id, "text": text})
    return st, jbody(raw)


def test_multiturn_model_mode_context_turns_in_trace(monkeypatch):
    """mode=model 两轮（rag→rag 命中）：judged 主 span detail 带 context_turns=[1]。"""
    mock, main = _model_env_and_servers(monkeypatch)
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model")
        _set_mode("retail_demo_2", "rule_stand_in")
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, r1 = _chat(token, "退货政策是什么")
        assert st == 200 and r1["status"] == "resolved"
        # 第二轮同 session RAG 命中（超期退货 KB-1-025 同族）→ resolved 经模型
        # 生成且窗口非空 → context_turns=[1]（第一轮问答对）
        st, r2 = _chat(token, "超过 7 天还能退吗", session_id=r1["session_id"])
        assert st == 200 and r2["status"] == "resolved"
        tr = _trace_row(r2["request_id"])
        judged_main = [s for s in tr["spans"]
                       if s["step"] == "judged" and s["name"] == "judged"][0]
        assert judged_main["detail"]["context_turns"] == [1]
        # 审计 judged 行零改动（detail 无 context_turns）
        from tests.helpers import audit_rows
        jrow = [r for r in audit_rows()
                if r["request_id"] == r2["request_id"] and r["step"] == "judged"][0]
        assert "context_turns" not in jrow["detail"]
    finally:
        stop_mock_server(mock)
        stop_server(main)


def test_single_turn_no_context_turns_key(monkeypatch):
    """单轮/缺省路径零改动：judged 主 span detail 无 context_turns 键。"""
    mock, main = _model_env_and_servers(monkeypatch)
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model")
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, r1 = _chat(token, "退货政策是什么")
        assert st == 200
        tr = _trace_row(r1["request_id"])
        judged_main = [s for s in tr["spans"]
                       if s["step"] == "judged" and s["name"] == "judged"][0]
        assert "context_turns" not in judged_main["detail"]
    finally:
        stop_mock_server(mock)
        stop_server(main)


def test_safety_block_multiturn_byte_identical_to_l0(main_server):
    """安全层反题：多轮上下文在场 + block 词 → escalated 逐字=L0 基线（护栏 3）。"""
    reset_state()
    token = login(BASE, "admin_1", "Admin-Demo-2026")
    # 先造一轮历史（多轮在场）
    st, r1 = _chat(token, "订单 SO-1-001 到哪了")
    assert st == 200
    # 带历史的第二轮触发 block 词
    st, r2 = _chat(token, "我要退这个已拆封的商品", session_id=r1["session_id"])
    # L0 基线：无历史的同文本
    st, l0 = _chat(token, "我要退这个已拆封的商品")
    assert st == 200 and r2["status"] == "escalated" and l0["status"] == "escalated"
    # 逐位一致（答案/计费/segment；request_id/session 除外）
    assert r2["answer"] == l0["answer"]
    assert r2["segment"] == l0["segment"] and r2["billable"] == l0["billable"]


def test_rule_mode_multiturn_zero_change(main_server):
    """rule_stand_in 模式：第二轮行为与 L0 逐位一致（多轮不触发——S3 第二条）。"""
    reset_state()
    token = login(BASE, "admin_1", "Admin-Demo-2026")
    st, r1 = _chat(token, "退货政策是什么")
    st, r2 = _chat(token, "那另一件呢", session_id=r1["session_id"])
    st, l0 = _chat(token, "那另一件呢")
    assert r2["status"] == l0["status"] and r2["answer"] == l0["answer"]
    assert r2["mode"] == "rule_stand_in" and l0["mode"] == "rule_stand_in"


# ============ F-1 隐私护栏 4（b14-audit-fix T1 / AUDIT Important-1） ============

def test_history_pii_not_in_model_messages(monkeypatch):
    """上一轮含手机号 → gateway messages 不含 13812345678 原文（原文不进模型请求）。

    照抄 AUDIT §四 Important-1 复现结构：fake 替换 gw._model_call 捕获 messages，
    调 gw.model_generate(..., history=w)，断言 messages 中无原文 PII。
    """
    import base.gateway.gateway as gw
    from base.dialogue.window import assemble_window

    hist = [
        {"id": 1, "session_id": "s1", "role": "user",
         "text": "我的手机号 13812345678，订单号 SO-1-001 怎么退",
         "created_at": "2026-01-01T00:00:01"},
        {"id": 2, "session_id": "s1", "role": "assistant",
         "text": "订单 SO-1-001 已发货（合成演示数据）",
         "created_at": "2026-01-01T00:00:02"},
    ]
    w = assemble_window(hist, "s1")
    captured = {}

    def fake(tier, base_url, prompt, tenant_id, request_id, api_key=None,
             system=None, temperature=None, function="chat", messages=None):
        captured["messages"] = messages
        return "答", {"prompt_tokens": 1, "completion_tokens": 1}, 1

    monkeypatch.setattr(gw, "_model_call", fake)
    monkeypatch.setenv("MODEL_API_KEY", "DUMMY")
    cfg = {"gateway_mode": "model", "api_key_ref": "MODEL_API_KEY",
           "fast_base_url": "http://127.0.0.1:1"}
    gw.model_generate("r", "t", cfg, system="SYS", user_prompt="问题：那价格呢",
                      function="router_rag", history=w)
    msgs = captured["messages"]
    blob = json.dumps(msgs, ensure_ascii=False)
    assert "13812345678" not in blob, "手机号原文不得进入模型 messages"
    assert "***" in blob, "手机号应被替换为 ***"
    assert "SO-1-001" in blob, "订单号非 PII 不得被误脱敏"
