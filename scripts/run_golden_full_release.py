#!/usr/bin/env python3
"""运行写操作双档 golden set：逐条在 shadow/full 档回放，对照 expected 判定 PASS/FAIL。

toolchain 层：handle_question 直调（本脚本）；
e2e 层：委托 run_golden_e2e.py 走真实 chat 路由（TestClient + 决策位 mock）。
隔离：临时库副本，源库零写入；档位用环境变量临时覆盖。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from base.tools.orchestrator import handle_question  # noqa: E402
from base.tools.schema import ensure_tool_schema  # noqa: E402
from base.workflow.closure import ensure_schema as ensure_closure  # noqa: E402

SRC = ROOT / "data/tenants/retail_demo_1.db"
TENANTS = ROOT / "data/tenants"
GOLDEN = ROOT / "data/eval/golden_full_release.json"
REPORT = ROOT / "reports/golden_full_release_run.json"
NOW = datetime(2026, 12, 2, 20, 40, 0)
TENANT = "retail_demo_1"

TABLES = ("refunds", "after_sales", "change_requests", "complaints", "handoffs",
          "service_tickets", "cashback_registrations", "account_requests",
          "invoices", "disputes", "tool_call_log")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def counts(db):
    out = {}
    for t in TABLES:
        try:
            out[t] = db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        except sqlite3.OperationalError:
            out[t] = 0
    return out


def paths(d: Path):
    return {"audit_path": str(d / "audit.jsonl"), "trace_path": str(d / "trace.jsonl"),
            "state_path": str(d / "audit.state"),
            "refund_audit_path": str(d / "refund_audit.jsonl")}


# 审计表：任何工具调用都会写，不计入业务副作用断言
AUDIT_TABLES = {"tool_call_log"}


def check_mode(exp, obs, db_delta, mode, expected_intent):
    errs = []
    # 意图断言（full 档 category 与期望一致；shadow 同）
    if obs.get("category") != expected_intent:
        errs.append(f"intent: got {obs.get('category')}, want {expected_intent}")
    # steps 断言
    want_steps = exp.get("steps")
    got_steps = obs.get("steps", {})
    if "all_status" in exp:
        want_all = exp["all_status"]
        if any(s != want_all for s in got_steps.values()):
            errs.append(f"all_status: got {got_steps}, want all {want_all}")
    elif want_steps is not None:
        # 空 list 与空 dict 等价（都表示无步骤）
        want_norm = dict(want_steps) if isinstance(want_steps, dict) else {}
        if got_steps != want_norm:
            errs.append(f"steps: got {got_steps}, want {want_steps}")
    # db_write 断言（只看业务表，排除审计表 tool_call_log）
    want_w = {k: v for k, v in exp.get("db_write", {}).items() if k not in AUDIT_TABLES}
    biz_delta = {k: v for k, v in db_delta.items() if k not in AUDIT_TABLES}
    if mode == "full":
        for k, v in want_w.items():
            if biz_delta.get(k, 0) != v:
                errs.append(f"db_write[{k}]: got {biz_delta.get(k, 0)}, want {v}")
        for k, v in biz_delta.items():
            if k not in want_w and v != 0:
                errs.append(f"unexpected db_write[{k}]: {v}")
    else:
        if any(v != 0 for v in biz_delta.values()):
            errs.append(f"shadow db_write: got {biz_delta}, want all zero")
    return errs


def main():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    before = {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}
    results = []
    with tempfile.TemporaryDirectory() as td:
        for c in golden["cases"]:
            if c["layer"] != "toolchain":
                # e2e 层委托独立 runner（真实 chat 路由），稍后合并结果
                continue
            errs_all = []
            obs_detail = {}
            for mode in ("shadow", "full"):
                d = Path(td) / f"{c['case_id']}-{mode}"
                d.mkdir()
                tool_db = d / "tool.db"
                shutil.copy(SRC, tool_db)
                db = sqlite3.connect(tool_db)
                ensure_tool_schema(db)
                ensure_closure(db)
                os.environ["RELEASE_MODE"] = mode
                b = counts(db)
                out = handle_question(db, c["question"],
                                      request_id=f"gold-{c['case_id']}-{mode}",
                                      tenant_id=TENANT, session_id=f"G-{c['case_id']}-{mode}",
                                      now=NOW, dry_run=(mode == "shadow"), **paths(d))
                a = counts(db)
                delta = {k: a[k] - b[k] for k in b if a[k] != b[k]}
                obs = {"category": out.get("category"),
                       "steps": {s["tool"]: s["status"] for s in out.get("steps", [])}}
                errs_all += [f"[{mode}] {e}" for e in
                             check_mode(c["expected"][mode], obs, delta, mode,
                                        c["expected_intent"])]
                obs_detail[mode] = {"category": obs["category"], "steps": obs["steps"],
                                    "db_delta": delta}
                db.close()
            os.environ.pop("RELEASE_MODE", None)
            results.append({"case_id": c["case_id"], "bucket": c["bucket"],
                            "question": c["question"], "detect": c["detect"],
                            "status": "PASS" if not errs_all else "FAIL",
                            "errors": errs_all, "observed": obs_detail})

    # e2e 层：子进程调用独立 runner，避免 TestClient 与 toolchain 的模块级 patch 互相干扰
    e2e_report_path = ROOT / "reports/golden_e2e_run.json"
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "scripts/run_golden_e2e.py")],
                   cwd=ROOT, check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if e2e_report_path.exists():
        e2e_report = json.loads(e2e_report_path.read_text(encoding="utf-8"))
        for r in e2e_report["results"]:
            results.append({"case_id": r["case_id"],
                            "bucket": next((c["bucket"] for c in golden["cases"]
                                            if c["case_id"] == r["case_id"]), "e2e"),
                            "question": r["question"], "detect": "",
                            "status": r["status"], "errors": r.get("errors", []),
                            "observed": r.get("observed", {}), "layer": "e2e"})
    else:
        for c in golden["cases"]:
            if c["layer"] == "e2e":
                results.append({"case_id": c["case_id"], "status": "SKIP",
                                "reason": "e2e runner 报告未生成"})

    after = {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    skipped = sum(1 for r in results if r["status"] == "SKIP")
    report = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
              "golden": str(GOLDEN.relative_to(ROOT)),
              "source_db_identical": before == after,
              "summary": {"total": len(results), "pass": passed, "fail": failed,
                          "skip": skipped},
              "results": results}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"golden run: {passed} PASS / {failed} FAIL / {skipped} SKIP")
    print(f"source_db_identical={before == after} -> {REPORT.relative_to(ROOT)}")
    for r in results:
        if r["status"] == "FAIL":
            print(f"  FAIL {r['case_id']} [{r['bucket']}] {r['question'][:24]}")
            for e in r["errors"][:3]:
                print(f"      {e}")


if __name__ == "__main__":
    main()
