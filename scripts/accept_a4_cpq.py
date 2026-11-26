#!/usr/bin/env python3
"""A CPQ 验收脚本（A M4-1 T10，specs/a-m4-1-cpq design §8/CHANGE-PLAN-A4-CPQ-v1；
EXPECTED_CHECKS=9；_accept_lib 复用 REF1 先例）。

合成演示数据 · 全链路确定性代码+成本引擎（零模型调用）· 仅标准库（出站样板经
_accept_lib 白名单；本文件零 socket/urllib 直用）。

检查①–⑨（design §8 逐字）：
① 种子在位（费率卡 v1.0 逐字 10 参数+v1.1 draft 利润 0.26+本体行数 manifest 对账）
② 历史报价 40 逐层引擎重算误差 0（独立真值算式双实现对拍+手算 fixture 单测已护）
③ 快估四档两向亲测（易档值+标注；难档 refused 不给假数）
④ 端到端（询盘→草稿逐层+费率卡版本→issue→issued+签名+metered(quote_issued) 1 行）
⑤ 签发红线（发起人签发自身报价 403+denied 1 行=角色分离结构性阻断；模块层绑定
   校验=T05 单测 authorize 放行态自批拒[API 面自批自签被角色分离结构性不可达——
   D-T07-1]；draft verify=not_issued；approver issue 后 verify=valid）
⑥ bump 失效+回流验收题（outcome→publish v1.1→旧签名 rate_card_superseded 可复现
   ——FR-A05 验收列 D8=A 候选升级机器判据）
⑦ 解释页逐层下钻字段在场+HTML 合成标注
⑧ 计量接线（chat resolved=metered(resolution)/escalated+unresolved 恒无 metered+
   双 event_type 对账误差 0==billable_events GROUP BY）
⑨ RBAC 组合（quote:write/approve 四向 403 矩阵）+B 三角色矩阵零 diff+judge_lite/
   pack 零 diff grep（对 a-m3-signoff）

取证纪律（0013 课三）：本脚本不跑 verify_traces（cpq 审计行不写 trace——retested
先例；verify_traces 置于 T11 run_eval_factory 清场重放之后）。
"""
import json
import os
import re
import sqlite3
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import (  # noqa: E402
    api,
    audit_rows,
    check,
    finish,
    login,
    reset_state,
    set_expected,
    start_server,
    stop_server,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
CORPUS_DIR = os.path.join(REPO_ROOT, "data", "factory", "cpq")
JUDGE_LITE_SHA256 = "2610dac0500464e27d01733638bc1e2e7e57f76f7e0f10e43b6f9f929c0cf5c8"

VERBATIM_V10 = {
    "overhead_rate": 0.12, "profit_rate": 0.25, "tax_rate": 0.13,
    "yield_rate": 0.98, "blank_loss_rate": 0.05, "margin_mm": 3,
    "outsource_overhead_rate": 0.08, "season_uplift_rate": 0.15,
    "learning_curve_rate": 0.05, "quick_estimate_factor": 2.5,
}


def _rows_of(rid):
    return [r for r in audit_rows() if r.get("request_id") == rid]


def _steps_of(rid):
    return [r["step"] for r in _rows_of(rid)]


def _conn():
    return sqlite3.connect(DB_PATH)


def _billable_counts():
    conn = _conn()
    try:
        rows = conn.execute("SELECT event_type, COUNT(*) FROM billable_events"
                            " GROUP BY event_type").fetchall()
    finally:
        conn.close()
    return {k: n for k, n in rows}


def _metered_counts():
    counts = {}
    for r in audit_rows():
        if r["step"] == "metered":
            et = r["detail"]["event_type"]
            counts[et] = counts.get(et, 0) + 1
    return counts


def git_diff_empty(tag, *paths):
    r = subprocess.run(["git", "diff", tag, "--", *paths], cwd=REPO_ROOT,
                       capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == ""


def main():
    set_expected(9)
    reset_state()  # 步骤 0 净态（0009/0013 课三：重建种子+清审计——连跑两次稳定+
                    # 对账基线干净；先例=accept 家族 reset_state 同款）
    proc = start_server()

    try:
        # ---------- ① 种子在位 ----------
        st, body = api("/factory/api/auth/login",
                       {"username": "knowledge_engineer_1",
                        "password": "KE-Demo-2026"}, method="POST")
        ke = body["token"]
        st, body = api("/factory/api/auth/login",
                       {"username": "approver_1", "password": "AP-Demo-2026"},
                       method="POST")
        ap = body["token"]
        st, body = api("/factory/api/rate-cards", token=ap)
        rows = {r["version"]: r for r in body["rate_cards"]}
        ok1 = (st == 200 and len(rows) == 2
               and rows["v1.0"]["status"] == "published"
               and rows["v1.0"]["params"] == VERBATIM_V10  # 逐字 10 参数
               and rows["v1.1"]["status"] == "draft"
               and rows["v1.1"]["params"]["profit_rate"] == 0.26)
        with open(os.path.join(CORPUS_DIR, "manifest.json"), encoding="utf-8") as f:
            manifest = json.load(f)
        conn = _conn()
        try:
            db_counts = {
                "parts": conn.execute(
                    "SELECT COUNT(*) FROM factory_parts").fetchone()[0],
                "processes": conn.execute(
                    "SELECT COUNT(*) FROM factory_processes").fetchone()[0],
                "equipment": conn.execute(
                    "SELECT COUNT(*) FROM factory_equipment").fetchone()[0],
                "materials": conn.execute(
                    "SELECT COUNT(*) FROM factory_materials").fetchone()[0],
                "quotes": conn.execute(
                    "SELECT COUNT(*) FROM factory_quotes").fetchone()[0],
                "inquiries": conn.execute(
                    "SELECT COUNT(*) FROM factory_inquiries").fetchone()[0],
            }
        finally:
            conn.close()
        declared = manifest["tenants"]["factory_demo"]
        ok1 = ok1 and manifest["synthetic"] is True and manifest["seed"] == 20261120
        ok1 = ok1 and all(db_counts[k] == declared[k]
                          for k in ("parts", "processes", "equipment",
                                    "materials", "quotes", "inquiries"))
        check(1, "种子在位（费率卡逐字+本体 manifest 对账）", ok1,
              f"本体 {db_counts['parts']} 零件/{db_counts['quotes']} 报价[factory_demo]")

        # ---------- ② 历史报价 40 逐层引擎重算误差 0 ----------
        from apps.factory.costing import compute_layers
        from apps.factory.ratecard import RATE_CARD_V10_PARAMS
        rate_card = {"version": "v1.0", "params": RATE_CARD_V10_PARAMS}
        checked, mism = 0, []
        for tenant in ("factory_demo", "factory_demo_2"):
            with open(os.path.join(CORPUS_DIR, f"{tenant}.json"),
                      encoding="utf-8") as f:
                data = json.load(f)
            parts = {p["part_no"]: p for p in data["parts"]}
            equip = {e["equipment_id"]: e for e in data["equipment"]}
            materials = {m["grade"]: m for m in data["materials"]}
            proc_by_part = {}
            for pr in data["processes"]:
                proc_by_part.setdefault(pr["part_no"], []).append(pr)
            for q in data["quotes"]:
                stored = {l["layer"]: l["amount_cents"] for l in q["layers"]}
                l3 = next(l for l in q["layers"] if l["layer"] == "L3")
                result = compute_layers(
                    parts[q["part_no"]], proc_by_part[q["part_no"]], equip,
                    materials[parts[q["part_no"]]["material_grade"]], rate_card,
                    q["qty"], l3["inputs"]["season_flag"],
                    l3["inputs"]["repeat_flag"])
                eng = {l["layer"]: l["amount_cents"] for l in result["layers"]}
                if eng != stored or result["total_cents"] != q["total_cents"]:
                    mism.append(q["id"])
                checked += 1
        check(2, "历史报价 40 逐层引擎重算误差 0（双实现对拍）",
              checked == 40 and not mism, f"checked={checked} mism={mism[:3]}")

        # ---------- ③ 快估四档两向亲测 ----------
        st, body = api("/factory/api/inquiries", token=ke, method="POST",
                       payload={"part_no": "TK-2026-0001", "qty": 10,
                                "requirements": "快估易档（合成演示数据）"})
        inq_easy = body["id"]
        st, body = api(f"/factory/api/inquiries/{inq_easy}/quick-estimate",
                       token=ke, method="POST")
        ok3 = (st == 200 and body["tier"] == "small_easy"
               and body["quick_estimate"] == 1041163
               and body["quick_estimate_cents_label"]
               == "快估参考价，非正式报价，不进签发"
               and body["synthetic"] is True)
        st, body = api("/factory/api/inquiries", token=ke, method="POST",
                       payload={"part_no": "TK-2026-0003", "qty": 20,
                                "requirements": "快估难档（合成演示数据）"})
        inq_hard = body["id"]
        st, body = api(f"/factory/api/inquiries/{inq_hard}/quick-estimate",
                       token=ke, method="POST")
        ok3 = ok3 and st == 200 and body == {
            "refused": True, "reason": "difficult_tier_quick_track_disabled",
            "synthetic": True}
        check(3, "快估四档两向（易档值+标注/难档 refused 不给假数）", ok3)

        # ---------- ④ 端到端（询盘→草稿→issue→metered(quote_issued)） ----------
        st, body = api("/factory/api/quotes", token=ke, method="POST",
                       payload={"inquiry_id": inq_easy})
        ok4 = st == 200 and body["status"] == "draft"
        ok4 = ok4 and body["rate_card_version"] == "v1.0"
        ok4 = ok4 and [l["layer"] for l in body["layers"]] == \
            ["L1", "L2", "L3", "L4", "L5"]
        qid = body["id"]
        st, body = api(f"/factory/api/quotes/{qid}/issue", token=ap,
                       method="POST")
        ok4 = ok4 and st == 200 and body["status"] == "issued"
        ok4 = ok4 and body["billable"] is True and body["signature"]
        ok4 = ok4 and _steps_of(body["request_id"]) == ["cpq_event", "metered"]
        conn = _conn()
        try:
            be = conn.execute(
                "SELECT event_type, session_id, billing_id FROM billable_events"
                " WHERE request_id=?", (body["request_id"],)).fetchone()
        finally:
            conn.close()
        ok4 = ok4 and be[0] == "quote_issued" and be[1] is None \
            and be[2].startswith("BE-")
        check(4, "端到端（询盘→草稿→issue→issued+签名+metered 1 行）", ok4,
              f"quote={qid}")

        # ---------- ⑤ 签发红线 ----------
        st, body = api("/factory/api/quotes", token=ke, method="POST",
                       payload={"inquiry_id": inq_easy})
        q2 = body["id"]
        st, body = api(f"/factory/api/quotes/{q2}/issue", token=ke,
                       method="POST")  # 发起人签发自身报价=403（角色分离）
        denied_before = len([r for r in audit_rows() if r["step"] == "denied"])
        st2, body2 = api(f"/factory/api/quotes/{q2}/issue", token=ke,
                         method="POST")
        denied_after = len([r for r in audit_rows() if r["step"] == "denied"])
        ok5 = st == 403 and body["error"]["code"] == "E_FORBIDDEN"
        ok5 = ok5 and denied_after == denied_before + 1  # denied 1 行
        st, body = api(f"/factory/api/quotes/{q2}/verify", token=ke)
        ok5 = ok5 and st == 200 and body == {"valid": False,
                                             "reason": "not_issued"}
        st, body = api(f"/factory/api/quotes/{qid}/verify", token=ap)
        ok5 = ok5 and st == 200 and body == {"valid": True}
        check(5, "签发红线（自批 403+denied 1 行/draft verify=not_issued/"
                 "issue 后 verify=valid）", ok5)

        # ---------- ⑥ bump 失效+回流验收题 ----------
        st, body = api(f"/factory/api/quotes/{qid}/outcome", token=ke,
                       method="POST",
                       payload={"won": True, "reason": "验收回流（合成演示数据）",
                                "actual_minutes": 39, "actual_yield": "0.98"})
        ok6 = st == 200 and _steps_of(body["request_id"]) == ["cpq_event"]
        st, body = api("/factory/api/rate-cards/v1.1/publish", token=ke,
                       method="POST")
        ok6 = ok6 and st == 200
        st, body = api(f"/factory/api/quotes/{qid}/verify", token=ap)
        ok6 = ok6 and st == 200 and body == {"valid": False,
                                             "reason": "rate_card_superseded"}
        check(6, "bump 失效+回流验收题（outcome→publish v1.1→旧签名失效可复现）",
              ok6)

        # ---------- ⑦ 解释页逐层下钻+HTML 标注 ----------
        st, body = api(f"/factory/api/quotes/{qid}/explanation", token=ap)
        ok7 = st == 200 and len(body["layers"]) == 5
        ok7 = ok7 and all({"layer", "name", "amount_cents", "inputs", "refs"}
                          == set(l) for l in body["layers"])
        ok7 = ok7 and all({"rate_card_version", "hours_source",
                           "process_card"} == set(l["refs"])
                          for l in body["layers"])
        ok7 = ok7 and body["notice"] == "合成演示数据"
        st, raw = api(f"/factory/api/quotes/{qid}/explanation/page", token=ap,
                      raw=True)
        html = raw.decode("utf-8")
        ok7 = ok7 and st == 200 and "合成演示数据" in html \
            and "草稿未签发" not in html
        check(7, "解释页逐层下钻字段+HTML 合成标注", ok7)

        # ---------- ⑧ 计量接线（chat 双向+对账误差 0） ----------
        st, body = api("/factory/api/chat", token=ke, method="POST",
                       payload={"session_id": None, "text": "帮我查图纸"})
        ok8 = (st == 200 and body["status"] == "resolved"
               and body["billable"] is True
               and _steps_of(body["request_id"]) == ["received", "judged",
                                                     "metered"])
        st, body = api("/factory/api/chat", token=ap, method="POST",
                       payload={"session_id": None, "text": "这个太贵了，我要投诉"})
        ok8 = ok8 and body["status"] == "escalated" \
            and body["billable"] is False \
            and _steps_of(body["request_id"]) == ["received", "judged",
                                                  "responded"]
        st, body = api("/factory/api/chat", token=ap, method="POST",
                       payload={"session_id": None, "text": "今天食堂吃什么"})
        ok8 = ok8 and body["status"] == "unresolved" \
            and body["billable"] is False \
            and "metered" not in _steps_of(body["request_id"])
        from apps.factory.recompute import recompute_by_type
        counts = recompute_by_type(os.path.join(REPO_ROOT, "logs",
                                                "audit.jsonl"), "factory_demo")
        ok8 = ok8 and counts == _billable_counts()  # 双 event_type 对账误差 0
        check(8, "计量接线（resolved=metered/escalated+unresolved 恒无/"
                 "对账误差 0）", ok8, f"counts={counts}")

        # ---------- ⑨ RBAC 组合+零 diff grep ----------
        st, _ = api("/factory/api/inquiries", token=ap, method="POST",
                    payload={"part_no": "TK-2026-0001", "qty": 5,
                             "requirements": "x"})
        st2, _ = api(f"/factory/api/quotes/{q2}/issue", token=ke, method="POST")
        st3, _ = api("/factory/api/quotes", token=ap, method="POST",
                     payload={"inquiry_id": inq_easy})
        st4, _ = api("/factory/api/inquiries", token=ap, method="POST",
                     payload={"part_no": "TK-2026-0001", "qty": 5,
                              "requirements": "y"})
        ok9 = st == 403 and st2 == 403 and st3 == 403 and st4 == 403
        # A M4-2 T08 严格化同步（specs/a-m4-2-ops-team-roi tasks T08+
        # CHANGE-PLAN-A4-2-v1 授权：T02 registry.json +maintenance 行=登记表合法
        # 加行，machining 行字面零 diff 断言保留[pack 本体零回归语义不变]——
        # 0013 课二方向性=对齐已登记变更，无放宽）
        ok9 = ok9 and git_diff_empty(
            "a-m3-signoff", "apps/factory/judge_lite.py",
            "apps/factory/packs/machining_query.json")  # judge_lite/pack 零 diff
        # SEC1 T10/D11：judge.py 零 diff 判据首立于 SEC1 派发基线 a-m4-2-signoff；
        # MT15 REF-ARCH 批（CHANGE-PLAN-MT15-REF-ARCH-v1，用户 2026-11-26 裁定）
        # 授权改 judge.py 渲染层 → 基线同步为 ref-arch-signoff（零放宽：仍逐字零 diff）；
        # chat/closure/approval/run_eval 的 A M4 期零 diff 承诺已随各签收 tag 封存
        ok9 = ok9 and git_diff_empty(
            "ref-arch-signoff", "apps/service/judge.py")
        check(9, "RBAC 四向 403 矩阵+judge_lite/pack 零 diff+judge.py 零 diff "
                 "vs ref-arch-signoff（MT15 REF-ARCH 基线 grep 判据）", ok9)
    finally:
        stop_server(proc)

    finish()


if __name__ == "__main__":
    main()
