"""T05c/T06 model 轨执行器测试（specs/a-m4-2-ops-team-roi S4/design §3 双轨；
T08 自纠拆分自 test_factory_team.py——files_over_400=0 体检判据，纯搬移零断言
改动=A M4-1 T11 D-T11-1 先例）。

rule 缺省/model 经 base.gateway 降级链；无 key 分支=key_ref_unset 结构性可测；
402 形态=降级留痕（真模型两分支亲测=T09 执行侧探针[真端点 401 key 无效挂起
登记]+mock 端点 200 分支=test_factory_team_guard.py）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state,
    start_server, stop_server,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")


@pytest.fixture(scope="module")
def base():
    os.environ.pop("MODEL_API_KEY", None)  # 本模块=无 key 契约（同 test_factory_team）
    proc = start_server()
    yield BASE
    stop_server(proc)
    os.environ["MODEL_API_KEY"] = "MOCK-NO-KEY"  # 复原（守卫模块契约值）


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _ke(base):
    return login(base, "knowledge_engineer_1", "KE-Demo-2026")


def _make_inquiry(base, token, part_no="TK-2026-0001", qty=10):
    st, raw = post(BASE, "/factory/api/inquiries", token=token,
                   body={"part_no": part_no, "qty": qty,
                         "requirements": "小组编排验收（合成演示数据）"})
    assert st == 200, raw[:200]
    return jbody(raw)["id"]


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
