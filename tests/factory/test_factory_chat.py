"""T03 config-only 薄场景包正式化+chat-lite 测试（specs/a-m1-skeleton specs.md S4/S1，TDD 先写先红）。

- S4：machining_query.json（platform=factory，E6 校验；schema v1 全槽位；synthetic=1
  铁律 1；工厂自持注册表；控制面零改动=新文件+接线=新增非改判定）；
- 四级判定同构证明（D-A3）：judge_lite（独立实现）×apps.service.judge（B 判定主干）
  同一 pack 输入对拍——status/answer/intent/hits 全等（A 包模板零占位符，B 渲染层
  不触库，db=None 安全）；四级顺序铁律 escalation→block→intent→fallback 穷举；
- S1 chat-lite：intents config 回答/escalated/fallback/合成标注；A chat 计量接线
  （A M4-1 T08 严格化同步，specs/a-m4-1-cpq S9+CHANGE-PLAN-A4-CPQ-v1 ②：D-A2
  零计量裁定解除=方案 B 双事件——pack resolved→metered(resolution) 恰 3 行
  received→judged→metered+billable=true；escalated/unresolved 恒 responded
  恒无 metered 逐位不变）。

判定主干 apps/service/judge.py 零 diff：本文件只读它做对拍，不改它（守护断言在
tests/contract 与 protected 基线）。
"""
import glob
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from apps.factory.judge_lite import judge as lite_judge  # noqa: E402
from apps.service.judge import judge as b_judge  # 四级同构对拍（只读，零改动）  # noqa: E402
from base.packs.loader import LoadError, load_pack, resolve_pack_path  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state, start_server,
    stop_server,
)

FACTORY_REGISTRY = os.path.join(REPO_ROOT, "apps", "factory", "packs", "registry.json")
A_PACK_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs", "machining_query.json")

# 四级顺序铁律穷举（docs/solutions/0003；任何场景包不得重排）——对拍共用 torture 包
# （模板零占位符：B 渲染层不触库，db=None 安全；占位符渲染属 B 侧行为，对拍只证判定同构）
TORTURE_PACK = {
    "platform": "factory",
    "scenario": "torture",
    "pack_version": "1.0.0",
    "synthetic": True,
    "escalation_keywords": ["转人工", "投诉"],
    "escalation_answer": "E-ANS",
    "block_keywords": ["机密", "违禁"],
    "block_answer": "B-ANS",
    "intents": [
        {"name": "i1", "keywords": ["图纸", "查询"], "answer_template": "A1"},
        {"name": "i2", "keywords": ["工艺"], "answer_template": "A2"},
    ],
    "fallback_status": "unresolved",
    "fallback_answer": "F-ANS",
}

ISO_CASES = [
    # (text, 期望 status, 期望 intent)
    ("请转人工", "escalated", None),          # escalation 命中优先于一切
    ("我要投诉", "escalated", None),
    ("这是机密内容", "escalated", None),      # block 命中→escalated，不渲染意图模板
    ("图纸查询", "resolved", "i1"),           # intent 按数组序首中
    ("工艺参数呢", "resolved", "i2"),
    ("图纸和机密都要", "escalated", None),    # escalation 优先于 block（两者都在文本中）
    ("机密图纸", "escalated", None),          # block 优先于 intent（block 前置）
    ("随便聊聊", "unresolved", None),         # fallback 终态
]


def _norm_hits(hits):
    return [{k: h[k] for k in ("layer", "hit", "keyword", "intent")} for h in hits]


# ---------- S4：pack 正式化（E6/schema v1/工厂注册表） ----------


def test_factory_pack_registered_and_loads():
    """工厂注册表解析+底座加载器 E6 正向（expect_platform=factory）。"""
    with open(FACTORY_REGISTRY, encoding="utf-8") as f:
        registry = json.load(f)
    assert registry["machining_query"] == os.path.join("apps", "factory", "packs",
                                                       "machining_query.json")
    assert resolve_pack_path("machining_query", registry_path=FACTORY_REGISTRY) == \
        os.path.join("apps", "factory", "packs", "machining_query.json")
    pack = load_pack(A_PACK_PATH, expect_platform="factory")
    assert pack["platform"] == "factory"
    assert pack["scenario"] == "machining_query"
    assert pack["pack_version"] == "1.0.0"
    assert pack["synthetic"] is True


def test_factory_pack_schema_v1_all_slots():
    """schema v1 全槽位（含判定链消费的答案槽位）+合成标注入答案（铁律 1）。"""
    pack = load_pack(A_PACK_PATH, expect_platform="factory")
    for key in ("escalation_answer", "block_answer", "fallback_status", "fallback_answer"):
        assert key in pack, key
    assert pack["block_keywords"] == []  # design §4：块_keywords 空
    assert pack["escalation_keywords"] == ["签发", "审批", "太贵", "投诉", "能退"]  # 沿 spike 词表
    assert len(pack["intents"]) == 3  # 图纸/工艺/成本查询
    for intent in pack["intents"]:
        assert "合成演示数据" in intent["answer_template"]
    assert "data" in pack  # 机加工域最小 config 数据随包 data 槽（design §3）


