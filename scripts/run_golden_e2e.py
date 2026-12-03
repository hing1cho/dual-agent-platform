#!/usr/bin/env python3
"""golden set · e2e 层回放（AT-06：真实 chat 路由 + 决策位 mock）。

与 run_golden_full_release.py（toolchain 层 handle_question 直调）互补：
本脚本走真实 /api/chat 编排层（含 refund_guard、S1 守卫、路由/决策位），
只验证 golden 中 layer=e2e 的用例。用 TestClient 进程内调用（非 uvicorn 子进程），
轻量且可融入 golden 回归；决策位 monkeypatch 为合成 Decision（tool_plan 来自
golden 的 expected.e2e.tool_plan），避免真实模型依赖。

隔离纪律：
- 平台库/租户库都指向临时副本（patch PLATFORM_PATH + TENANT_DB_DIR）；
- 档位用 RELEASE_MODE 环境变量临时覆盖，不改 release_config.json；
- 结束对账 data/tenants/*.db + platform.db 的 SHA256 前后一致。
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

from fastapi.testclient import TestClient  # noqa: E402

import apps.service.deps as deps  # noqa: E402
import apps.service.routers.chat as chatmod  # noqa: E402
from apps.service.main import app  # noqa: E402
from base.dialogue.decision import Decision  # noqa: E402

TENANTS = ROOT / "data/tenants"
GOLDEN = ROOT / "data/eval/golden_full_release.json"
REPORT = ROOT / "reports/golden_e2e_run.json"
TENANT = "retail_demo_1"
BUSINESS_TABLES = ("refunds", "after_sales", "change_requests", "complaints",
                   "handoffs", "service_tickets", "cashback_registrations",
                   "account_requests", "invoices", "disputes")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def counts(db: sqlite3.Connection) -> dict:
    out = {}
    for t in BUSINESS_TABLES:
        try:
            out[t] = db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        except sqlite3.OperationalError:
            out[t] = 0
    return out


def main() -> int:
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    cases = [c for c in golden["cases"] if c["layer"] == "e2e"]
    before = {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}

    results = []
    with tempfile.TemporaryDirectory() as td:
        iso = Path(td) / "tenants"
        iso.mkdir()
        for name in ("platform.db", f"{TENANT}.db"):
            shutil.copy(TENANTS / name, iso / name)

        # 设为 model 模式（决策位接入必要），只改隔离副本
        p = sqlite3.connect(iso / "platform.db")
        p.execute("UPDATE tenant_config SET gateway_mode='model' WHERE tenant_id=?",
                  (TENANT,))
        p.commit()
        p.close()

        # 同进程 patch：TestClient 不走子进程，模块级常量需显式覆盖
        deps.PLATFORM_PATH = str(iso / "platform.db")
        os.environ["TENANT_DB_DIR"] = str(iso)

        for c in cases:
            e2e = c["expected"].get("e2e") or {}
            tool_plan = tuple(e2e.get("tool_plan") or ())
            intent = e2e.get("intent") or c["expected_intent"]
            draft = e2e.get("draft_answer") or ""

            def make_decision(*a, _plan=tool_plan, _intent=intent, _draft=draft, **k):
                return Decision(intent=_intent, answerable=True, need_info=(),
                                tool_plan=_plan, draft_answer=_draft,
                                reason="golden e2e synthetic decision")

            chatmod.decide_by_model = make_decision

            client = TestClient(app)
            login = client.post("/api/auth/login", json={
                "username": "admin_1", "password": "Admin-Demo-2026"})
            if login.status_code != 200:
                results.append({"case_id": c["case_id"], "status": "FAIL",
                                "errors": [f"login {login.status_code}"]})
                continue
            token = login.json()["token"]

            obs = {}
            errors = []
            for mode in ("shadow", "full"):
                os.environ["RELEASE_MODE"] = mode
                db = sqlite3.connect(iso / f"{TENANT}.db")
                b = counts(db)
                db.close()
                r = client.post(
                    "/api/chat",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"session_id": None, "text": c["question"]})
                db = sqlite3.connect(iso / f"{TENANT}.db")
                a = counts(db)
                db.close()
                delta = {k: a[k] - b[k] for k in b if a[k] != b[k]}
                delta.pop("messages", None)  # 会话落库非业务副作用
                obs[mode] = {"http": r.status_code,
                             "status": r.json().get("status"),
                             "answer": r.json().get("answer"),
                             "mode": r.json().get("mode"),
                             "db_delta": delta}
                if r.status_code != 200:
                    errors.append(f"[{mode}] http {r.status_code}")
                want = e2e.get(mode, {})
                for k, v in want.get("db_write", {}).items():
                    if delta.get(k, 0) != v:
                        errors.append(f"[{mode}] db_write[{k}]: "
                                      f"got {delta.get(k, 0)}, want {v}")
                for k, v in delta.items():
                    if v != 0 and k not in want.get("db_write", {}):
                        errors.append(f"[{mode}] unexpected db_write[{k}]: {v}")
            os.environ.pop("RELEASE_MODE", None)

            results.append({"case_id": c["case_id"], "bucket": c["bucket"],
                            "question": c["question"], "layer": "e2e",
                            "status": "PASS" if not errors else "FAIL",
                            "errors": errors, "observed": obs})

    after = {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    report = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
              "golden": str(GOLDEN.relative_to(ROOT)),
              "layer": "e2e (chat 路由 + 决策位 mock + TestClient)",
              "source_db_identical": before == after,
              "summary": {"total": len(results), "pass": passed, "fail": failed},
              "results": results}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"golden e2e: {passed} PASS / {failed} FAIL / {len(cases)} total")
    print(f"source_db_identical={before == after} -> {REPORT.relative_to(ROOT)}")
    for r in results:
        if r["status"] == "FAIL":
            print(f"  FAIL {r['case_id']}: {r['errors'][:3]}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
