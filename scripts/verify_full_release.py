#!/usr/bin/env python3
"""full 档真实执行隔离验证（不碰生产库）。

目的：证明写操作在 shadow 档只出计划、在 full 档真实落库；
并且 full 档不是"无脑放行"——资金权限上限、幂等、审计哈希链仍然生效。

隔离纪律：
- 只在临时目录复制 data/tenants/retail_demo_1.db 做真写；
- 结束后对账所有 data/tenants/*.db 的 SHA256 与验证前一致（源库零污染）；
- 档位用环境变量 RELEASE_MODE 临时覆盖，不改 data/ops/release_config.json。

覆盖三层：
- L1 execute_tool：单工具写（退款 executed / 超限 over_limit / 幂等 duplicate）；
- L2 handle_question：意图编排写（投诉→建单+转人工）；
- L3 chat._run_decision_tools：决策位 tool_plan → 编排层的档位判定（工具计划 vs 已执行）。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.ops.release import CONFIG, load_config  # noqa: E402
from base.tools.audit import verify_chain  # noqa: E402
from base.tools.orchestrator import handle_question  # noqa: E402
from base.tools.registry import execute_tool  # noqa: E402
from base.tools.schema import ensure_tool_schema  # noqa: E402
from base.workflow.closure import ensure_schema as ensure_closure_schema  # noqa: E402
from base.dialogue.decision import Decision  # noqa: E402
from apps.service.routers.chat import _run_decision_tools  # noqa: E402

SRC = ROOT / "data/tenants/retail_demo_1.db"
TENANTS = ROOT / "data/tenants"
REPORT = ROOT / "reports/full_release_verify.json"
NOW = datetime(2026, 12, 2, 20, 30, 0)
TENANT = "retail_demo_1"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def src_hashes() -> dict:
    return {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}


def set_mode(mode: str | None):
    if mode is None:
        os.environ.pop("RELEASE_MODE", None)
    else:
        os.environ["RELEASE_MODE"] = mode


def case_dir(base: Path, name: str) -> Path:
    d = base / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def mkdb(d: Path, name: str):
    dst = d / name
    shutil.copy(SRC, dst)
    db = sqlite3.connect(dst)
    ensure_tool_schema(db)
    ensure_closure_schema(db)
    return db


def paths(d: Path) -> dict:
    return {
        "audit_path": str(d / "tool_audit.jsonl"),
        "trace_path": str(d / "tool_trace.jsonl"),
        "state_path": str(d / "tool_audit.state"),
        "refund_audit_path": str(d / "refund_exec_audit.jsonl"),
    }


def count(db, table: str) -> int:
    try:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    except sqlite3.OperationalError:
        return 0


def main() -> int:
    checks = []

    def C(name, ok, detail):
        rec = {"case": name, "pass": bool(ok),
               "detail": json.loads(json.dumps(detail, default=str))}
        checks.append(rec)
        print(("PASS " if ok else "FAIL ") + name + " :: " + json.dumps(detail, ensure_ascii=False, default=str))

    before = src_hashes()
    cwd0 = os.getcwd()

    # ---- 基线：记录当前生产档位（不写死 shadow）----
    # 说明：脚本随后显式 set_mode(None)→shadow、set_mode('full') 覆盖档位来对照
    # 两档行为，因此基线只需确认档位可读且是合法值。2026-12-02 生产已正式
    # promote 到 full，写死 shadow 会让本用例在切档后假失败。
    set_mode(None)
    base_cfg = load_config()
    C("baseline_mode_readable",
      base_cfg["mode"] in ("shadow", "canary", "full"),
      {"mode": base_cfg["mode"], "config_file_exists": CONFIG.exists(),
       "note": "记录当前生产档位；随后用例显式覆盖档位做 shadow/full 对照"})

    try:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            # ---- L1-A：shadow 档退款工具 → would_execute，零落库 ----
            d = case_dir(root, "l1_shadow")
            set_mode("shadow")
            db = mkdb(d, "tool.db")
            oid = db.execute("SELECT id FROM orders WHERE status!='退款中' ORDER BY id LIMIT 1").fetchone()[0]
            st_before = db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0]
            out = execute_tool(db, "execute_refund",
                               {"order_id": oid, "amount_cents": 3200, "initiator": "verify"},
                               request_id="fv-shadow-refund", tenant_id=TENANT, now=NOW, **paths(d))
            st_after = db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0]
            C("L1_shadow_no_write",
              out["status"] == "would_execute" and count(db, "refunds") == 0 and st_before == st_after,
              {"status": out["status"], "refunds": count(db, "refunds"),
               "order_status_before": st_before, "order_status_after": st_after})
            db.close()

            # ---- L1-B：full 档退款工具 → executed，真实落库 + 幂等 + 审计链 ----
            d = case_dir(root, "l1_full")
            set_mode("full")
            db = mkdb(d, "tool.db")
            args = {"order_id": oid, "amount_cents": 3200, "initiator": "verify"}
            kw = dict(request_id="fv-full-refund", tenant_id=TENANT, now=NOW, **paths(d))
            first = execute_tool(db, "execute_refund", args, **kw)
            second = execute_tool(db, "execute_refund", args, **kw)
            chain = verify_chain(kw["audit_path"])
            C("L1_full_real_write",
              first["status"] == "executed" and first["executed"] is True and first["side_effect"] is True,
              {"status": first["status"], "executed": first["executed"],
               "side_effect": first["side_effect"],
               "state_before": first.get("state_before"), "state_after": first.get("state_after"),
               "summary": first["summary"]})
            C("L1_full_db_landed",
              count(db, "refunds") == 1 and
              db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0] == "refunded",
              {"refunds": count(db, "refunds"),
               "order_status": db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0]})
            C("L1_full_idempotent",
              second["status"] == "duplicate" and count(db, "refunds") == 1,
              {"second_status": second["status"], "refunds": count(db, "refunds")})
            C("L1_full_audit_chain_ok", chain["ok"] is True, chain)
            db.close()

            # ---- L1-C：full 档资金安全——超限仍不写 ----
            d = case_dir(root, "l1_overlimit")
            set_mode("full")
            db = mkdb(d, "tool.db")
            over = execute_tool(db, "execute_refund",
                                {"order_id": oid, "amount_cents": 10001, "initiator": "verify"},
                                request_id="fv-full-overlimit", tenant_id=TENANT, now=NOW, **paths(d))
            C("L1_full_over_limit_no_write",
              over["status"] == "over_limit" and count(db, "refunds") == 0,
              {"status": over["status"], "refunds": count(db, "refunds"), "summary": over["summary"]})
            db.close()

            # ---- L2-A：shadow 档编排层投诉 → 零写 ----
            d = case_dir(root, "l2_shadow")
            set_mode("shadow")
            db = mkdb(d, "tool.db")
            r = handle_question(db, "投诉快递太慢", request_id="fv-shadow-complaint",
                                tenant_id=TENANT, session_id="S-FV-SHADOW", now=NOW,
                                dry_run=True, **paths(d))
            C("L2_shadow_no_write",
              all(s["status"] == "would_execute" for s in r["steps"]) and
              count(db, "complaints") == 0 and count(db, "handoffs") == 0 and
              "未执行任何写操作" in r["answer"],
              {"steps": [(s["tool"], s["status"]) for s in r["steps"]],
               "complaints": count(db, "complaints"), "handoffs": count(db, "handoffs"),
               "answer": r["answer"]})
            db.close()

            # ---- L2-B：full 档编排层投诉 → 建单+转人工真实落库 ----
            d = case_dir(root, "l2_full")
            set_mode("full")
            db = mkdb(d, "tool.db")
            r = handle_question(db, "投诉快递太慢", request_id="fv-full-complaint",
                                tenant_id=TENANT, session_id="S-FV-FULL", now=NOW,
                                dry_run=False, **paths(d))
            C("L2_full_real_write",
              [s["tool"] for s in r["steps"]] == ["create_complaint", "create_handoff"] and
              all(s["executed"] for s in r["steps"]) and
              count(db, "complaints") == 1 and count(db, "handoffs") == 1,
              {"steps": [(s["tool"], s["status"], s["executed"]) for s in r["steps"]],
               "complaints": count(db, "complaints"), "handoffs": count(db, "handoffs")})
            db.close()

            # ---- L3：chat 决策位 tool_plan → 编排层档位判定 ----
            # _run_decision_tools 内部硬编码 logs/ 相对路径，临时 chdir 到 case 目录隔离
            dec = Decision(intent="complaint_urgent", answerable=True, need_info=(),
                           tool_plan=("create_complaint", "create_handoff"),
                           draft_answer="已记录您的投诉", reason="用户投诉", meta={})
            for label, mode in (("shadow", "shadow"), ("full", "full")):
                d = case_dir(root, "l3_" + label)
                set_mode(mode)
                db = mkdb(d, "tool.db")
                os.chdir(d)  # logs/ 落在本 case 目录
                try:
                    ans = _run_decision_tools(db, "投诉快递太慢", "fv-l3-" + label,
                                              TENANT, "S-FV-L3-" + label, "u-verify",
                                              dec, "已记录您的投诉")
                finally:
                    os.chdir(cwd0)
                wrote = count(db, "complaints") > 0 and count(db, "handoffs") > 0
                if label == "shadow":
                    C("L3_shadow_plan_only",
                      "工具计划" in ans and "未真实执行写操作" in ans and not wrote,
                      {"answer": ans, "db_wrote": wrote})
                else:
                    C("L3_full_executed",
                      "已执行" in ans and wrote,
                      {"answer": ans, "complaints": count(db, "complaints"),
                       "handoffs": count(db, "handoffs"), "db_wrote": wrote})
                db.close()
    except Exception as e:
        C("unexpected_error", False, {"error": f"{type(e).__name__}: {e}",
                                      "traceback": traceback.format_exc()[-2000:]})
    finally:
        os.chdir(cwd0)
        set_mode(None)

    after = src_hashes()
    C("source_db_zero_pollution", before == after,
      {"before": before, "after": after, "identical": before == after})

    passed = sum(1 for c in checks if c["pass"])
    report = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "baseline_mode": base_cfg["mode"],
        "purpose": "验证写操作在 shadow 档不出库、full 档真实落库，且源库零污染",
        "summary": {"total": len(checks), "passed": passed,
                    "failed": len(checks) - passed,
                    "verdict": "PASS" if passed == len(checks) and checks else "FAIL"},
        "checks": checks,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n== 汇总 ==")
    print(f"{passed}/{len(checks)} PASS -> {REPORT.relative_to(ROOT)}")
    print(f"verdict={report['summary']['verdict']}")
    return 0 if report["summary"]["verdict"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
