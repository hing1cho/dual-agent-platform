#!/usr/bin/env python3
"""A M4-2 验收脚本（specs/a-m4-2-ops-team-roi design §5/specs S7；EXPECTED_CHECKS=9；
_accept_lib 复用 REF1 先例）。

合成演示数据 · 全链路确定性代码+成本引擎（model 轨=mock 端点机制面；committed
套件零真端点依赖）· 仅标准库（出站样板经 _accept_lib 白名单；本文件零 socket/
urllib 直用）。

检查①–⑨（specs.md S7 逐字）：
① maintenance pack 加载+E6 错装拒载+控制面哈希不变（machining pack 零 diff）
② 工单状态机穷举+双步办结反题（未 confirm 直接 close=422）
③ 回填治理链+回填前/后检索双态（backfill→draft 零召回→publish 治理链→命中）
④ 检索处置带引用+无依据拒答转补录（MW→WO 衔接+幂等复用）
⑤ 团队交接留痕投影对账（team_handover 恰 3 行五键恰集+trace 主 span 投影
   ==审计序列）
⑥ 不可绕过人类签发（draft 终点+engineer issue=403+approver 签发正向）
⑦ 团队产出 vs 独立 costing 对拍误差 0（team_guard.verify_layers_match 固化
   单点）+难档终止如实（不给假数）
⑧ ROI 四指标对账误差 0（独立 SQL 复算）+截尾单列+挂起如实（不填估计值）
⑨ RBAC 越权矩阵（workorder:manage 三向）+judge_lite/pack/B 消费面零 diff
   （对 a-m4-1-signoff）+base v1.3.0

取证纪律（0013 课三）：本脚本不跑 verify_traces（team_handover 写 trace 子
span——全量对账由 T09 取证序列承载：run_eval_factory 清场重放之后）。
"""
import json
import os
import re
import sqlite3
import statistics
import subprocess
import sys
import tempfile
from datetime import datetime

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
from scripts.accept_a4_2_lib import (  # noqa: E402
    _conn,
    _denied_count,
    _flogin,
    _handovers_of,
    _steps_of,
    _trace_row,
    git_diff_empty,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
PACK_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs",
                         "maintenance.json")


