"""T05 报价小组编排+留痕测试（specs/a-m4-2-ops-team-roi S4/design §3；TDD 先写先红）。

确定性四站编排（12-factor 大部分确定性代码）：解析员→成本核算员→合规审查员→
**人类审批人（编排终点=draft+待人类审批，不调 issue_quote）**；TR-<租户号>-<4位序>
run_id（契约 §1 精神）；team_handover 审计恰 3 行（契约 §6 第 12 例逐字五键+
session_id=null+不入 chat 4 行不变式）+trace 子 span team:<role> 全留痕+
**主 span 投影==team_handover 序列**；难档=编排终止如实（不给假数，难档禁轨
同款）；合规 fail 终止+原因；零宿主域 import（环禁令）；**核算员恒 rule**（F-05
红线：金额永不经过模型——team.py 核算段无 gateway 调用=结构性断言）；role prompt
进版本库 apps/factory/roles/（不进代码字符串——12-factor 拥有提示词）。
"""
import ast
import inspect
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, get, reset_state,
    start_server, stop_server,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
TEAM_PY = os.path.join(REPO_ROOT, "apps", "factory", "team.py")


@pytest.fixture(scope="module")
def base():
    os.environ.pop("MODEL_API_KEY", None)  # 本模块=无 key 契约（key_ref_unset 分支
    # 显式化；跨模块 env 污染防护——守卫模块的演示值在本夹具窗口内清除）
    proc = start_server()
    yield BASE
    stop_server(proc)
    os.environ["MODEL_API_KEY"] = "MOCK-NO-KEY"  # 复原（守卫模块 model 轨契约值）


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _ke(base):
    return login(base, "knowledge_engineer_1", "KE-Demo-2026")


def _rows_of(rid, step=None):
    rows = [r for r in audit_rows() if r.get("request_id") == rid]
    if step:
        rows = [r for r in rows if r["step"] == step]
    return rows


