"""T06 团队守卫测试（specs/a-m4-2-ops-team-roi S4/design §3；TDD 先写先红）。

守卫三件（guard 校验器固化=apps/factory/team_guard.py 共享判定，accept_a4_2
检查⑦同源复用）：
①对拍=编排产出 vs 独立 costing 直调（同输入）**逐层全等误差 0**（A M4-1 双实现
对拍先例同款方法）；
②不可绕过反题亲测（铁律 7）：engineer token 调 issue_quote=403（RBAC 层）+
approver 可签发团队 draft（交接闭环正向）；编排响应无 quick 字段=快估不进签发；
③费率卡版本在位断言（latest_published 一致）。

model 轨两分支（决策点 2 双轨）：
- 无 key/402 分支=降级 rule+留痕（结构性可测：unit 层 PLATFORM_PATH 隔离）；
- mock 端点 200 分支=双轨出数亲测（live server+tenant_config 切 model+mock 8001+
  key 环境变量演示值——网关全链路真实调用：解析员草稿经规则校验器[mock 文本
  回复必被拒→降级留痕]+合规说明 track=model 入库[文本说明无需 JSON]+成本归因
  calls.jsonl function=team_role）——真端点余额预检=执行侧探针证据（T09 RETURN
  登记，committed 套件零真端点依赖=gate 无 key 环境全绿）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state,
    start_mock_server, start_server, stop_mock_server, stop_server,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
CALLS_PATH = os.path.join(REPO_ROOT, "logs", "calls.jsonl")
MOCK_URL = "http://127.0.0.1:8001/v1"

# 服务级 model 轨测试需要 key 环境变量演示值（design §1：非真实凭据；server 子进程
# 继承 pytest 环境值——模块夹具先行设置）
os.environ.setdefault("MODEL_API_KEY", "MOCK-NO-KEY")


@pytest.fixture(scope="module")
def base():
    os.environ["MODEL_API_KEY"] = "MOCK-NO-KEY"  # 本模块=model 轨契约（key 环境变量
    # 演示值显式化——前序模块可能清除该变量，服务子进程按本契约启动）
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _ke(base):
    return login(base, "knowledge_engineer_1", "KE-Demo-2026")


def _ap(base):
    return login(base, "approver_1", "AP-Demo-2026")


def _set_model_mode(tenant="factory_demo", mode="model", url=MOCK_URL):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute(
            "UPDATE tenant_config SET gateway_mode=?, fast_base_url=?,"
            " quality_base_url=? WHERE tenant_id=?", (mode, url, url, tenant))
        conn.commit()
    finally:
        conn.close()


def _restore_mode(tenant="factory_demo"):
    _set_model_mode(tenant, "rule_stand_in", MOCK_URL)


def _make_inquiry(base, token, part_no="TK-2026-0001", qty=10):
    st, raw = post(BASE, "/factory/api/inquiries", token=token,
                   body={"part_no": part_no, "qty": qty,
                         "requirements": "守卫验收（合成演示数据）"})
    assert st == 200
    return jbody(raw)["id"]


def _run_team(base, token, inq_id, mode=None):
    body = {"inquiry_id": inq_id}
    if mode:
        body["mode"] = mode
    st, raw = post(BASE, "/factory/api/team/quote-run", token=token, body=body)
    assert st == 200, raw[:300]
    return jbody(raw)


# ---------- 守卫校验器（固化共享模块） ----------


def test_team_guard_module_exists():
    from apps.factory import team_guard
    for fn in ("verify_layers_match", "verify_no_quick_track",
               "verify_rate_card_current"):
        assert hasattr(team_guard, fn), fn


def test_verify_no_quick_track_and_rate_card_current():
    from apps.factory.team_guard import verify_no_quick_track, verify_rate_card_current
    assert verify_no_quick_track({"layers": [1]}) is True
    for payload in ({"quick": 1}, {"quick_estimate": 1}, {"quick_tier": "x"}):
        assert verify_no_quick_track(payload) is False, payload
    assert verify_rate_card_current("v1.0", "v1.0") is True
    assert verify_rate_card_current("v1.1", "v1.0") is False


# ---------- ①对拍：编排产出 vs 独立 costing 逐层全等误差 0 ----------


def test_team_output_matches_independent_costing(fresh):
    """检查⑦对拍：团队 draft 逐层行 == 同输入独立 compute_layers 直调（逐层
    全等+总价全等，误差 0；A M4-1 双实现对拍同款方法）。"""
    from apps.factory.costing import compute_layers
    from apps.factory.ratecard import RATE_CARD_V10_PARAMS
    token = _ke(BASE)
    inq_id = _make_inquiry(BASE, token)
    body = _run_team(BASE, token, inq_id)
    quote_id = body["quote_id"]
    conn = sqlite3.connect(DB_PATH)
    try:
        part_row = conn.execute(
            "SELECT part_no, name, blank_l_mm, blank_w_mm, blank_h_mm,"
            " material_grade FROM factory_parts WHERE part_no=?",
            ("TK-2026-0001",)).fetchone()
        part = dict(zip(("part_no", "name", "blank_l_mm", "blank_w_mm",
                         "blank_h_mm", "material_grade"), part_row))
        route = [dict(zip(("seq", "name", "equipment_id", "minutes_per_piece",
                           "outsourced"), r)) for r in conn.execute(
            "SELECT seq, name, equipment_id, minutes_per_piece, outsourced"
            " FROM factory_processes WHERE part_no=? ORDER BY seq",
            (part["part_no"],))]
        equip = {r[0]: {"equipment_id": r[0], "name": r[1],
                        "rate_cents_per_hour": r[2]} for r in conn.execute(
            "SELECT equipment_id, name, rate_cents_per_hour FROM factory_equipment")}
        mat = conn.execute(
            "SELECT grade, unit_price_cents_per_kg, density_g_cm3 FROM"
            " factory_materials WHERE grade=?", (part["material_grade"],)).fetchone()
        material = dict(zip(("grade", "unit_price_cents_per_kg", "density_g_cm3"), mat))
        stored = {r[0]: r[1] for r in conn.execute(
            "SELECT layer, amount_cents FROM factory_quote_layers"
            " WHERE quote_id=? ORDER BY layer", (quote_id,)).fetchall()}
        qrow = conn.execute("SELECT qty FROM factory_quotes"
                            " WHERE id=?", (quote_id,)).fetchone()
        l3 = conn.execute(
            "SELECT inputs FROM factory_quote_layers WHERE quote_id=? AND"
            " layer='L3'", (quote_id,)).fetchone()[0]
        season_flag = json.loads(l3)["season_flag"]
        repeat_flag = json.loads(l3)["repeat_flag"]
    finally:
        conn.close()
    rate_card = {"version": "v1.0", "params": RATE_CARD_V10_PARAMS}
    result = compute_layers(part, route, equip, material, rate_card,
                            qrow[0], season_flag, repeat_flag)
    independent = {l["layer"]: l["amount_cents"] for l in result["layers"]}
    assert stored == independent  # 逐层全等
    assert sum(stored.values()) == result["total_cents"]  # 总价全等
    from apps.factory.team_guard import verify_layers_match
    assert verify_layers_match(DB_PATH, quote_id) == []  # 固化守卫=误差 0


# ---------- ②不可绕过反题（铁律 7） ----------


def test_team_draft_cannot_be_issued_by_engineer(fresh):
    """编排终点 draft：engineer token 调 issue=403（编排不持 quote:approve=
    结构性不可绕过）；approver 可签发（交接闭环正向）；重复签发 422 幂等。"""
    token = _ke(BASE)
    ap = _ap(BASE)
    inq_id = _make_inquiry(BASE, token)
    body = _run_team(BASE, token, inq_id)
    quote_id = body["quote_id"]
    st, raw = post(BASE, f"/factory/api/quotes/{quote_id}/issue", token=token,
                   body={})
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    st, raw = post(BASE, f"/factory/api/quotes/{quote_id}/issue", token=ap,
                   body={})
    assert st == 200 and jbody(raw)["status"] == "issued"
    st, raw = post(BASE, f"/factory/api/quotes/{quote_id}/issue", token=ap,
                   body={})
    assert st == 422  # issued 终态幂等保护


def test_team_response_never_carries_quick_track(fresh):
    """快估不进签发（检查⑦固化为守卫）：编排响应与产出载荷零 quick 字段。"""
    from apps.factory.team_guard import verify_no_quick_track
    token = _ke(BASE)
    inq_id = _make_inquiry(BASE, token)
    body = _run_team(BASE, token, inq_id)
    assert verify_no_quick_track(body) is True
    for layer in body["layers"]:
        assert "quick" not in json.dumps(layer).lower()
    conn = sqlite3.connect(DB_PATH)
    try:
        n = conn.execute("SELECT COUNT(*) FROM factory_quotes WHERE id=?",
                         (body["quote_id"],)).fetchone()[0]
    finally:
        conn.close()
    assert n == 1


def test_team_rate_card_version_is_latest_published(fresh):
    """费率卡版本在位断言：编排产出版本==latest_published（v1.0）。"""
    from apps.factory.team_guard import verify_rate_card_current
    token = _ke(BASE)
    inq_id = _make_inquiry(BASE, token)
    body = _run_team(BASE, token, inq_id)
    assert verify_rate_card_current(body["rate_card_version"], "v1.0") is True


# ---------- model 轨两分支亲测 ----------


def test_model_track_402_shape_degrades_to_rule(tmp_path, monkeypatch):
    """402/余额不足形态=挂起登记降级 rule（留痕不阻塞）：model_generate 返回
    ok=False+余额原因 →执行器 track=rule+degraded+原因保留。"""
    from apps.factory import team
    plat = tmp_path / "platform.db"
    conn = sqlite3.connect(plat)
    conn.executescript(
        "CREATE TABLE tenant_config(tenant_id TEXT PRIMARY KEY, gateway_mode"
        " TEXT, fast_base_url TEXT, quality_base_url TEXT, api_key_ref TEXT,"
        " rate_limit_rps INTEGER, pack_id TEXT, updated_at TEXT);")
    conn.execute("INSERT INTO tenant_config VALUES('factory_demo','model',"
                 "'https://api.example.invalid/v1',"
                 "'https://api.example.invalid/v1','MODEL_API_KEY',5,"
                 "'machining_query','2026-11-21T00:00:00')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(team, "PLATFORM_PATH", str(plat))
    monkeypatch.setenv("MODEL_API_KEY", "MOCK-NO-KEY")
    monkeypatch.setattr(team, "model_generate",
                        lambda *a, **k: {"ok": False, "answer": None,
                                         "parsed": None, "tier": None,
                                         "model": None, "degraded": True,
                                         "degrade_reason": "insufficient_balance",
                                         "usage": {}, "cost_cents": None})
    out = team.role_executor("factory_demo", "req-x", "analyzer", "x",
                             team.validate_features_json, mode="model")
    assert out["track"] == "rule" and out["degraded"] is True
    assert out["degrade_reason"] == "insufficient_balance"  # 原因如实保留


def test_model_track_mock_endpoint_dual_track(fresh):
    """mock 端点 200 分支（网关全链路真实调用）：解析员草稿被规则校验器拒收
    （mock 文本非 JSON）→degraded 留痕降级 rule；合规说明 track=model 入库
    （文本说明无需 JSON）；成本归因 calls.jsonl function=team_role；编排不受阻
    （rule 主轨完成 draft）。"""
    token = _ke(BASE)
    _set_model_mode()
    mock = start_mock_server()
    try:
        inq_id = _make_inquiry(BASE, token)
        body = _run_team(BASE, token, inq_id, mode="model")
        assert body["status"] == "draft_pending_approval"  # 编排不受阻
        m = body["model"]
        assert m["analyzer"]["degraded"] is True  # 校验器拒收→降级留痕
        assert m["analyzer"]["track"] == "rule"
        assert m["compliance"]["track"] == "model"  # 说明文本入库
        assert m["compliance"]["degraded"] is False
        assert "MOCK-REPLY" in (m["compliance"]["answer"] or "")
        assert body["features"]["source_track"] == "rule"  # 双口径标注
        conn = sqlite3.connect(DB_PATH)
        try:
            mt = conn.execute("SELECT model_track FROM factory_team_runs"
                              " WHERE run_id=?",
                              (body["run_id"],)).fetchone()[0]
        finally:
            conn.close()
        rec = json.loads(mt)
        assert rec["compliance"]["track"] == "model"
        assert rec["analyzer"]["degrade_reason"] == "E_UPSTREAM_MODEL"
        # 成本归因：calls.jsonl 恰好出现 function=team_role 行（模型真实调用）
        rows = [json.loads(line) for line in open(CALLS_PATH, encoding="utf-8")
                if line.strip()]
        assert any(r.get("function") == "team_role" for r in rows)
        assert any(r.get("tier") in ("fast", "quality") for r in rows
                   if r.get("function") == "team_role")
    finally:
        stop_mock_server(mock)
        _restore_mode()
