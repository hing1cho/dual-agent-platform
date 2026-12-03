"""网关 model 模式与 mock 端点测试（REF1 T10 自 test_gateway.py 纯文件切分：
全仓 files_over_400=0 体检判据，specs/refactor1-batch specs.md S3；断言/用例文本
逐条守恒零改动——切分=搬移不削弱，铁律 6）。

承载：mock 端点 HTTP 形状（OpenAI 兼容 POST /v1/chat/completions）+ server 级
model 模式（主服务+mock 端点子进程）+ 降级链与限流（S5/S6）+ 成本报表对账（S7）。
mock 端点子进程：127.0.0.1:8001 自起自停，try/finally 必杀，端口占用报错不换端口
（同 tests/helpers 规则，solutions/0005：探针 SO_REUSEADDR）。
"""
import datetime
import json
import os
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from scripts.mock_model_server import (  # noqa: E402
    COMPLETION_TOKENS_FIXED as completion_tokens_fixed,
    build_reply,
    compute_usage,
)
from tests.helpers import (  # noqa: E402
    BASE,
    audit_rows,
    login,
    mock_chat,
    post,
    reset_state,
    start_mock_server,
    start_server,
    stop_mock_server,
    stop_server,
)

MOCK_URL = "http://127.0.0.1:8001/v1"

# ============ HTTP 形状：OpenAI 兼容端点（子进程自起自停） ============

def test_mock_endpoint_openai_shape():
    proc = start_mock_server()
    try:
        text = "查一下 SO-1-001 的物流"
        resp = mock_chat(text)
        content = resp["choices"][0]["message"]["content"]
        # 回复确定性 + 合成标注（specs.md S2）
        assert build_reply(text) == content
        # 确定性 usage：prompt_tokens=输入字符数、completion_tokens=17
        assert resp["usage"]["prompt_tokens"] == len(text)
        assert resp["usage"]["completion_tokens"] == 17
        # OpenAI 兼容字段 + synthetic 标注
        assert resp["object"] == "chat.completion"
        assert resp["choices"][0]["finish_reason"] == "stop"
        assert resp["synthetic"] is True
    finally:
        stop_mock_server(proc)


# ============ T05：server 级 model 模式（主服务 + mock 端点子进程） ============

import json  # noqa: E402
import sqlite3  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE,
    audit_rows,
    login,
    post,
    reset_state,
    start_server,
    stop_server,
)

PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
CALLS = os.path.join(REPO_ROOT, "logs", "calls.jsonl")
TRACE = os.path.join(REPO_ROOT, "logs", "trace.jsonl")


def _set_mode(tenant_id, mode, fast=MOCK_URL, quality=MOCK_URL, rps=5):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute("UPDATE tenant_config SET gateway_mode=?, fast_base_url=?,"
                     " quality_base_url=?, rate_limit_rps=? WHERE tenant_id=?",
                     (mode, fast, quality, rps, tenant_id))
        conn.commit()
    finally:
        conn.close()