def _trace_row(rid):
    path = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
    with open(path, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row.get("request_id") == rid:
                return row
    return None


def _make_inquiry(base, token, part_no="TK-2026-0001", qty=10):
    st, raw = post(BASE, "/factory/api/inquiries", token=token,
                   body={"part_no": part_no, "qty": qty,
                         "requirements": "小组编排验收（合成演示数据）"})
    assert st == 200, raw[:200]
    return jbody(raw)["id"]


# ---------- 角色提示词=版本库文件（12-factor 拥有提示词） ----------


def test_role_prompt_files_in_repo():
    for role in ("analyzer", "compliance"):
        p = os.path.join(REPO_ROOT, "apps", "factory", "roles", f"{role}.md")
        assert os.path.exists(p), p
        text = open(p, encoding="utf-8").read()
        assert "合成演示数据" in text  # 铁律 1 标注
        assert len(text.strip()) > 80
    # 不进代码字符串：提示词独特句不在任何 .py 源内
    marker = open(os.path.join(REPO_ROOT, "apps", "factory", "roles",
                               "analyzer.md"), encoding="utf-8").read().splitlines()[0]
    assert len(marker.strip()) > 10
    for py in ("team.py", "routers/team.py"):
        src = open(os.path.join(REPO_ROOT, "apps", "factory", py),
                   encoding="utf-8").read()
        assert marker.strip()[:20] not in src, f"提示词被硬编码进 {py}"


# ---------- 结构性断言（F-05/环禁令） ----------


def test_costing_section_no_gateway_call():
    """核算员恒 rule（F-05 结构断言）：核算段函数源码零 gateway 引用——金额
    永不经过模型，代码路径无 model 分支。"""
    sys.path.insert(0, REPO_ROOT)
    from apps.factory import team
    costing_src = inspect.getsource(team.station_costing)
    assert "gateway" not in costing_src.lower()
    assert "model_generate" not in costing_src
    # 模块级：gateway 仅出现在角色执行器（解析员/合规员），全文件仅 base.gateway
    # 单一 import 面（apps 层不直连 LiteLLM）
    src = open(TEAM_PY, encoding="utf-8").read()
    assert "litellm" not in src
    assert "import apps.service" not in src and "from apps.service" not in src
    assert "datetime.now" not in src and "utcnow" not in src


def test_station_functions_pure_dispatch():
    """四站函数形态（确定性编排）：station_analyzer/station_costing/
    station_compliance 存在且为模块级函数；编排主入口 run_team 存在。"""
    sys.path.insert(0, REPO_ROOT)
    from apps.factory import team
    for fn in ("station_analyzer", "station_costing", "station_compliance",
               "run_team"):
        assert hasattr(team, fn), fn
    sig = inspect.signature(team.run_team)
    assert "db" in sig.parameters and "tenant_id" in sig.parameters


# ---------- 合规规则校验器（pass/fail 权威=规则） ----------


def test_compliance_validator_rule_authority():
    """规则校验器四判据：总价+五层非空/无 quick 字段（快估不进签发）/费率卡
    版本已发布/工艺路线非空；fail 返回 (False, 原因)。"""
    from apps.factory.team import validate_compliance
    good = {"total_cents": 100, "layers": [{"layer": f"L{i}"} for i in range(1, 6)],
            "rate_card_version": "v1.0", "route": [{"seq": 1}], "quick": None}
    ok, reason = validate_compliance(good, "v1.0")
    assert ok is True and reason is None
    bad_total = {**good, "total_cents": None}
    ok, reason = validate_compliance(bad_total, "v1.0")
    assert ok is False and "总价" in reason
    bad_layers = {**good, "layers": []}
    ok, reason = validate_compliance(bad_layers, "v1.0")
    assert ok is False and "五层" in reason
    bad_quick = {**good, "quick": {"quick_estimate": 1}}
    ok, reason = validate_compliance(bad_quick, "v1.0")
    assert ok is False and "快估" in reason
    bad_version = {**good, "rate_card_version": "v0.9"}
    ok, reason = validate_compliance(bad_version, "v1.0")
    assert ok is False and "费率卡" in reason
    bad_route = {**good, "route": []}
    ok, reason = validate_compliance(bad_route, "v1.0")
    assert ok is False and "工艺路线" in reason


# ---------- API 编排主链（rule 主轨） ----------


def test_team_run_happy_path_three_handovers(fresh):
    """四站编排 happy path：TR- run_id+draft 终点（不签发）+team_handover 审计
    恰 3 行（五键恰集+session_id=null）+trace 主 span 投影==审计序列。"""
    token = _ke(BASE)
    inq_id = _make_inquiry(BASE, token)
    st, raw = post(BASE, "/factory/api/team/quote-run", token=token,
                   body={"inquiry_id": inq_id})
    assert st == 200, raw[:300]
    body = jbody(raw)
    assert body["run_id"].startswith("TR-0-") and body["synthetic"] is True
    assert body["status"] == "draft_pending_approval"
    assert "待人类审批" in body["message"]
    quote_id = body["quote_id"]
    assert quote_id.startswith("Q-0-")
    # draft 终点（不签发）：库里 status=draft
    conn = sqlite3.connect(DB_PATH)
    try:
        q = conn.execute("SELECT status, total_cents, created_by, issued_by"
                         " FROM factory_quotes WHERE id=?", (quote_id,)).fetchone()
        runs = conn.execute("SELECT run_id, status, quote_id FROM"
                            " factory_team_runs WHERE run_id=?",
                            (body["run_id"],)).fetchone()
    finally:
        conn.close()
    assert q[0] == "draft" and q[2] and q[3] is None
    assert runs == (body["run_id"], "draft_pending_approval", quote_id)
    # 快估不进签发：响应零 quick 字段
    assert "quick" not in body and "quick_estimate" not in body
    assert [l["layer"] for l in body["layers"]] == ["L1", "L2", "L3", "L4", "L5"]
    assert body["rate_card_version"] == "v1.0"
    # team_handover 审计恰 3 行（第 12 例五键恰集+session_id=null）
    rows = _rows_of(body["request_id"], "team_handover")
    assert len(rows) == 3
    seq = [(r["detail"]["from_role"], r["detail"]["to_role"],
            r["detail"]["stage"]) for r in rows]
    assert seq == [("analyzer", "costing", "costing"),
                   ("costing", "compliance", "compliance"),
                   ("compliance", "human", "handoff")]
    for r in rows:
        assert set(r["detail"]) == {"run_id", "from_role", "to_role", "stage",
                                    "quote_id"}
        assert r["detail"]["run_id"] == body["run_id"]
        assert r["session_id"] is None
    assert rows[2]["detail"]["quote_id"] == quote_id
    # trace：子 span team:<role> 全留痕；主 span 投影==审计 team_handover 序列
    tr = _trace_row(body["request_id"])
    assert tr is not None and tr["session_id"] is None
    sub_names = [s["name"] for s in tr["spans"] if ":" in s["name"]]
    assert sub_names == ["team:analyzer", "team:costing", "team:compliance",
                         "team:handoff"]
    main_steps = [s["step"] for s in tr["spans"] if ":" not in s["name"]]
    audit_steps = [r["step"] for r in _rows_of(body["request_id"])]
    assert main_steps == audit_steps  # 投影对账
    assert main_steps == ["team_handover", "team_handover", "team_handover"]


def test_team_run_hard_tier_terminates_honestly(fresh):
    """难档=编排终止如实（不给假数）：TK-2026-0003（磨削→难档）→status=refused
    stage=costing；响应零 layers/total/quote；交接恰 1 行（成本站前止步）。"""
    token = _ke(BASE)
    inq_id = _make_inquiry(BASE, token, part_no="TK-2026-0003", qty=20)
    st, raw = post(BASE, "/factory/api/team/quote-run", token=token,
                   body={"inquiry_id": inq_id})
    assert st == 200
    body = jbody(raw)
    assert body["status"] == "refused" and body["stage"] == "costing"
    assert "difficult_tier" in body["reason"]
    conn = sqlite3.connect(DB_PATH)
    try:
        quotes_before = conn.execute(
            "SELECT COUNT(*) FROM factory_quotes").fetchone()[0]
    finally:
        conn.close()
    st2, raw2 = post(BASE, "/factory/api/team/quote-run", token=token,
                     body={"inquiry_id": inq_id})
    assert st2 == 200 and jbody(raw2)["status"] == "refused"
    assert "layers" not in body and "total_cents" not in body \
        and "quote_id" not in body
    rows = _rows_of(body["request_id"], "team_handover")
    assert len(rows) == 1  # analyzer→costing 交接后终止
    conn = sqlite3.connect(DB_PATH)
    try:
        n = conn.execute("SELECT COUNT(*) FROM factory_quotes").fetchone()[0]
    finally:
        conn.close()
    assert n == quotes_before  # 无新报价产生（不给假数；种子里有历史 20 条）


def test_team_run_rbac_and_missing_inquiry(fresh):
    """编排发起=quote:write（approver 403）；询盘不存在/跨租户 404 存在性不泄漏。"""
    st, raw = post(BASE, "/factory/api/team/quote-run", token=_ke(BASE),
                   body={"inquiry_id": "INQ-0-9999"})
    assert st == 404 and jbody(raw)["error"]["code"] == "E_CROSS_TENANT"
    st, raw = post(BASE, "/factory/api/team/quote-run", token=_ke(BASE),
                   body={})
    assert st == 422
    ap = login(BASE, "approver_1", "AP-Demo-2026")
    st, raw = post(BASE, "/factory/api/team/quote-run", token=ap,
                   body={"inquiry_id": "INQ-0-9999"})
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"


def test_team_run_id_increases_never_reuse(fresh):
    """TR-<租户号>-<4位序> 只增不复用（连续两次运行序号递增）。"""
    token = _ke(BASE)
    ids = []
    for _ in range(2):
        inq_id = _make_inquiry(BASE, token)
        st, raw = post(BASE, "/factory/api/team/quote-run", token=token,
                       body={"inquiry_id": inq_id})
        ids.append(jbody(raw)["run_id"])
    assert ids[0] != ids[1]
    n1 = int(ids[0].split("-")[-1])
    n2 = int(ids[1].split("-")[-1])
    assert n2 > n1


def test_team_handover_not_in_chat_invariant_scope(fresh):
    """team_handover=独立链路审计行（session_id=null 同 retested/cpq_event 先例）：
    不出现在任何 chat 请求的审计序列中（chat 4 行/3 行不变式零触碰）。"""
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": "帮我查图纸"})
    rid = jbody(raw)["request_id"]
    steps = [r["step"] for r in _rows_of(rid)]
    assert "team_handover" not in steps
    assert steps == ["received", "judged", "metered"]  # chat 主链逐位不变


# ---------- model 轨执行器（T05c：rule 缺省/model 经 gateway 降级链；无 key
# 分支=结构性可测——402/真模型两分支亲测=T06） ----------


def test_analyzer_feature_validator_rule():
    """解析员 model 输出规则校验器：JSON 解析+键集白名单+必填类型+金额字段
    反题（F-05：金额位出现数字=整稿作废）。"""
    from apps.factory.team import validate_features_json
    good = json.dumps({"part_no": "TK-2026-0001", "name": "法兰", "qty": 10,
                       "material_grade": "45钢", "blank_l_mm": "120",
                       "blank_w_mm": "120", "blank_h_mm": "30",
                       "route_processes": ["车", "铣"]})
    parsed = validate_features_json(good)
    assert parsed["part_no"] == "TK-2026-0001" and parsed["qty"] == 10
    for bad, why in [
        ("not-json", "JSON"),
        (json.dumps({"part_no": "X"}), "必填"),
        (json.dumps({"part_no": "X", "name": "n", "qty": -1, "material_grade": "m",
                     "blank_l_mm": "1", "blank_w_mm": "1", "blank_h_mm": "1",
                     "route_processes": []}), "正整数"),
        (json.dumps({"part_no": "X", "name": "n", "qty": 1, "material_grade": "m",
                     "blank_l_mm": "1", "blank_w_mm": "1", "blank_h_mm": "1",
                     "route_processes": [], "unit_price_cents": 999}), "金额"),
    ]:
        try:
            validate_features_json(bad)
        except ValueError as e:
            assert why in str(e), (bad, why, str(e))
        else:
            raise AssertionError(f"非法草稿未被拒: {bad[:60]}")


def test_role_executor_no_key_degrades_to_rule(tmp_path, monkeypatch):
    """无 key（MODEL_API_KEY 未设）→降级 rule 轨（reason=key_ref_unset 既有语义），
    机制就绪+留痕不静默（M4F1 D-env 先例）；零网络调用（结构性）。"""
    import sqlite3 as sq3
    from apps.factory import team
    plat = tmp_path / "platform.db"
    conn = sq3.connect(plat)
    conn.executescript(
        "CREATE TABLE tenant_config(tenant_id TEXT PRIMARY KEY, gateway_mode"
        " TEXT, fast_base_url TEXT, quality_base_url TEXT, api_key_ref TEXT,"
        " rate_limit_rps INTEGER, pack_id TEXT, updated_at TEXT);")
    conn.execute("INSERT INTO tenant_config VALUES('factory_demo','model',"
                 "'http://127.0.0.1:8001/v1','http://127.0.0.1:8001/v1',"
                 "'MODEL_API_KEY',5,'machining_query','2026-11-21T00:00:00')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(team, "PLATFORM_PATH", str(plat))
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    out = team.role_executor("factory_demo", "req-x", "analyzer",
                             "解析这段询盘", team.validate_features_json,
                             mode="model")
    assert out["track"] == "rule" and out["degraded"] is True
    assert out["degrade_reason"] == "key_ref_unset"
    assert out["parsed"] is None
    # mode=rule 恒不触网关（缺省主轨）
    out2 = team.role_executor("factory_demo", "req-x", "analyzer", "x",
                              team.validate_features_json, mode="rule")
    assert out2 == {"track": "rule", "parsed": None, "answer": None,
                    "degraded": False, "degrade_reason": None}


def test_role_executor_validator_rejection_falls_back(tmp_path, monkeypatch):
    """model 输出经规则校验器失败=降级 rule+degraded 留痕（两档全败语义）；
    校验通过=track=model 草稿入库（不触碰金额/签发）。"""
    import sqlite3 as sq3
    from apps.factory import team
    plat = tmp_path / "platform.db"
    conn = sq3.connect(plat)
    conn.executescript(
        "CREATE TABLE tenant_config(tenant_id TEXT PRIMARY KEY, gateway_mode"
        " TEXT, fast_base_url TEXT, quality_base_url TEXT, api_key_ref TEXT,"
        " rate_limit_rps INTEGER, pack_id TEXT, updated_at TEXT);")
    conn.execute("INSERT INTO tenant_config VALUES('factory_demo','model',"
                 "'http://127.0.0.1:8001/v1','http://127.0.0.1:8001/v1',"
                 "'MODEL_API_KEY',5,'machining_query','2026-11-21T00:00:00')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(team, "PLATFORM_PATH", str(plat))
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")
    # 两档全败（validator 拒收形态）→降级 rule
    monkeypatch.setattr(team, "model_generate",
                        lambda *a, **k: {"ok": False, "answer": None,
                                         "parsed": None, "tier": None,
                                         "model": None, "degraded": True,
                                         "degrade_reason": "E_UPSTREAM_MODEL",
                                         "usage": {}, "cost_cents": None})
    out = team.role_executor("factory_demo", "req-x", "analyzer", "x",
                             team.validate_features_json, mode="model")
    assert out["track"] == "rule" and out["degraded"] is True \
        and out["degrade_reason"] == "E_UPSTREAM_MODEL"
    # model 输出经校验器通过 → track=model（草稿入库）
    good = json.dumps({"part_no": "TK-2026-0001", "name": "法兰", "qty": 5,
                       "material_grade": "45钢", "blank_l_mm": "120",
                       "blank_w_mm": "120", "blank_h_mm": "30",
                       "route_processes": ["车"]})
    monkeypatch.setattr(team, "model_generate",
                        lambda *a, **k: {"ok": True, "answer": good,
                                         "parsed": json.loads(good),
                                         "tier": "fast", "model": "fast",
                                         "degraded": False,
                                         "degrade_reason": None,
                                         "usage": {}, "cost_cents": 1})
    out2 = team.role_executor("factory_demo", "req-x", "analyzer", "x",
                              team.validate_features_json, mode="model")
    assert out2["track"] == "model" and out2["degraded"] is False
    assert out2["parsed"]["part_no"] == "TK-2026-0001"


def test_run_team_model_mode_degrades_and_records(fresh, monkeypatch):
    """API 面 mode=model（无 key）：编排全程 rule 轨完成（不阻塞主批）+双口径
    并记（响应 model 节=degraded 留痕+口径标注；台账 model_track 落 JSON）。"""
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    token = _ke(BASE)
    inq_id = _make_inquiry(BASE, token)
    st, raw = post(BASE, "/factory/api/team/quote-run", token=token,
                   body={"inquiry_id": inq_id, "mode": "model"})
    assert st == 200, raw[:300]
    body = jbody(raw)
    assert body["status"] == "draft_pending_approval"  # rule 主轨不受阻
    assert body["mode"] == "model"
    m = body["model"]
    assert m["analyzer"]["degraded"] is True \
        and m["analyzer"]["degrade_reason"] == "key_ref_unset" \
        and m["analyzer"]["track"] == "rule"
    assert m["compliance"]["degraded"] is True \
        and m["compliance"]["degrade_reason"] == "key_ref_unset"
    assert body["features"]["source_track"] == "rule"  # 口径标注（铁律 9）
    conn = sqlite3.connect(DB_PATH)
    try:
        mt = conn.execute("SELECT model_track FROM factory_team_runs"
                          " WHERE run_id=?", (body["run_id"],)).fetchone()[0]
    finally:
        conn.close()
    rec = json.loads(mt)
    assert rec["analyzer"]["degrade_reason"] == "key_ref_unset"
    st, raw = post(BASE, "/factory/api/team/quote-run", token=token,
                   body={"inquiry_id": inq_id, "mode": "bogus"})
    assert st == 422