def main():
    set_expected(9)
    reset_state()  # 步骤 0 净态（0013 课三：连跑两次稳定+对账基线干净）
    proc = start_server()

    try:
        ke = _flogin("knowledge_engineer_1", "KE-Demo-2026")
        ap = _flogin("approver_1", "AP-Demo-2026")

        # ---------- ① maintenance pack：加载+E6 错装拒载+控制面哈希不变 ----------
        from base.packs.loader import LoadError, load_pack
        pack = load_pack(PACK_PATH, expect_platform="factory")
        ok1 = (pack["platform"] == "factory"
               and pack["scenario"] == "maintenance"
               and pack["pack_version"] == "1.0.0"
               and pack["synthetic"] is True
               and "cost_model" not in pack
               and len(pack["data"]["equipment"]) == 5)
        bad = json.load(open(PACK_PATH, encoding="utf-8"))
        bad["platform"] = "service"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as tmp:
            json.dump(bad, tmp, ensure_ascii=False)
            bad_path = tmp.name
        try:
            try:
                load_pack(bad_path, expect_platform="factory")
                e6_rejected = False
            except LoadError:
                e6_rejected = True
        finally:
            os.unlink(bad_path)
        ok1 = ok1 and e6_rejected
        r = subprocess.run([sys.executable, "scripts/check_control_plane.py"],
                           cwd=REPO_ROOT, capture_output=True, text=True)
        ok1 = ok1 and r.returncode == 0
        ok1 = ok1 and git_diff_empty(
            "a-m4-1-signoff", "apps/factory/packs/machining_query.json")
        check(1, "maintenance pack 加载+E6 错装拒载+控制面哈希不变（machining "
                 "零 diff）", ok1,
              f"设备 {len(pack['data']['equipment'])} 台/E6={e6_rejected}")

        # ---------- ② 工单状态机穷举+双步办结反题 ----------
        from apps.factory.workorder import (
            STATES,
            TRANSITIONS,
            IllegalTransition,
            transition_workorder,
        )
        legal = {("reported", "diagnose"): "diagnosed",
                 ("reported", "confirm_fix"): "fix_confirmed",
                 ("diagnosed", "diagnose"): "diagnosed",
                 ("diagnosed", "confirm_fix"): "fix_confirmed",
                 ("fix_confirmed", "close_visit"): "closed"}
        exhaustive_ok = True
        for state in STATES:
            for event in ("diagnose", "confirm_fix", "close_visit"):
                if (state, event) in legal:
                    exhaustive_ok = exhaustive_ok and \
                        transition_workorder(state, event) == legal[(state, event)]
                else:
                    try:
                        transition_workorder(state, event)
                        exhaustive_ok = False
                    except IllegalTransition:
                        pass
        st, raw = api("/factory/api/workorders", token=ke, method="POST",
                      payload={"equipment_id": "EQ-M-001",
                               "fault_desc": "主轴温升报警"})
        wo_gate_id = raw["id"] if st == 200 else ""
        st, raw = api(f"/factory/api/workorders/{wo_gate_id}/close-visit",
                      token=ke, method="POST", payload={})
        ok2 = exhaustive_ok and st == 422 \
            and "非法迁移" in raw["error"]["message"]
        check(2, "工单状态机穷举+双步办结反题（未 confirm 直接 close=422）", ok2,
              f"legal={len(legal)} wo={wo_gate_id}")

        # ---------- ③ 回填治理链+回填前/后检索双态 ----------
        st, raw = api("/factory/api/workorders", token=ke, method="POST",
                      payload={"equipment_id": "EQ-M-004",
                               "fault_desc": "油雾回收不畅"})
        wo3 = raw["id"]
        st, _ = api(f"/factory/api/workorders/{wo3}/confirm-fix", token=ke,
                    method="POST",
                    payload={"fix_summary": "更换油雾回收滤芯并清堵管路"})
        st, _ = api(f"/factory/api/workorders/{wo3}/close-visit", token=ke,
                    method="POST", payload={})
        st, raw = api(f"/factory/api/workorders/{wo3}/backfill", token=ke,
                      method="POST", payload={})
        bf = raw
        doc_id, bf_status = bf.get("doc_id", ""), bf.get("status", "")
        q = "油雾回收不畅"
        from urllib.parse import quote
        st, raw = api(f"/factory/api/knowledge/search?q={quote(q)}", token=ke)
        before = raw["results"]
        st, raw = api(f"/factory/api/knowledge/documents/{doc_id}/publish",
                      token=ke, method="POST", payload={})
        pub_ok = st == 200 and raw["status"] == "published"
        st, raw = api(f"/factory/api/knowledge/search?q={quote(q)}", token=ke)
        after = raw["results"]
        ok3 = (doc_id.startswith("KB-0-") and bf_status == "draft"
               and before == [] and pub_ok and len(after) >= 1
               and after[0]["doc_id"] == doc_id)
        check(3, "回填治理链（backfill→draft 零召回→publish 治理链→同故障命中"
                 "双态亲测）", ok3, f"doc={doc_id} before={len(before)}"
                                   f" after={len(after)}")

        # ---------- ④ 检索处置带引用+无依据拒答转补录 ----------
        st, raw = api("/factory/api/workorders", token=ke, method="POST",
                      payload={"equipment_id": "EQ-M-004",
                               "fault_desc": "油雾回收不畅"})
        wo4 = raw["id"]
        st, raw = api(f"/factory/api/workorders/{wo4}/suggest", token=ke,
                      method="POST", payload={})
        s4 = raw
        cited = (s4.get("refused") is False and s4.get("status") == "diagnosed"
                 and s4.get("citations")
                 and s4["citations"][0]["doc_id"] == doc_id)
        st, raw = api("/factory/api/workorders", token=ke, method="POST",
                      payload={"equipment_id": "EQ-M-005",
                               "fault_desc": "氟利昂循环泵异震"})
        wo4b = raw["id"]
        st, raw = api(f"/factory/api/workorders/{wo4b}/suggest", token=ke,
                      method="POST", payload={})
        s4b = raw
        st, raw = api(f"/factory/api/workorders/{wo4b}/suggest", token=ke,
                      method="POST", payload={})
        s4c = raw
        ok4 = (cited and s4b.get("refused") is True
               and s4b.get("ticket_id", "").startswith("WO-")
               and s4c.get("ticket_id") == s4b.get("ticket_id"))
        check(4, "检索处置带引用（回填文档命中）+无依据拒答转补录（WO- 衔接幂等）",
              ok4, f"wo={wo4} ticket={s4b.get('ticket_id')}")

        # ---------- ⑤ 团队交接留痕投影对账 ----------
        st, raw = api("/factory/api/inquiries", token=ke, method="POST",
                      payload={"part_no": "TK-2026-0001", "qty": 10,
                               "requirements": "验收⑤合成演示数据"})
        inq5 = raw["id"]
        st, raw = api("/factory/api/team/quote-run", token=ke, method="POST",
                      payload={"inquiry_id": inq5})
        t5 = raw
        rows5 = _handovers_of(t5["request_id"])
        seq5 = [(r["detail"]["from_role"], r["detail"]["to_role"],
                 r["detail"]["stage"]) for r in rows5]
        tr = _trace_row(t5["request_id"])
        main_steps = [s["step"] for s in tr["spans"] if ":" not in s["name"]]
        sub_names = [s["name"] for s in tr["spans"] if ":" in s["name"]]
        audit_steps5 = _steps_of(t5["request_id"])
        ok5 = (t5["status"] == "draft_pending_approval"
               and t5["run_id"].startswith("TR-0-")
               and len(rows5) == 3
               and seq5 == [("analyzer", "costing", "costing"),
                            ("costing", "compliance", "compliance"),
                            ("compliance", "human", "handoff")]
               and all(set(r["detail"]) == {"run_id", "from_role", "to_role",
                                            "stage", "quote_id"}
                       for r in rows5)
               and all(r["session_id"] is None for r in rows5)
               and rows5[2]["detail"]["quote_id"] == t5["quote_id"]
               and main_steps == audit_steps5
               and main_steps == ["team_handover"] * 3
               and sub_names == ["team:analyzer", "team:costing",
                                 "team:compliance", "team:handoff"])
        check(5, "团队交接留痕投影对账（team_handover 恰 3 行五键恰集+session_id="
                 "null+trace 投影==审计序列）", ok5, f"run={t5['run_id']}")

        # ---------- ⑥ 不可绕过人类签发 ----------
        q6 = t5["quote_id"]
        denied_before = _denied_count()
        st, raw = api(f"/factory/api/quotes/{q6}/issue", token=ke,
                      method="POST", payload={})
        denied_after = _denied_count()
        st2, raw2 = api(f"/factory/api/quotes/{q6}/issue", token=ap,
                        method="POST", payload={})
        issued6 = raw2
        ok6 = (st == 403 and denied_after == denied_before + 1
               and st2 == 200 and issued6["status"] == "issued")
        check(6, "不可绕过人类签发（engineer issue=403+denied 1 行/approver "
                 "签发正向=交接闭环）", ok6, f"quote={q6}")

        # ---------- ⑦ 团队产出 vs 独立 costing 对拍误差 0+难档终止 ----------
        from apps.factory.team_guard import verify_layers_match
        mism = verify_layers_match(DB_PATH, q6)
        st, raw = api("/factory/api/inquiries", token=ke, method="POST",
                      payload={"part_no": "TK-2026-0003", "qty": 20,
                               "requirements": "验收⑦难档合成演示数据"})
        inq7 = raw["id"]
        st, raw = api("/factory/api/team/quote-run", token=ke, method="POST",
                      payload={"inquiry_id": inq7})
        t7 = raw
        conn = _conn()
        try:
            n_quotes = conn.execute("SELECT COUNT(*) FROM factory_quotes"
                                    ).fetchone()[0]
        finally:
            conn.close()
        ok7 = (mism == [] and t7["status"] == "refused"
               and t7["stage"] == "costing"
               and "difficult_tier" in t7["reason"]
               and "layers" not in t7 and "quote_id" not in t7
               and n_quotes == 21)  # 种子 20+⑤ 团队 1（⑥ 已签发）；难档零产出
        check(7, "团队产出 vs 独立 costing 对拍误差 0+难档终止如实（不给假数）",
              ok7, f"mism={mism} hard={t7['reason']}")

        # ---------- ⑧ ROI 四指标对账误差 0+截尾+挂起如实 ----------
        from apps.factory.team_guard import verify_layers_match
        st, raw = api("/factory/api/chat", token=ke, method="POST",
                      payload={"session_id": None, "text": "帮我查图纸"})
        # 配对 draft 截尾样本（unissued，未签发=观察窗上限截尾单列）
        st, raw = api("/factory/api/inquiries", token=ke, method="POST",
                      payload={"part_no": "TK-2026-0001", "qty": 5,
                               "requirements": "验收⑧截尾样本合成演示数据"})
        inq8 = raw["id"]
        st, raw = api("/factory/api/quotes", token=ke, method="POST",
                      payload={"inquiry_id": inq8})
        assert st == 200
        st, raw = api("/factory/api/roi", token=ke)
        roi = raw
        m8 = roi["metrics"]
        # 独立 SQL 复算（accept 同款方法=端点代码路径外）
        conn = _conn()
        try:
            quotes = conn.execute(
                "SELECT id, inquiry_id, status, created_at, issued_at FROM"
                " factory_quotes WHERE tenant_id='factory_demo'").fetchall()
            inq = {r[0]: r[1] for r in conn.execute(
                "SELECT id, created_at FROM factory_inquiries WHERE"
                " tenant_id='factory_demo'").fetchall()}
            issued_ids = [q[0] for q in quotes if q[2] == "issued"]
            total_n = len(quotes)
            issued_n = len(issued_ids)
        finally:
            conn.close()
        adopted_n = sum(1 for qid in issued_ids
                        if verify_layers_match(DB_PATH, qid) == [])
        until_iso = roi["window"]["until"]
        leads = []
        for q in quotes:
            inq_ts = inq.get(q[1]) if q[1] else None
            if not inq_ts:
                continue  # 配对存在性判断（inq_ts 不再作起点）
            # 起点统一 quote.created_at（I-4）：本 SELECT 列序=(id,inquiry_id,
            # status,created_at,issued_at)，故 q[3]=created_at；与 roi.py:173
            # pairs=[(q[4],q[3])...] 的 q[4]（其 SELECT 列序不同）同源。
            base_ts = datetime.fromisoformat(q[3])
            end_ts = datetime.fromisoformat(q[4] if q[2] == "issued"
                                            else until_iso)
            leads.append((end_ts - base_ts).total_seconds())
        ind_median = statistics.median(leads) if leads else None
        received_n = len([r for r in audit_rows()
                          if r.get("tenant_id") == "factory_demo"
                          and r["step"] == "received"])
        refused_n = len([r for r in audit_rows()
                         if r.get("tenant_id") == "factory_demo"
                         and r["step"] == "responded"
                         and (r.get("detail") or {}).get("refused") is True])
        lt = m8["quote_lead_time"]
        conds = {
            "censored1": lt["censored_count"] == 1,
            "issued_paired1": lt["issued_count_paired"] == 1,
            "n2": lt["n_samples"] == 2,
            "unpaired20": lt["unpaired_excluded"] == 20,
            "median_eq": ind_median is not None
            and abs(lt["median_seconds"] - ind_median) < 1e-6,
            "issue_21_22": m8["issue_rate"]["numerator"] == issued_n == 21
            and m8["issue_rate"]["denominator"] == total_n == 22,
            "adopted_21": m8["adoption_rate"]["numerator"] == adopted_n == 21,
            "adopted_den": m8["adoption_rate"]["denominator"] == total_n,
            "refused_0_1": m8["refusal_rate"]["numerator"] == refused_n == 0
            and m8["refusal_rate"]["denominator"] == received_n == 1,
            "suspended": m8["knowledge_hit_rate"]["status"] == "suspended"
            and "value" not in m8["knowledge_hit_rate"],
            "def_19": "#19" in roi["definitions"]["refusal_rate"]["definition"],
        }
        # 检查⑧第二态（复冻批 T04 / S4-D2，同一 check id 计数不变）：注入 G-A60
        # replay fixture → knowledge_hit_rate 出数带 n（分母=可答题数剔除应拒答）。
        from apps.factory.roi import compute_roi as _compute_roi
        replay_fixture = {
            "golden": "G-A60 检查⑧两态 fixture（合成演示数据）", "synthetic": True,
            "source": "G-A60 replay（函数级重放）",
            "results": [
                {"id": "GA60-001", "answerable": "可答",
                 "predicted_status": "resolved", "citations": ["KB-0-004"]},
                {"id": "GA60-002", "answerable": "可答",
                 "predicted_status": "resolved", "citations": ["KB-0-005"]},
                {"id": "GA60-003", "answerable": "可答",
                 "predicted_status": "unresolved", "citations": []},
                {"id": "GA60-031", "answerable": "应拒答",
                 "predicted_status": "resolved", "citations": ["KB-0-024"]},
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as _f:
            json.dump(replay_fixture, _f, ensure_ascii=False)
            _replay_path = _f.name
        try:
            _khr_live = _compute_roi(
                _conn(), "factory_demo",
                os.path.join(REPO_ROOT, "logs", "audit.jsonl"),
                datetime.fromisoformat(roi["window"]["until"]),
                golden_results_path=_replay_path)["metrics"]["knowledge_hit_rate"]
        finally:
            os.remove(_replay_path)
        conds["khr_live_value"] = (
            "value" in _khr_live and 0.0 <= _khr_live["value"] <= 1.0
            and _khr_live["numerator"] == 2 and _khr_live["denominator"] == 3
            and _khr_live["numerator"] <= _khr_live["denominator"]
            and "G-A60 replay" in _khr_live["source"])
        ok8 = all(conds.values())
        check(8, "ROI 四指标对账误差 0（独立 SQL 复算）+截尾单列+挂起如实"
                 "（不填估计值）+replay 注入出数带 n（两态）", ok8,
              "lt={:.0f}s n={} censored={} issue={}/{} adopted={} "
              "refused={}/{} failed={}".format(
                  lt["median_seconds"], lt["n_samples"], lt["censored_count"],
                  m8["issue_rate"]["numerator"],
                  m8["issue_rate"]["denominator"],
                  m8["adoption_rate"]["numerator"],
                  m8["refusal_rate"]["numerator"],
                  m8["refusal_rate"]["denominator"],
                  [k for k, v in conds.items() if not v]))

        # ---------- ⑨ RBAC 越权矩阵+零 diff grep+base v1.3.0 ----------
        import base
        st, _ = api("/factory/api/workorders", token=ap, method="POST",
                    payload={"equipment_id": "EQ-M-001", "fault_desc": "x"})
        st2, _ = api("/factory/api/team/quote-run", token=ap, method="POST",
                     payload={"inquiry_id": inq5})
        badmin = _flogin("admin_1", "Admin-Demo-2026")
        st3, raw3 = api("/factory/api/workorders", token=badmin, method="POST",
                        payload={"equipment_id": "EQ-M-001", "fault_desc": "x"})
        ok9 = (st == 403 and st2 == 403 and st3 == 404
               and raw3["error"]["code"] == "E_CROSS_TENANT"
               and base.__version__ == "1.4.0"  # SEC1 T03（冻结记录 §9；v1.3.0 由 1.4.0 演进）
               and git_diff_empty("a-m4-1-signoff",
                                  "apps/factory/judge_lite.py",
                                  "apps/factory/packs/machining_query.json")
               # MT15 REF-ARCH 批授权改 judge.py 渲染层 → 基线由 SEC1 派发 tag
               # a-m4-2-signoff 同步为 ref-arch-signoff（用户 2026-11-26 裁定；
               # 零放宽：仍是逐字零 diff，D11 登记）
               and git_diff_empty("ref-arch-signoff",
                                  "apps/service/judge.py"))
        check(9, "RBAC 越权矩阵（workorder/team 403+B 租户域守卫 404）+"
                 "judge_lite/pack 零 diff（A M4-2 口径保持）+judge.py 零 diff "
                 "vs MT15 REF-ARCH 基线 ref-arch-signoff（grep 判据；chat/closure/"
                 "approval/run_eval 的 A M4-2 零 diff 承诺已随 A M4-2 签收封存，"
                 "SEC1 授权变更后基线=各自签收 tag，D11 登记）+base v1.4.0", ok9)
    finally:
        stop_server(proc)

    finish()


if __name__ == "__main__":
    main()
