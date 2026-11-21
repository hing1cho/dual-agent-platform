"""安全层前置与三段式接入测试（B-S6 specs.md S1/S2 / design §4）。

S1 安全层铁律：escalation/block 关键词规则匹配先于三段式路由执行，模型零参与
（结构断言：安全层所在模块 judge.py 不 import 网关/litellm；行为断言：model 模式
block 文本仍 escalated+block_answer，calls 0 行——与 B-S4 frozen 口径逐字一致）。
S2 接入：FAQ 直答带引用（规则定段=非模型判定）；task/fallback 路径与既有行为
逐字一致（零回归）；judged trace 主 span detail 增 segment 字段（契约 §6 加字段，
审计 3 行不变式零改动）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apps.service.judge import judge, load_pack, safety_check  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE,
    audit_rows,
    jbody,
    login,
    post,
    reset_state,
    start_mock_server,
    start_server,
    stop_mock_server,
    stop_server,
)

PACK_PATH = os.path.join("apps", "service", "packs", "retail_aftersales.json")
TRACE_PATH = os.path.join("logs", "trace.jsonl")
CALLS_PATH = os.path.join("logs", "calls.jsonl")
PLATFORM_DB = os.path.join("data", "tenants", "platform.db")
FALLBACK_ANSWER = "这个问题我还答不上来（合成演示，规则替身未命中）。已记录，后续可转人工。"


def trace_rows(rid=None):
    if not os.path.exists(TRACE_PATH):
        return []
    with open(TRACE_PATH, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    if rid is None:
        return rows
    return [r for r in rows if r["request_id"] == rid]


def calls_rows():
    if not os.path.exists(CALLS_PATH):
        return []
    with open(CALLS_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _clear_logs():
    for p in (TRACE_PATH, CALLS_PATH, os.path.join("logs", "audit.jsonl")):
        if os.path.exists(p):
            os.remove(p)


def _set_mode(tenant_id, mode):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute("UPDATE tenant_config SET gateway_mode=? WHERE tenant_id=?",
                     (mode, tenant_id))
        conn.commit()
    finally:
        conn.close()


def _main_spans(row):
    return [sp for sp in row["spans"] if ":" not in sp["name"]]


def _judged_main(row):
    return [sp for sp in _main_spans(row) if sp["step"] == "judged"][0]


# ============ 结构断言（S1：安全层模型零参与） ============

def test_safety_module_never_imports_gateway_or_model():
    """结构断言：安全层模块（judge.py）不 import 网关/litellm/模型生成。"""
    src = open(os.path.join("apps", "service", "judge.py"), encoding="utf-8").read()
    assert "litellm" not in src
    assert "gateway" not in src
    assert "model_generate" not in src


def test_safety_check_matches_judge_hit_shape(db):
    """safety_check 命中形状与 judge() 四级判定逐字一致（hits 含前置 miss 行）。"""
    pack = load_pack(PACK_PATH)
    for text in ("我要投诉", "我要退这个已拆封的商品"):
        assert safety_check(text, pack) == judge(text, pack, db)


def test_safety_check_miss_returns_none(db):
    pack = load_pack(PACK_PATH)
    for text in ("我要退款", "今天天气如何", "能发顺丰吗"):
        assert safety_check(text, pack) is None


@pytest.fixture()
def db():
    reset_state()
    conn = sqlite3.connect(os.path.join("data", "tenants", "retail_demo_1.db"))
    yield conn
    conn.close()


# ============ 行为断言（E2E，server 级） ============

def test_block_text_model_mode_no_model_call_no_classify(monkeypatch):
    """S1：model 模式 block 命中→escalated+block_answer，零模型调用（含路由分类）。"""
    monkeypatch.setenv("MODEL_API_KEY", "DEMO-KEY-B6")  # 非真实凭据（演示值）
    reset_state()
    _clear_logs()
    _set_mode("retail_demo_1", "model")
    mock = start_mock_server()
    main = start_server()
    try:
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退这个已拆封的商品"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "escalated"
        assert "拦截" in body["answer"] and body["billable"] is False
        assert calls_rows() == []  # 模型零参与（答案生成+路由分类均零调用）
        rows = [r for r in audit_rows() if r["request_id"] == body["request_id"]]
        assert [r["step"] for r in rows] == ["received", "judged", "responded"]  # 3 行不变式
        tr = trace_rows(body["request_id"])[0]
        blk = [sp for sp in tr["spans"] if sp["name"] == "judge:block"][0]
        assert blk["detail"]["hit"] is True and blk["detail"]["keyword"] == "拆封"
        # 安全层先于路由：路由未执行 → judged 主 span segment=null
        assert _judged_main(tr)["detail"]["segment"] is None
        assert _judged_main(tr)["detail"]["pack_version"]
        # 与 B-S4 frozen 口径一致：gateway 子 span mode=model、model=null
        gw = [sp for sp in tr["spans"] if sp["name"].startswith("gateway:")][0]
        assert gw["name"] == "gateway:model" and gw["detail"]["model"] is None
    finally:
        stop_server(main)
        stop_mock_server(mock)


def test_faq_direct_answer_with_citation():
    """S2 段1：FAQ 直答带引用；规则定段=非模型判定；计费与审计语义不变。"""
    reset_state()
    _clear_logs()
    main = start_server()
    try:
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "能发顺丰吗"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "resolved" and body["billable"] is True
        assert body["segment"] == "faq"
        assert "顺丰到付" in body["answer"] and "合成演示数据" in body["answer"]
        assert "非模型判定" in body["answer"]  # 铁律 9：规则定段标注
        assert body["citations"][0]["doc_id"] == "KB-1-006"
        rows = [r for r in audit_rows() if r["request_id"] == body["request_id"]]
        assert [r["step"] for r in rows] == ["received", "judged", "metered"]
        assert rows[1]["detail"] == {"status": "resolved", "intent": "faq"}  # 审计形状零改动
        tr = trace_rows(body["request_id"])[0]
        assert _judged_main(tr)["detail"]["segment"] == "faq"
        assert _judged_main(tr)["detail"]["intent"] == "faq"
    finally:
        stop_server(main)


def test_task_and_fallback_paths_byte_identical():
    """S2 零回归：task/fallback 路径答案、审计、计量与既有行为逐字一致。"""
    reset_state()
    _clear_logs()
    main = start_server()
    try:
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        body = jbody(raw)
        assert body["status"] == "resolved" and body["segment"] == "task"
        assert body["answer"].startswith("已为您登记退款诉求")  # SEC1 S2=点名订单渲染
        assert "SO-1-001" in body["answer"] and body["billable"] is True
        rid_task = body["request_id"]
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "今天天气如何"})
        body = jbody(raw)
        assert body["status"] == "unresolved" and body["segment"] is None
        assert body["answer"] == FALLBACK_ANSWER  # fallback 文案逐字一致
        assert body["billable"] is False
        rid_fb = body["request_id"]
        t_task = trace_rows(rid_task)[0]
        t_fb = trace_rows(rid_fb)[0]
        assert _judged_main(t_task)["detail"]["segment"] == "task"
        assert _judged_main(t_fb)["detail"]["segment"] is None
        # task 路径 judge 子 span 形状零改动（frozen：detail 键集合）
        intent_span = [sp for sp in t_task["spans"] if sp["name"] == "judge:intent"][0]
        assert set(intent_span["detail"]) == {"hit", "keyword", "intent"}
    finally:
        stop_server(main)


def test_judged_span_segment_field_evolution():
    """契约 §6 演进规则：judged 主 span 只加字段不改既有字段（status/intent/pack_version）。"""
    reset_state()
    _clear_logs()
    main = start_server()
    try:
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款"})
        tr = trace_rows(jbody(raw)["request_id"])[0]
        detail = _judged_main(tr)["detail"]
        assert set(detail) == {"status", "intent", "pack_version", "segment"}  # 只加 segment
    finally:
        stop_server(main)


# ============ B-S6 T04：RAG 数字核验（FR-B04/S3） ============

def test_rag_answer_numbers_trace_to_fragments():
    """S3 全溯源：RAG 回答的数字来自检索片段（政策条款"满 99 元包邮"）→
    校验通过可交付（status=resolved 即溯源校验已通过的机器证据）。"""
    reset_state()
    _clear_logs()
    main = start_server()
    try:
        token = login(BASE, "agent_1", "Agent-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "包邮门槛"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "resolved" and body["segment"] == "rag"
        assert "99" in body["answer"] and "满 99 元包邮" in body["answer"]
        assert "KB-1-035" in body["answer"]
        assert "合成演示数据" in body["answer"] and "非模型判定" in body["answer"]
        assert body["billable"] is True
        assert body["citations"][0]["doc_type"] == "policy"
    finally:
        stop_server(main)


def test_rag_tampered_number_downgrades_not_silent(db):
    """S3 篡改降级：模型/检索外数字→finalize 降级 fallback（校验不可旁路）。

    E2E 篡改路径说明：mock 端点回复=片段前缀回显，数字天然可溯源，无法构造
    篡改注入；故按 design §3 在进程内以 finalize_answer（chat 出口同函数）取证。
    """
    import apps.service.routers.chat as chat_mod
    from base.orders.service import collect_verification_sources
    from base.security.validate import collect_sources
    fragment = "第一条 满 99 元包邮。"  # 检索片段（合法来源）
    # 来源形状=chat 出口真实调用：collect_sources ∪ 检索片段，extra=核验服务集合
    sources = collect_sources(db, load_pack(PACK_PATH)) | {fragment}
    extra = collect_verification_sources(db)
    tampered = f"根据知识库：{fragment}超时赔付 888 元（合成演示数据）。"
    out = chat_mod.finalize_answer(tampered, sources, FALLBACK_ANSWER,
                                   sources_extra=extra)
    assert out == FALLBACK_ANSWER  # 降级、不静默
    ok = f"根据知识库：{fragment}（引用 KB-1-035 v1#001，合成演示数据）。"
    assert chat_mod.finalize_answer(ok, sources, FALLBACK_ANSWER,
                                    sources_extra=extra) == ok  # 零误伤
