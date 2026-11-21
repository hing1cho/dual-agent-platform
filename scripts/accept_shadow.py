#!/usr/bin/env python3
"""一条命令验收（B-S12 影子+仿真库+变更触发，specs/m4-batch specs.md S3/S4 →
检查 1..6）。EXPECTED_CHECKS=6。

- 检查 1 委托 TDD 测试文件（影子开关/反事实统计/切正式 RBAC/台账形状/发布闸判据）；
- 检查 2 仿真库台账 runtime 亲算（≥50+sources 对账+逐条 synthetic+expected_status）；
- 检查 3 影子报告端到端（scripts/shadow_report.py 全库回放 dry-run→报告机器行，
  幕 9.5 高潮实演）；
- 检查 4 影子零计量零外发 runtime 复测；
- 检查 5 发布闸（check_change_trigger 与快照一致=PASS；gate 内 run_eval 用例 14
  先行必绿→快照恒新——本检查=独立闸语义取证）；
- 检查 6 发布闸反向红（篡改副本快照→FAIL 输出差异类别，不触真快照）；
端口净态守护；仅标准库；全过 exit 0。
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import (  # noqa: E402
    check,
    finish,
    port_guard,
    reset_state,
    run_pytest,
    set_expected,
)

EXPECTED_CHECKS = 6
AUDIT = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
SIMLIB = os.path.join(REPO_ROOT, "data", "eval", "SIMLIB_MANIFEST.json")
AI_EDGE = os.path.join(REPO_ROOT, "data", "eval", "ai_edge_cases.json")





def main():
    set_expected(EXPECTED_CHECKS)
    port_guard(8000, 8001)

    ok, tail = run_pytest("tests/test_shadow_mode.py", "tests/test_shadow_report.py",
                          "tests/test_simlib.py", "tests/test_change_trigger.py")
    check(1, "影子开关/反事实统计/切正式 RBAC/台账形状/发布闸（TDD 判据层）", ok, tail)

    # 检查 2：仿真库台账 runtime 亲算
    m = json.load(open(SIMLIB, encoding="utf-8"))
    edges = json.load(open(AI_EDGE, encoding="utf-8"))["cases"]
    sessions_n = len(json.load(open(os.path.join(REPO_ROOT, "data", "eval",
                                                 "sessions.json"),
                                    encoding="utf-8"))["cases"])
    ok2 = (m["total"] >= 50
           and m["sources"]["g2"] == sessions_n == 66  # SEC1 T01c：g2 60→66
           and m["sources"]["ai_edge"] == len(edges) >= 10
           and m["total"] == m["sources"]["g2"] + m["sources"]["ai_edge"]
           and m.get("synthetic") == 1
           and all(c["synthetic"] == 1 and c["expected_status"] in
                   ("resolved", "escalated", "unresolved") for c in edges))
    check(2, "仿真库台账：total≥50 亲算+sources 对账+AI 边缘逐条 synthetic=1+"
             "expected_status 可比对", ok2,
          f"total={m['total']}（g2={m['sources']['g2']}+ai={m['sources']['ai_edge']}）")

    # 检查 3：影子报告端到端（全库回放 dry-run）
    reset_state()
    r = subprocess.run([sys.executable, os.path.join("scripts", "shadow_report.py")],
                       cwd=REPO_ROOT, capture_output=True, text=True, timeout=600)
    import glob as _glob
    reports = sorted(_glob.glob(os.path.join(REPO_ROOT, "exports",
                                             "shadow_report_*.md")))
    report_ok = r.returncode == 0 and reports
    text = open(reports[-1], encoding="utf-8").read() if reports else ""
    report_ok = report_ok and (
        "合成演示数据" in text.splitlines()[0]
        and "recommendation=" in text
        and "shadow_threshold=" in text
        and "n_total=" in text and "n_judged=" in text and "n_compared=" in text
        and "auto_resolve_rate=" in text and "mismatch_rate=" in text
        and "对照正式期" in text
        and "数据源清单" in text and "reserved" in text)

    # 检查 3 严格化（M4F1 T05，授权=specs/m4f1-batch tasks T05/specs S5）：
    # 数值断言=随库重算钉值（库口径：G2 60+AI 边缘 78=138——T01 补跑 2026-11-18
    # 真模型集替换规则模板集后随库重算；重算记录=补跑双跑一致
    # 50.7%/0.0% hold，授权=M4 SIGNOFF D-env 补跑承诺+CHANGE-PLAN-REVIEW-
    # 2026-11-18-v1 D1=A）。钉值语义=库/判定链路任一变更即红，须走变更单
    # 重算本常量（不静默放宽——E8）。注意：端到端回放口径（chat 三段式全链路）
    # ≠离线单规则 judge 重算（M4F1 T05 已证有差异）——数值以端到端回放为准，
    # 本钉值=T01 补跑实测重算值）。
    EXPECTED_SHADOW = {
        # SEC1 T01c 随库重算（2026-11-21，授权=CHANGE-PLAN-SEC1-v1 ①库边界+本钉值
        # 自述规则"库或链路变更须走变更单重算"；重算值=实测回放 exports/
        # shadow_report_2026-11-21.md：144=66 G2+78 ai_edge；resolved 75/142=
        # 52.8%（+5 对抗 resolved，c-adv-005 escalated）；误判 1/136=0.7%=
        # c-adv-005（影子 dry-run 不执行→judged resolved≠期望 escalated，
        # 执行器语义归真值=诚实单列）
        "scale": [144.0, 142.0, 2.0],
        "auto": [75.0, 142.0, 52.8],
        "mis": [1.0, 136.0, 0.7],
    }
    nums = {}
    import re as _re
    machine_pats = [
        (r"n_total=(\d+)（判定产出 n_judged=(\d+)，"
         r"特例单列 special_cases=(\d+)", "scale"),
        (r"resolved (\d+)/(\d+)=auto_resolve_rate=([\d.]+)%", "auto"),
        (r"判定≠期望 (\d+)/(\d+)=mismatch_rate=([\d.]+)%", "mis"),
    ]
    for pat, key in machine_pats:
        hit = _re.search(pat, text)
        nums[key] = ([float(x) for x in hit.groups()] if hit else None)
    ok3b = (nums == EXPECTED_SHADOW)
    check(3, "影子报告端到端：全库回放 dry-run→反事实统计+分母+达标建议机器行"
             "（幕 9.5 实演）+数值断言=随库重算钉值逐值对账"
             "（n_total/n_judged/special/auto/mismatch，库或链路变更即红，"
             "M4F1 T05 严格化）+数据源清单节（双源预留如实）",
          report_ok and ok3b,
          ((r.stdout or "").strip().splitlines()[-1] if r.returncode == 0
           else (r.stderr or "")[-200:])
          + f"｜报告={nums.get('scale')}{nums.get('auto')}{nums.get('mis')}"
            f" 期望钉值={EXPECTED_SHADOW['scale']}"
            f"{EXPECTED_SHADOW['auto']}{EXPECTED_SHADOW['mis']}（库/链路变更"
            "须走变更单重算 EXPECTED_SHADOW）")

    # 检查 4：影子零计量零外发 runtime 复测
    from tests.helpers import (BASE, jbody, login, post, start_server,
                               stop_server)
    conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", "platform.db"))
    try:
        from base.workflow.shadow import ensure_shadow_columns
        ensure_shadow_columns(conn)
        conn.execute("UPDATE tenant_config SET shadow_mode=1 WHERE tenant_id=?",
                     ("retail_demo_1",))
        conn.commit()
    finally:
        conn.close()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "我要退款"})
        body = jbody(raw)
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                          "retail_demo_1.db"))
        try:
            from base.workflow.closure import ensure_schema as _ens
            _ens(db)  # 影子路径跳过退款执行器→refunds 表可能未建（幂等补建）
            n_events = db.execute("SELECT COUNT(*) FROM billable_events"
                                  ).fetchone()[0]
            n_refunds = db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0]
        finally:
            db.close()
        ok4 = (st == 200 and body.get("shadow") is True
               and body["billable"] is False
               and body["answer"].startswith("影子建议（不对外发送，合成演示数据）")
               and n_events == 0 and n_refunds == 0)
        # S5 促升真实化段（SEC1 T04，授权=tasks T04/specs S5）：达标报告→promote
        # →断言真实库态 shadow_mode=0（去手工 UPDATE 验证手段=检查严格化）→
        # 促升后 chat 零影子标注+正常计量。finally 复原=安全网（非验证手段）。
        from tests.helpers import jbody as _jbody
        good = os.path.join(REPO_ROOT, "exports",
                            "shadow_report_0sec1-accept4.md")  # "0"<日期=排序防污染检查 3 reports[-1]
        with open(good, "w", encoding="utf-8") as f:
            f.write("# 影子模式反事实报告（retail_demo_1）｜合成演示数据\n\n"
                    "- tenant_id=retail_demo_1\n- shadow_threshold=0.8\n"
                    "- 自动解决率=resolved 120/136=auto_resolve_rate=88.2%\n"
                    "- 误判率=判定≠期望 0/136=mismatch_rate=0.0%\n"
                    "- recommendation=promote\n")
        admin_token = login(BASE, "admin_1", "Admin-Demo-2026")
        st_p, raw_p = post(BASE, "/api/shadow/promote", token=admin_token,
                           body={"report": "shadow_report_0sec1-accept4.md"})
        conn2 = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                             "platform.db"))
        try:
            real_mode = conn2.execute(
                "SELECT shadow_mode FROM tenant_config WHERE tenant_id=?",
                ("retail_demo_1",)).fetchone()[0]
        finally:
            conn2.close()
        st_c2, raw_c2 = post(BASE, "/api/chat", token=admin_token,
                             body={"session_id": None,
                                   "text": "我要退款 订单 SO-1-002"})
        body2 = _jbody(raw_c2)
        audit_p = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
        promoted_rows = []
        if os.path.exists(audit_p):
            with open(audit_p, encoding="utf-8") as _af:
                promoted_rows = [json.loads(_ln) for _ln in _af
                                 if _ln.strip()
                                 and json.loads(_ln).get("step")
                                 == "shadow_promoted"]
        ok4 = ok4 and st_p == 200 and real_mode == 0 \
            and "shadow" not in body2 and body2["billable"] is True \
            and len(promoted_rows) >= 1
        os.remove(good)
        check(4, "影子期零计量零副作用+促升真实化：shadow=true+前缀+billable="
                 "false+表零写入（零外发=响应标注）→promote 后真实库态 "
                 "shadow_mode=0（去手工 UPDATE 验证=检查严格化）→促升后 chat "
                 "零影子标注+计量恢复",
              ok4)
    finally:
        stop_server(proc)
        conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                            "platform.db"))
        try:
            conn.execute("UPDATE tenant_config SET shadow_mode=0 WHERE tenant_id=?",
                         ("retail_demo_1",))
            conn.commit()
        finally:
            conn.close()

    # 检查 5：发布闸（快照一致=PASS；gate 内 run_eval 用例 14 先行写快照）
    from scripts.check_change_trigger import evaluate
    ok5, changed, message = evaluate()
    check(5, "发布闸：四类状态哈希与最近回归快照一致（gate 内 run_eval 先行）",
          ok5 is True, message or "一致")

    # 检查 6：发布闸反向红（篡改副本快照→FAIL+差异类别；不触真快照）
    with tempfile.TemporaryDirectory() as d:
        snap = json.load(open(os.path.join(REPO_ROOT, "data", "eval",
                                           ".last_regression_state.json"),
                              encoding="utf-8"))
        snap["packs"] = "0" * 64
        bad = os.path.join(d, "bad_snapshot.json")
        json.dump(snap, open(bad, "w", encoding="utf-8"))
        ok6, changed6, message6 = evaluate(snapshot_path=bad)
        check(6, "发布闸反向红：篡改副本→FAIL+差异类别如实（回归红不许发布）",
              ok6 is False and changed6 == ["packs"] and "须先跑全量回归" in message6,
              message6)

    finish()


if __name__ == "__main__":
    main()