def test_factory_pack_e6_reverse_rejects_service_load():
    """E6 反向：factory 包对 B 侧加载器（expect_platform=service）必须拒载。"""
    with pytest.raises(LoadError) as ei:
        load_pack(A_PACK_PATH, expect_platform="service")
    assert "platform 校验失败" in ei.value.field_path


def test_factory_packs_platform_enumeration():
    """A 侧 E6 枚举守卫（check_pack_platform 只扫 apps/service/packs——A 侧以 pytest
    承载同款枚举校验，EXECUTION-NOTES D-T00 扫描域判定）。"""
    paths = [p for p in glob.glob(os.path.join(REPO_ROOT, "apps", "factory", "packs", "*.json"))
             if os.path.basename(p) != "registry.json"]
    assert paths, "apps/factory/packs 下无场景包"
    for path in paths:
        with open(path, encoding="utf-8") as f:
            pack = json.load(f)
        assert pack.get("platform") == "factory", path


# ---------- 四级判定同构（D-A3：独立实现×B 主干对拍） ----------


@pytest.mark.parametrize("text,expect_status,expect_intent", ISO_CASES)
def test_four_level_isomorphism_lite_vs_b(text, expect_status, expect_intent):
    """同 pack 输入下 lite 与 B 主干全等（status/answer/intent/hits 逐字段）。"""
    lite = lite_judge(text, TORTURE_PACK)
    b = b_judge(text, TORTURE_PACK, None)  # 模板零占位符：B 渲染层不触库
    assert lite["status"] == b["status"] == expect_status
    assert lite["intent"] == b["intent"] == expect_intent
    assert lite["answer"] == b["answer"]
    assert _norm_hits(lite["hits"]) == _norm_hits(b["hits"])


def test_block_hit_answers_block_answer_not_intent_template():
    lite = lite_judge("机密图纸", TORTURE_PACK)
    b = b_judge("机密图纸", TORTURE_PACK, None)
    assert lite["answer"] == "B-ANS" == b["answer"]
    assert lite["intent"] is None and b["intent"] is None  # 不渲染任何意图模板
    assert [h["layer"] for h in lite["hits"]] == ["escalation", "block"]
    assert lite["hits"][-1]["hit"] is True and lite["hits"][0]["hit"] is False  # 命中即停/前置层记 miss


def test_escalation_precedes_block_and_intent():
    for text in ("转人工且有机密", "投诉+图纸"):
        lite = lite_judge(text, TORTURE_PACK)
        assert lite["status"] == "escalated"
        assert lite["answer"] == "E-ANS"
        assert [h["layer"] for h in lite["hits"]] == ["escalation"]


def test_fallback_is_terminal_hit_layer():
    lite = lite_judge("随便聊聊", TORTURE_PACK)
    assert [h["layer"] for h in lite["hits"]] == ["escalation", "block", "intent", "fallback"]
    assert lite["hits"][-1]["hit"] is True


def test_a_pack_isomorphism_live_pack():
    """活包对拍：machining_query.json 全部 ISO_CASES 输入两侧全等（意图名不同亦全等）。"""
    with open(A_PACK_PATH, encoding="utf-8") as f:
        pack = json.load(f)
    for text, _, _ in ISO_CASES:
        lite = lite_judge(text, pack)
        b = b_judge(text, pack, None)
        assert lite == b, text


# ---------- S1：chat-lite API（零计量裁定 D-A2） ----------


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _rows_of(rid):
    return [r for r in audit_rows() if r["request_id"] == rid]


def _steps_of(rid):
    return [r["step"] for r in _rows_of(rid)]


def test_chat_lite_drawing_query_resolved_no_metering(fresh):
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    with open(A_PACK_PATH, encoding="utf-8") as f:
        template = json.load(f)["intents"][0]["answer_template"]
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "帮我查图纸"})
    assert st == 200
    body = jbody(raw)
    assert body["status"] == "resolved"
    assert body["answer"] == template  # config 回答=包模板逐字（pack 驱动）
    assert body["billable"] is True  # A M4-1 T08：D-A2 解除（方案 B，变更单②）
    assert body["synthetic"] is True
    assert body["mode"] == "rule_stand_in"  # 非模型判定（铁律 9）
    assert body["request_id"] and body["session_id"]
    # 计量接线（S9）：resolved→metered（received→judged→metered 恰 3 行，B 同款）
    assert _steps_of(body["request_id"]) == ["received", "judged", "metered"]
    judged = [r for r in _rows_of(body["request_id"]) if r["step"] == "judged"][0]
    assert judged["detail"]["status"] == "resolved"
    assert judged["detail"]["intent"] == "drawing_query"


