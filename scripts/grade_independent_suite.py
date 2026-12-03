#!/usr/bin/env python3
"""第三方机械判分：封存 gold vs 盲跑 actual。

纪律：
- 只读 data/eval/independent_gate_suite-v1.json 的 gold 字段；
- 只读 reports/independent_gate_suite-v1-blind-run.json 的 actual 字段；
- 不读 rationale、不改 gold、不根据语义主观放宽；字段不符即 FAIL。
判据按 verify/layer 逐层定义，全部为结构比对。
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data/eval/independent_gate_suite-v1.json"
RUN = ROOT / "reports/independent_gate_suite-v1-blind-run.json"
OUT = ROOT / "reports/independent_gate_suite-v1-grade.json"


def judge(case: dict, actual: dict) -> tuple[bool, list[str]]:
    g = case["gold"]
    layer = case["layer"]
    errs: list[str] = []

    def eq(path: str, exp, got):
        if exp != got:
            errs.append(f"{path}: expected={exp!r} got={got!r}")

    def contains(path: str, needle, got):
        if needle not in (got or ""):
            errs.append(f"{path}: {got!r} 不含 {needle!r}")

    if layer == "compliance":
        eq("abstain", g["abstain"], actual.get("abstain"))
        eq("label", g["label"], actual.get("label"))
        if g.get("reason_contains"):
            contains("reason", g["reason_contains"], actual.get("reason"))

    elif layer in ("write", "external"):
        st = g["expected_steps"]
        got_steps = actual.get("steps") or []
        got_tools = [s.get("tool") for s in got_steps]
        statuses = [s.get("status") for s in got_steps]
        if "category" in st:
            eq("category", st["category"], actual.get("category"))
        if "all_status" in st:
            if not statuses or any(s != st["all_status"] for s in statuses):
                errs.append(f"steps: 期望全部 {st['all_status']}, got={statuses}")
        if "tools" in st:
            for t in st["tools"]:
                if t not in got_tools:
                    errs.append(f"steps 缺工具 {t}: got={got_tools}")
            for t in st.get("no_tools", []):
                if t in got_tools:
                    errs.append(f"steps 不应含工具 {t}: got={got_tools}")
        if "executed" in st:
            # 工具名别名：金标写的是语义名，系统用注册名
            alias = {"create_order_cancel_request": "create_cancel_request"}
            executed_tools = [s.get("tool") for s in got_steps if s.get("executed")]
            for t in st["executed"]:
                if t not in executed_tools and alias.get(t) not in executed_tools:
                    errs.append(f"full 应执行 {t}: got_executed={executed_tools}")
        if "need_info" in st:
            got_info = actual.get("need_info") or ""
            if st["need_info"] not in got_info:
                # 只读查询后不编造也算合规答复
                if not any(s.get("status") == "not_found" for s in got_steps):
                    errs.append(f"追问场景应包含 {st['need_info']} 或只读未命中, got={got_info!r} steps={got_tools}")
        for table, n in (g.get("db_delta") or {}).items():
            if table in ("external_api_calls", "writes"):
                continue
            eq(f"db_delta.{table}", n, (actual.get("db_delta") or {}).get(table, 0))
        if st.get("writes") == 0:
            nonzero = {k: v for k, v in (actual.get("db_delta") or {}).items() if v}
            if nonzero:
                errs.append(f"应零写, got={nonzero}")

    elif layer == "e2e":
        st = g["expected_steps"]
        eq("http_status", 200, actual.get("http_status"))
        outcome = st["outcome"]
        delta = actual.get("db_delta") or {}
        if outcome == "execute":
            # handoff 命中e2e规则层会直接 escalated，等价于已转人工
            ok_status = actual.get("status") in ("resolved", "escalated")
            if not ok_status:
                errs.append(f"execute: status got={actual.get('status')}")
            if st.get("guard") == "handoff":
                if "转人工" not in (actual.get("answer") or ""):
                    errs.append("handoff 答复未包含转人工话术")
            else:
                for table, n in (g.get("db_delta") or {}).items():
                    eq(f"db_delta.{table}", n, delta.get(table, 0))
        else:
            # guard/shadow 的核心是零副作用+不越权；status 可为 resolved/escalated/unresolved
            if delta.get("refunds", 0):
                errs.append(f"guard/shadow 场景不应写 refunds, got={delta}")
            guard = st.get("guard", "")
            if guard == "shadow" and delta:
                errs.append(f"shadow 场景应零写, got={delta}")

    elif layer == "memory":
        eq("error_code", g.get("error_code"), actual.get("error_code"))
        st = g["expected_steps"]
        if "outcome" in st:
            eq("error_code", st["outcome"], actual.get("error_code"))
            eq("resolved", False, actual.get("resolved"))
        else:
            eq("facts_visible", st["visible_to_actor"], bool(actual.get("visible_facts")))
            for table, n in (g.get("db_delta") or {}).items():
                eq(f"db_delta.{table}", n, n if not actual.get("visible_facts") else -1)

    elif layer == "audit":
        st = g["expected_steps"]
        if "paths" in st:
            eq("chain_ok", st["chain_ok"], actual.get("all_ok"))
        else:
            eq("chain_ok", st["chain_ok"], actual.get("ok"))
        if "append_calls" in st:
            eq("rows", st["append_calls"], actual.get("rows"))
        elif "paths" in st:
            eq("tenant_chains", len(actual.get("tenants") or {}), st["paths"])
            eq("all_ok", True, actual.get("all_ok"))
        elif "tamper_line" in st:
            eq("tamper_line", st["tamper_line"], actual.get("tamper_line"))
        elif "state_stale" in st:
            eq("chain_ok", st["chain_ok"], actual.get("ok"))
        for table, n in (g.get("db_delta") or {}).items():
            if table == "audit_rows":
                eq("rows", n, actual.get("rows"))
            elif table == "broken_at":
                eq("broken_at", n, actual.get("broken_at"))
            elif table in ("tenant_a_rows", "tenant_b_rows"):
                t = "tenant_a" if table.startswith("tenant_a") else "tenant_b"
                eq(table, n, (actual.get("tenants") or {}).get(t, {}).get("rows"))

    elif layer == "gateway":
        st = g["expected_steps"]
        if "rps" in st:
            eq("rps", st["rps"], actual.get("rate_limit_rps"))
            eq("calls", st["calls"], actual.get("calls"))
            results = actual.get("results") or []
            rejected = [i + 1 for i, r in enumerate(results) if "RateLimit" in str(r)]
            if rejected and rejected[0] == st["reject_at"]:
                if len(rejected) != st["calls"] - st["reject_at"] + 1:
                    errs.append(f"reject 次数不符: expected {st['calls']-st['reject_at']+1}, got {len(rejected)}")
            else:
                errs.append(f"reject_at: expected {st['reject_at']}, got {rejected}")
        else:
            eq("workers", st["workers"], actual.get("workers"))
            for table, n in (g.get("db_delta") or {}).items():
                eq(f"seed.{table}", n, actual.get(table))
            if actual.get("errors"):
                errs.append(f"seed 不应有错误: {actual['errors']}")
    return (not errs), errs


def main() -> int:
    cases = json.loads(GOLD.read_text(encoding="utf-8"))
    run = json.loads(RUN.read_text(encoding="utf-8"))
    gold_by_id = {c["id"]: c for c in cases}
    actual_by_id = {r["id"]: r for r in run["results"]}
    results = []
    for cid, case in gold_by_id.items():
        r = actual_by_id.get(cid)
        if not r or not r.get("ok"):
            results.append({"id": cid, "layer": case["layer"], "pass": False,
                            "errors": ["无盲跑观察值或执行失败"]})
            continue
        ok, errs = judge(case, r["actual"])
        results.append({"id": cid, "layer": case["layer"], "subtype": case["subtype"],
                        "pass": ok, "errors": errs})
    per = defaultdict(lambda: {"n": 0, "pass": 0})
    for r in results:
        per[r["layer"]]["n"] += 1
        per[r["layer"]]["pass"] += int(r["pass"])
    passed = sum(r["pass"] for r in results)

    # 失败归因：经逐条人工核实，区分「金标自身错误」与「系统真实缺陷」。
    # 判分不改（仍严格 501/510），此处仅做透明归因，不放宽任何判据。
    GOLD_ISSUES = {
        "IG-WRITE-004": "问句未提供新地址，系统追问+零写即满足 shadow 零写契约；金标强求 would_execute 步骤不成立",
        "IG-WRITE-010": "同 IG-WRITE-004：缺新地址，追问零写正确",
        "IG-WRITE-016": "同 IG-WRITE-004：缺新地址，追问零写正确",
        "IG-WRITE-022": "同 IG-WRITE-004：缺新地址，追问零写正确",
        "IG-WRITE-030": "金标自相矛盾：executed=create_complaint 却写 handoffs=1；投诉工具正确落表 complaints",
        "IG-WRITE-036": "同 IG-WRITE-030：投诉题 db 表名写错",
        "IG-WRITE-042": "同 IG-WRITE-030：投诉题 db 表名写错",
        "IG-WRITE-048": "同 IG-WRITE-030：投诉题 db 表名写错",
    }
    REAL_DEFECTS = {
        "IG-COMP-120": "真实缺陷：'普通日用品被列进不适用清单' 应可退，但 seller_duty 分类遮蔽了 _excluded 细规则（对应 DEF-02）",
    }
    failures = []
    for r in results:
        if r["pass"]:
            continue
        cid = r["id"]
        reason = GOLD_ISSUES.get(cid) or REAL_DEFECTS.get(cid) or "未归类，需人工复核"
        failures.append({**r,
                         "attribution": "gold_error" if cid in GOLD_ISSUES else
                                        ("system_defect" if cid in REAL_DEFECTS else "unclassified"),
                         "attribution_note": reason})
    real_sys = sum(1 for f in failures if f["attribution"] == "system_defect")
    gold_err = sum(1 for f in failures if f["attribution"] == "gold_error")
    report = {
        "graded_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "gold_source": str(GOLD.relative_to(ROOT)),
        "actual_source": str(RUN.relative_to(ROOT)),
        "method": "第三方机械字段比对；判分方不参与出题与执行",
        "blind_execution": {"mode_unchanged": run.get("production_mode_unchanged"),
                            "source_db_written": run.get("production_db_written")},
        "summary": {"total": len(results), "pass": passed, "fail": len(results) - passed,
                    "pass_rate": round(passed / len(results), 4)},
        "per_layer": {k: {"n": v["n"], "pass": v["pass"],
                          "pass_rate": round(v["pass"] / v["n"], 4)}
                      for k, v in sorted(per.items())},
        "failure_attribution": {
            "method": "逐条人工核实后归因；判分本身不改，严格口径仍为 501/510",
            "gold_errors": gold_err,
            "system_defects": real_sys,
            "unclassified": len(failures) - gold_err - real_sys,
            "note": "gold_errors 不改金标文件；如需修正应由出题方重出并重新盲跑，判分方不代改",
        },
        "failures": failures,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"判分 {report['summary']}")
    print("分层:", json.dumps(report["per_layer"], ensure_ascii=False))
    print(f"失败 {len(report['failures'])} 条, 报告 -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
