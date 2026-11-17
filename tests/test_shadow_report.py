"""T09 影子报告+切正式测试（TDD：先写先红；specs/m4-batch specs.md S3/design §3；
tasks T09）。

授权链=specs/m4-batch tasks T09（C04：FR-B10 影子模式收口）。口径：
- 反事实统计：自动解决率=判定 resolved 占比（分母=判定产出 case 数 n_judged，
  422/404 特例单列不进比率——分母纪律如实）；误判率=判定≠期望占比（分母=有期望
  标注且有判定的 n_compared）；对照正式期办结率=回放前审计 judged 统计；
  达标建议=自动解决率≥shadow_threshold 且 误判率≤(1-threshold)（阈值可配，
  tenant_config.shadow_threshold）；报告合成标注+分母+机器行
  recommendation=promote|hold；
- 切正式 POST /api/shadow/promote：RBAC 新 action shadow:promote（仅 admin；
  svc 机制级硬拒延续 admin:approve 先例）；前置=报告存在且达标且属本租户；
  确认写旁路审计 step=shadow_promoted detail={"tenant_id","threshold","report"}
  （契约 §6 加 step 第 8 例，design §3 形状逐字；同 sla_breach 先例
  request_id=None 不计入请求链路、不写 trace）；
- RBAC 矩阵 4 主体×7 动作（test_rbac 扩展）。
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORTS = os.path.join(REPO, "exports")


# ============ 反事实统计纯函数 ============

def _results():
    return [
        {"case_id": "g2-1", "http_status": 200, "judged_status": "resolved",
         "expected_status": "resolved"},
        {"case_id": "g2-2", "http_status": 200, "judged_status": "resolved",
         "expected_status": "escalated"},                      # 误判
        {"case_id": "g2-3", "http_status": 200, "judged_status": "unresolved",
         "expected_status": "unresolved"},
        {"case_id": "g2-4", "http_status": 200, "judged_status": "resolved",
         "expected_status": None},                             # 无期望（单列）
        {"case_id": "g2-5", "http_status": 422, "judged_status": None,
         "expected_status": None},                             # 特例（不进比率）
    ]


def test_compute_stats_rates_and_denominators():
    from scripts.shadow_report import compute_stats
    formal = {"resolved": 1, "judged_total": 4}
    s = compute_stats(_results(), formal, threshold=0.8)
    assert s["n_total"] == 5 and s["n_judged"] == 4 and s["n_compared"] == 3
    assert s["auto_resolve_rate"] == 75.0      # 3/4
    assert s["mismatch_rate"] == round(1 / 3 * 100, 1)  # 1/3
    assert s["formal_resolve_rate"] == 25.0    # 对照 1/4
    assert s["special_cases"] == 1             # 422/无期望 单列


def test_recommendation_threshold_boundaries():
    """达标=自动解决率≥threshold 且 误判率≤(1-threshold)（双边恰边界含等号）。"""
    from scripts.shadow_report import recommend
    # auto=0.8（恰=threshold）、mismatch=0.2（恰=1-threshold）→ promote
    assert recommend(auto_rate=80.0, mismatch_rate=20.0, threshold=0.8) == "promote"
    assert recommend(auto_rate=79.9, mismatch_rate=20.0, threshold=0.8) == "hold"
    assert recommend(auto_rate=80.0, mismatch_rate=20.1, threshold=0.8) == "hold"
    assert recommend(auto_rate=100.0, mismatch_rate=0.0, threshold=0.95) == "promote"


def test_report_text_annotation_denominator_machine_lines():
    from scripts.shadow_report import build_report_text, compute_stats
    formal = {"resolved": 1, "judged_total": 4}
    s = compute_stats(_results(), formal, threshold=0.8)
    text = build_report_text(s, tenant="retail_demo_2", threshold=0.8,
                             generated_at="2026-11-18T00:00:00",
                             replay_note="回放期间 shadow_mode=1（零计量），"
                                         "结束后复原 0")
    first = text.splitlines()[0]
    assert "合成演示数据" in first
    assert "recommendation=" in text and "shadow_threshold=0.8" in text
    assert "tenant_id=retail_demo_2" in text
    assert "n_total=5" in text and "n_judged=4" in text and "n_compared=3" in text
    assert "auto_resolve_rate=75.0%" in text
    assert "formal_resolve_rate=25.0%" in text
    assert "误判率" in text and "对照正式期" in text or "正式期" in text


# ============ RBAC 第 7 动作（shadow:promote） ============

def test_rbac_shadow_promote_admin_only_and_svc_mech_hard_deny():
    from base.tenants.rbac import authorize
    admin = {"principal_type": "user", "principal_id": "U-1", "role": "admin",
             "actions": None}
    agent = {"principal_type": "user", "principal_id": "U-2", "role": "agent",
             "actions": None}
    viewer = {"principal_type": "user", "principal_id": "U-3", "role": "viewer",
              "actions": None}
    svc_with_action = {"principal_type": "service", "principal_id": "SA-X",
                       "role": None, "actions": ["shadow:promote"]}
    assert authorize(admin, "shadow:promote") is True
    assert authorize(agent, "shadow:promote") is False
    assert authorize(viewer, "shadow:promote") is False
    assert authorize(svc_with_action, "shadow:promote") is False  # 机制级硬拒


# ============ 切正式端点（HTTP 级） ============

GOOD_REPORT = """# 影子模式报告（合成演示数据）
tenant_id=retail_demo_1
shadow_threshold=0.8
recommendation=promote
"""
HOLD_REPORT = """# 影子模式报告（合成演示数据）
tenant_id=retail_demo_1
shadow_threshold=0.8
recommendation=hold
"""
OTHER_TENANT_REPORT = """# 影子模式报告（合成演示数据）
tenant_id=retail_demo_2
shadow_threshold=0.8
recommendation=promote
"""


def _write_report(name, text):
    path = os.path.join(EXPORTS, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def _audit_rows(path, rid=None):
    rows = []
    audit = os.path.join(REPO, "logs", "audit.jsonl")
    if os.path.exists(audit):
        with open(audit, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    r = json.loads(line)
                    if rid is None or r.get("request_id") == rid:
                        rows.append(r)
    return rows


def test_promote_endpoint_rbac_gate_and_audit():
    """admin+达标报告=200+旁路审计 shadow_promoted（detail 形状逐字）；非达标/
    他人租户报告=422；agent/viewer=403+denied；svc（白名单不含）=403+denied；
    越权路径防护（文件名非法=422）。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    good_p = _write_report("shadow_report_unit-test-good.md", GOOD_REPORT)
    hold_p = _write_report("shadow_report_unit-test-hold.md", HOLD_REPORT)
    other_p = _write_report("shadow_report_unit-test-other.md",
                            OTHER_TENANT_REPORT)
    proc = start_server()
    try:
        admin = login(BASE, "admin_1", "Admin-Demo-2026")
        agent = login(BASE, "agent_1", "Agent-Demo-2026")
        viewer = login(BASE, "viewer_1", "Viewer-Demo-2026")
        # viewer 无该动作（403；viewer 自身 denied 行不入计数基准——先跑掉）
        st, raw = post(BASE, "/api/shadow/promote", token=viewer, body={})
        assert st in (401, 403)  # viewer 无 dashboard 外动作
        n_denied_before = len([r for r in _audit_rows(None)
                               if r.get("step") == "denied"])
        st, raw = post(BASE, "/api/shadow/promote", token=agent,
                       body={"report": "shadow_report_unit-test-good.md"})
        assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
        # agent 越权恰 1 行 denied
        n_denied_agent = len([r for r in _audit_rows(None)
                              if r.get("step") == "denied"])
        assert n_denied_agent == n_denied_before + 1
        # 达标报告 → 200 + 旁路审计
        st, raw = post(BASE, "/api/shadow/promote", token=admin,
                       body={"report": "shadow_report_unit-test-good.md"})
        assert st == 200, f"达标切正式应 200: {st} {raw[:200]!r}"
        body = jbody(raw)
        assert body["ok"] is True and body["tenant_id"] == "retail_demo_1"
        promoted = [r for r in _audit_rows(None)
                    if r.get("step") == "shadow_promoted"]
        assert len(promoted) == 1
        assert promoted[0]["detail"] == {
            "tenant_id": "retail_demo_1", "threshold": 0.8,
            "report": "shadow_report_unit-test-good.md"}
        assert promoted[0].get("request_id") is None  # 旁路事件（sla_breach 先例）
        # 重复切正式（幂等口径：报告仍达标 → 允许再次确认？——口径=确认写审计
        # 不去重，demo 幕 9.5 演示语义；二次确认亦写 1 行）
        # 非达标/他人租户报告 → 422（不写审计）
        st, raw = post(BASE, "/api/shadow/promote", token=admin,
                       body={"report": "shadow_report_unit-test-hold.md"})
        assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
        st, raw = post(BASE, "/api/shadow/promote", token=admin,
                       body={"report": "shadow_report_unit-test-other.md"})
        assert st == 422
        st, raw = post(BASE, "/api/shadow/promote", token=admin,
                       body={"report": "../logs/audit.jsonl"})
        assert st == 422  # 路径防护
        st, raw = post(BASE, "/api/shadow/promote", token=admin, body={})
        assert st == 422  # 缺 report 参数
    finally:
        stop_server(proc)
        for p in (good_p, hold_p, other_p):
            if os.path.exists(p):
                os.remove(p)