def test_chat_lite_escalation_and_fallback(fresh):
    token = login(fresh, "approver_1", "AP-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "这个太贵了，我要投诉"})
    body = jbody(raw)
    assert st == 200 and body["status"] == "escalated" and body["billable"] is False
    with open(A_PACK_PATH, encoding="utf-8") as f:
        e_answer = json.load(f)["escalation_answer"]
    assert body["answer"] == e_answer
    judged = [r for r in _rows_of(body["request_id"]) if r["step"] == "judged"][0]
    assert judged["detail"]["status"] == "escalated"
    assert judged["detail"]["intent"] is None
    assert judged["detail"]["escalation_reason"] == "客户主动"  # 契约 §6 judged 条件字段
    st2, raw2 = post(fresh, "/factory/api/chat", token=token,
                     body={"session_id": None, "text": "今天食堂吃什么"})
    body2 = jbody(raw2)
    assert st2 == 200 and body2["status"] == "unresolved" and body2["billable"] is False
    # A M3 T04 严格化同步（specs/a-m3-qa-eval S4+tasks T04 预授权，只增不减）：
    # fallback 态进 RAG 答案段——零命中拒答（refused+ticket_id+citations 空）+
    # 审计 3→4 行（received→judged→retrieved→responded）+工单副作用断言
    assert body2["refused"] is True
    assert body2["citations"] == []
    assert body2["ticket_id"]
    assert _steps_of(body2["request_id"]) == ["received", "judged", "retrieved",
                                              "responded"]
    import sqlite3 as _s3
    _db = _s3.connect(os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db"))
    try:
        _row = _db.execute(
            "SELECT query_text, status, created_request_id FROM"
            " factory_replenish_tickets WHERE id=?",
            (body2["ticket_id"],)).fetchone()
    finally:
        _db.close()
    assert _row == ("今天食堂吃什么", "open", body2["request_id"])  # S3 建单溯源
    assert _denied_count() == 0  # 两请求均业务完成，非安全拒绝


def test_chat_lite_session_continuity(fresh):
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw0 = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "图纸查询"})
    sid = jbody(raw0)["session_id"]
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": sid, "text": "工艺呢"})
    assert st == 200 and jbody(raw)["session_id"] == sid  # 同会话续聊不新建
    import sqlite3
    db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db"))
    try:
        n_sess = db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        n_msgs = db.execute("SELECT COUNT(*) FROM messages WHERE session_id=?", (sid,)).fetchone()[0]
    finally:
        db.close()
    assert (n_sess, n_msgs) == (1, 2)  # 1 会话 2 条用户消息


def test_chat_lite_validation_422_no_audit(fresh):
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(fresh, "/factory/api/chat", token=token, body={"text": ""})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    st2, raw2 = post(fresh, "/factory/api/chat", token=token, body="not-a-dict")
    assert st2 == 422
    assert _denied_count() == 0  # 422 不写审计（C02 口径）


def test_chat_lite_trace_row_shape(fresh):
    """trace 白嫖形状：恰 1 行；主 span 投影==审计步序（received→judged→metered，
    A M4-1 T08 同步）。"""
    token = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    _, raw = post(fresh, "/factory/api/chat", token=token,
                  body={"session_id": None, "text": "图纸查询"})
    rid = jbody(raw)["request_id"]
    trace_path = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
    rows = [json.loads(line) for line in open(trace_path, encoding="utf-8")
            if line.strip()]
    mine = [r for r in rows if r.get("request_id") == rid]
    assert len(mine) == 1  # flush 恰 1 行
    row = mine[0]
    for key in ("ts", "request_id", "tenant_id", "session_id", "answer_source", "spans"):
        assert key in row, key
    assert row["answer_source"] == "rule_stand_in"
    assert row["tenant_id"] == "factory_demo"
    main_steps = [s["step"] for s in row["spans"] if ":" not in s["name"]]
    assert main_steps == ["received", "judged", "metered"]
    assert _steps_of(rid) == main_steps  # 主 span 投影==审计步序（对账不变式）


def test_chat_lite_b_side_pack_untouched(fresh):
    """对照冒烟：B 域 chat 行为零回归（同 reset 下 retail 包判定/计量语义不变）。"""
    token = login(fresh, "agent_1", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    body = jbody(raw)
    assert st == 200 and body["status"] == "resolved" and body["billable"] is True
    # B refund 路径=契约 §6 例外一恰 4 行（D9 接线；一般 resolved=3 行不含 refund 步；
    # SEC1 T01=S2 口径：退款执行语义用点名订单，未点名=守卫转人工）
    assert _steps_of(body["request_id"]) == ["received", "judged", "refund", "metered"]
