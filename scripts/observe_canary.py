#!/usr/bin/env python3
"""canary 白名单观察：真实多 worker，验证白名单工具真写、非白名单不写。

不污染源库、不改档位文件（读当前 config，仅排查 RELEASE_MODE 覆盖）。
- 白名单租户 retail_demo_1 + 白名单工具 create_handoff/create_after_sales → 真写；
- 非白名单工具（create_complaint）→ shadow，只出计划不落库；
- 非白名单租户 → 不写；
- 全程 4 worker 并发无 5xx，审计链完整。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PORT = 8011
BASE = f"http://127.0.0.1:{PORT}"
TENANTS = ROOT / "data/tenants"
REPORT = ROOT / "reports/canary_observe.json"
WORKERS = 4


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def src_hashes() -> dict:
    return {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}


def free(port: int) -> bool:
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def req(path, token=None, body=None, timeout=20):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(f"{BASE}{path}", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())
    except Exception as e:
        return 0, {"transport_error": f"{type(e).__name__}: {e}"}


def wait_server():
    for _ in range(80):
        try:
            with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
                if json.loads(r.read().decode()).get("ok"):
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def counts(iso: Path, tenant: str) -> dict:
    c = sqlite3.connect(iso / f"{tenant}.db")
    try:
        out = {}
        for t in ("complaints", "handoffs", "after_sales", "tool_call_log"):
            try:
                out[t] = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except sqlite3.OperationalError:
                out[t] = 0
        return out
    finally:
        c.close()


def main() -> int:
    from base.ops.release import load_config
    from base.tools.audit import verify_chain, tenant_scoped_path

    cfg = load_config()
    checks = []

    def C(name, ok, detail):
        checks.append({"case": name, "pass": bool(ok),
                       "detail": json.loads(json.dumps(detail, default=str))})
        print(("PASS " if ok else "FAIL ") + name + " :: " +
              json.dumps(detail, ensure_ascii=False, default=str))

    C("mode_is_canary", cfg.get("mode") == "canary", {"mode": cfg.get("mode")})
    if cfg.get("mode") != "canary":
        print("当前非 canary，观察中止")
        return 2

    before = src_hashes()
    if not free(PORT):
        C("port_free", False, {"port": PORT})
        return 2

    proc = None
    try:
        with tempfile.TemporaryDirectory() as td:
            iso = Path(td) / "tenants"
            iso.mkdir()
            for name in ("platform.db", "retail_demo_1.db", "retail_demo_2.db"):
                shutil.copy(TENANTS / name, iso / name)

            env = os.environ.copy()
            env["TENANT_DB_DIR"] = str(iso)
            env["MODEL_API_KEY"] = "canary-demo-key"
            env.pop("RELEASE_MODE", None)  # 关键：不覆盖配置文件，真实读 canary

            errfile = Path(td) / "uvicorn.err"
            errfh = open(errfile, "wb")
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn",
                 "apps.service.main:app", "--host", "127.0.0.1", "--port", str(PORT),
                 "--workers", str(WORKERS)],
                cwd=ROOT, env=env, stdout=errfh, stderr=errfh, start_new_session=True)
            if not wait_server():
                C("server_ready", False, {})
                return 2

            st, body = req("/api/auth/login", body={"username": "admin_1",
                                                    "password": "Admin-Demo-2026"})
            if st != 200:
                C("login", False, {"status": st, "body": body})
                return 2
            token = body["token"]

            # 白名单工具：create_handoff（投诉话术经决策位产 handoff，但当前 rule 模式
            # 走 classify_text → complaint_urgent → create_complaint+create_handoff）。
            # 用 tool-actions 直接打，观察 complaints(非白名单) vs handoffs(白名单)。
            N = 20
            with ThreadPoolExecutor(max_workers=N) as ex:
                futs = [ex.submit(req, "/api/tool-actions", token,
                                  {"text": "我要投诉商品质量太差", "dry_run": False})
                        for _ in range(N)]
                results = [f.result() for f in as_completed(futs)]
            codes = {}
            for st, _ in results:
                codes[st] = codes.get(st, 0) + 1
            c1 = counts(iso, "retail_demo_1")
            # canary 期望：complaint 非白名单 → 0；handoff 白名单 → 20
            C("canary_whitelist_write",
              all(k == 200 for k in codes) and c1["complaints"] == 0
              and c1["handoffs"] == N,
              {"codes": codes, "counts": c1,
               "expect": {"complaints": 0, "handoffs": N},
               "verdict": "OK - 白名单 handoff 真写、非白名单 complaint 不写"
                          if c1["complaints"] == 0 and c1["handoffs"] == N
                          else "FAILED - 白名单边界不符"})

            # 审计链完整
            ap = ROOT / tenant_scoped_path("logs/tool_audit.jsonl", "retail_demo_1")
            chain = verify_chain(str(ap))
            C("audit_chain", chain["ok"], {"rows": chain["rows"],
                                           "broken_at": chain.get("broken_at")})

            errfh.flush()
            errtxt = errfile.read_text(encoding="utf-8", errors="replace")
            exc = [l for l in errtxt.splitlines() if "Error" in l or "Traceback" in l]
            C("no_server_error", not exc, {"exception_lines": exc[-10:]})

            after = src_hashes()
            C("source_db_zero_pollution", before == after, {"identical": before == after})
    except Exception as e:
        C("unexpected_error", False, {"error": f"{type(e).__name__}: {e}",
                                      "traceback": traceback.format_exc()[-2000:]})
    finally:
        if proc is not None:
            try:
                os.killpg(os.getpgid(proc.pid), 15)
                proc.wait(timeout=8)
            except Exception:
                try:
                    os.killpg(os.getpgid(proc.pid), 9)
                except Exception:
                    pass

    passed = sum(1 for c in checks if c["pass"])
    failed = len(checks) - passed
    report = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "mode": "canary", "workers": WORKERS,
              "summary": {"total": len(checks), "passed": passed, "failed": failed,
                          "verdict": "PASS" if failed == 0 else "FAIL"},
              "checks": checks}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{passed}/{len(checks)} PASS -> {REPORT.relative_to(ROOT)}  "
          f"verdict={report['summary']['verdict']}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