def _trace_row(rid):
    with open(TRACE, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row["request_id"] == rid:
                return row
    return None


def _calls_rows():
    if not os.path.exists(CALLS):
        return []
    with open(CALLS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _clear_logs():
    """隔离：清空 calls/trace（audit 由 reset_state 清）。"""
    for p in (CALLS, TRACE):
        if os.path.exists(p):
            os.remove(p)


def _fresh_model_env(monkeypatch):
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")  # 非真实凭据（design §1 演示值）


def test_model_mode_resolved_via_mock(monkeypatch):
    _fresh_model_env(monkeypatch)
    mock = start_mock_server()
    main = start_server()
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model")
        _set_mode("retail_demo_2", "rule_stand_in")
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款"})
        body = json.loads(raw.decode())
        # mode="model"、answer 含合成标注（specs.md S4）
        assert st == 200
        assert body["mode"] == "model"
        assert "合成演示数据" in body["answer"]
        assert body["status"] == "resolved"
        # calls.jsonl 恰 1 行（S7 形状，specs.md S7 verbatim：九键含 ts）
        rows = _calls_rows()
        assert len(rows) == 1
        r = rows[0]
        EXPECTED_CALL_KEYS = {"ts", "request_id", "tenant_id", "function", "tier",
                              "model", "prompt_tokens", "completion_tokens", "cost_cents"}
        assert set(r) == EXPECTED_CALL_KEYS, f"calls 行键集合应为九键 S7 形状，实际={set(r)}"
        # ts 为 ISO8601 本地时间字符串（契约 §3 口径；与审计/trace 同口径：astimezone+milliseconds）
        _ts = r["ts"]
        assert isinstance(_ts, str), "ts 必须为字符串"
        datetime.datetime.fromisoformat(_ts)  # 非法 ISO8601 会抛 ValueError
        assert r["tenant_id"] == "retail_demo_1" and r["function"] == "chat"
        assert isinstance(r["cost_cents"], int)
        # trace 行：answer_source=model、gateway 子 span usage/cost 填实（C02）
        tr = _trace_row(body["request_id"])
        assert tr["answer_source"] == "model"
        gw = [s for s in tr["spans"] if s["name"].startswith("gateway:")]
        assert len(gw) == 1 and gw[0]["name"] == "gateway:model"
        d = gw[0]["detail"]
        assert d["mode"] == "model" and d["model"] == "fast"
        assert d["degraded"] is False and d["degrade_reason"] is None
        assert d["usage"]["prompt_tokens"] > 0 and d["usage"]["completion_tokens"] == 17
        assert isinstance(d["cost_cents"], int)
    finally:
        stop_server(main)
        stop_mock_server(mock)


def test_model_mode_block_hit_skips_model(monkeypatch):
    """判定铁律不变：model 模式下 block 命中仍 escalated+block_answer，不调模型（S4）。"""
    _fresh_model_env(monkeypatch)
    mock = start_mock_server()
    main = start_server()
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model")
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "商品已使用还要退款"})
        body = json.loads(raw.decode())
        assert st == 200
        assert body["status"] == "escalated"
        assert "拦截" in body["answer"]  # block_answer 原文（不渲染模型答案）
        assert _calls_rows() == []  # calls 0 行
        tr = _trace_row(body["request_id"])
        assert tr["answer_source"] == "rule_stand_in"  # 答案来源仍=规则
        gw = [s for s in tr["spans"] if s["name"].startswith("gateway:")]
        # S4：未发起调用的情形如实标注——span 记 mode="model"、model:null、degraded:false
        assert gw[0]["name"] == "gateway:model"
        assert gw[0]["detail"]["mode"] == "model"
        assert gw[0]["detail"]["model"] is None and gw[0]["detail"]["degraded"] is False
    finally:
        stop_server(main)
        stop_mock_server(mock)


def test_model_mode_unresolved_skips_model(monkeypatch):
    """模型模式下无关输入 → unresolved；答案层零模型调用（function='reply' 恒 0 行）。
    决策位（function='decision'）允许调用——2026-12「效果优先改造计划-v3」新契约：
    弱信号/unresolved 走 decide_by_model（模型在规则答不上来的地方介入）。
    （2026-12-03 作品集形态批：随行为变更同步修正测试；原断言 _calls_rows()==[]
    属旧契约，December 批次改链路时未同步，经取证定性后按新契约修正。）"""
    _fresh_model_env(monkeypatch)
    mock = start_mock_server()
    main = start_server()
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model")
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "qwertyuiop 完全无关输入"})
        body = json.loads(raw.decode())
        assert st == 200 and body["status"] == "unresolved"
        rows = _calls_rows()
        assert [r for r in rows if r.get("function") == "reply"] == []
        assert all(r.get("function") in ("decision", "reply") for r in rows)
    finally:
        stop_server(main)
        stop_mock_server(mock)


# ============ T06：降级链与限流（specs.md S5/S6） ============

DEAD_URL = "http://127.0.0.1:9/v1"  # 不存在端口（design §5 故障注入方式）


def test_degrade_all_down_falls_back_to_stand_in(monkeypatch):
    """fast/quality 端点全不可达 → 规则替身答案可交付，degraded=true 留痕不静默（S5）。"""
    _fresh_model_env(monkeypatch)
    main = start_server()
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model", fast=DEAD_URL, quality=DEAD_URL)
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        body = json.loads(raw.decode())
        assert st == 200 and body["status"] == "resolved"
        assert body["mode"] == "rule_stand_in"  # 全败 → 替身（SEC1 S2=点名订单）
        assert "已为您登记退款诉求" in body["answer"]  # 规则替身答案（查库渲染）
        assert _calls_rows() == []  # 无成功调用无成本行
        tr = _trace_row(body["request_id"])
        gw = [s for s in tr["spans"] if s["name"].startswith("gateway:")]
        d = gw[0]["detail"]
        assert d["degraded"] is True and d["degrade_reason"] == "E_UPSTREAM_MODEL"
        assert gw[0]["status"] == "degraded"  # trace 留痕
        # 计量语义不受降级影响（S5：degraded 不影响 billable）
        assert body["billable"] is True
        rows = [r for r in audit_rows() if r["request_id"] == body["request_id"]]
        # D9 接线（契约 §6 例外一）：退款降级路径仍走执行器→4 行
        assert [r["step"] for r in rows] == ["received", "judged", "refund", "metered"]
    finally:
        stop_server(main)


def test_degrade_quality_reachable_answer_from_quality(monkeypatch):
    """fast 败 → quality 成功：mode=model、degraded=true reason 记 fast 失败码（S5）。"""
    _fresh_model_env(monkeypatch)
    mock = start_mock_server()
    main = start_server()
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model", fast=DEAD_URL, quality=MOCK_URL)
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        body = json.loads(raw.decode())
        assert st == 200 and body["status"] == "resolved"
        assert body["mode"] == "model"
        assert "MOCK-REPLY" in body["answer"] and "合成演示数据" in body["answer"]
        rows = _calls_rows()
        assert len(rows) == 1 and rows[0]["tier"] == "quality"  # 降级后经 quality 档
        tr = _trace_row(body["request_id"])
        gw = [s for s in tr["spans"] if s["name"].startswith("gateway:")]
        d = gw[0]["detail"]
        assert d["degraded"] is True and d["degrade_reason"] == "E_UPSTREAM_MODEL"
        assert d["model"] == "quality"
    finally:
        stop_server(main)
        stop_mock_server(mock)


def test_key_unset_goes_straight_to_stand_in(monkeypatch):
    """key 环境变量未设 → 直接 stand_in，reason=key_ref_unset，不崩溃（design §1/S5）。"""
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    mock = start_mock_server()
    main = start_server()
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "model")  # mock 可达但 key 未设
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        body = json.loads(raw.decode())
        assert st == 200 and body["status"] == "resolved"
        assert body["mode"] == "rule_stand_in"
        assert "已为您登记退款诉求" in body["answer"]
        assert _calls_rows() == []  # 未发起调用
        tr = _trace_row(body["request_id"])
        gw = [s for s in tr["spans"] if s["name"].startswith("gateway:")]
        d = gw[0]["detail"]
        assert d["degraded"] is True and d["degrade_reason"] == "key_ref_unset"
    finally:
        stop_server(main)
        stop_mock_server(mock)


def test_rate_limit_429_and_tenant_independence(monkeypatch):
    """超 rps → 429 E_RATE_LIMIT 包络；另一租户独立不受影响；429 无审计无 trace（S6）。"""
    _fresh_model_env(monkeypatch)
    mock = start_mock_server()
    main = start_server()
    try:
        reset_state()
        _clear_logs()
        _set_mode("retail_demo_1", "rule_stand_in", rps=2)
        _set_mode("retail_demo_2", "rule_stand_in", rps=5)
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")
        t2 = login(BASE, "agent_2", "Agent-Demo-2026")
        audit_before = len(audit_rows())
        statuses = []
        # rps=2：第 3 条同窗内触发；SEC1 T02 订单级守卫→两条成功用不同订单
        t1_texts = ("我要退款 订单 SO-1-001", "我要退款 订单 SO-1-002",
                    "我要退款 订单 SO-1-003")
        for i in range(3):
            st, raw = post(BASE, "/api/chat", token=t1,
                           body={"session_id": None, "text": t1_texts[i]})
            statuses.append(st)
        assert statuses == [200, 200, 429]
        err = json.loads(raw.decode())["error"]
        assert err["code"] == "E_RATE_LIMIT"
        rid = err["request_id"]
        # 429 不写审计/trace（S6 口径）
        assert all(r["request_id"] != rid for r in audit_rows())
        assert _trace_row(rid) is None
        # 另一租户不受影响（独立租户库，SO-2-001 同形态合法）
        st2, raw2 = post(BASE, "/api/chat", token=t2,
                         body={"session_id": None, "text": "我要退款 订单 SO-2-001"})
        assert st2 == 200 and json.loads(raw2.decode())["status"] == "resolved"
        # D9 接线（契约 §6 例外一，CHANGE-PLAN-M3-ADJ-v1 C03 登记）：退款成功路径 4 行
        assert len(audit_rows()) == audit_before + 8 + 4  # tenant1 2 成功×4 行 + tenant2 4 行（429 无行）
    finally:
        stop_server(main)
        stop_mock_server(mock)


# ============ T07：成本报表对账（F-02 ≤5% 判据，S7） ============

def test_cost_report_total_matches_calls_log():
    import subprocess
    from scripts.cost_report import aggregate, load_calls
    rows = load_calls(os.path.join(REPO_ROOT, "logs", "calls.jsonl"))
    agg = aggregate(rows)
    report_total = sum(c["cost_cents"] for c in agg.values())
    recomputed = sum(r.get("cost_cents") or 0 for r in rows)
    assert report_total == recomputed  # 确定性实现误差 0%（判据 ≤5%）
    # 报表头含合成标注
    out = subprocess.run([sys.executable, os.path.join("scripts", "cost_report.py")],
                         cwd=REPO_ROOT, capture_output=True, text=True).stdout
    assert "合成演示数据" in out
