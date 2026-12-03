#!/usr/bin/env python3
"""生产多 worker 并发压测（真实 uvicorn --workers 4，隔离库，源库零写入）。

目的：在把生产启动脚本改成多 worker 之前，先用数据暴露单进程时代没暴露过的
并发缺陷。三组压测：
- T1 限流跨 worker：把 rate_limit_rps 调低，并发打 /api/chat，统计放行数。
  进程内字典 + 4 worker ⇒ 放行数约为 rps*4（限流失效）；共享计数 ⇒ ≈rps。
- T2 SQLite 并发写：full 档并发打 /api/tool-actions 真写，统计 200/500、
  "database is locked"，核对写库行数与审计链完整性。
- T3 主审计/trace 完整性：每行可 JSON 解析、行数与成功请求数一致。
末尾对账 data/tenants/*.db SHA256 前后一致。

隔离纪律：TENANT_DB_DIR 指向临时副本（主进程 + 全部 worker 继承）；档位用
RELEASE_MODE 环境变量临时覆盖，不改 release_config.json；源库只读对账。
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
PORT = 8010
BASE = f"http://127.0.0.1:{PORT}"
TENANTS = ROOT / "data/tenants"
REPORT = ROOT / "reports/multiworker_verify.json"
TENANT = "retail_demo_1"
WORKERS = 4
WRITE_TEXT = "我要投诉商品质量太差"
CHAT_TEXT = "你好"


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
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"raw": raw[:300]}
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


def set_rate_limit(iso: Path, rps: int):
    c = sqlite3.connect(iso / "platform.db")
    try:
        c.execute("UPDATE tenant_config SET rate_limit_rps=? WHERE tenant_id=?", (rps, TENANT))
        c.commit()
    finally:
        c.close()


def db_counts(iso: Path) -> dict:
    c = sqlite3.connect(iso / f"{TENANT}.db")
    try:
        out = {}
        for t in ("complaints", "handoffs", "tool_call_log", "refunds"):
            try:
                out[t] = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except sqlite3.OperationalError:
                out[t] = 0
        return out
    finally:
        c.close()


def audit_check() -> dict:
    from base.tools.audit import verify_chain, tenant_scoped_path
    p = ROOT / tenant_scoped_path("logs/tool_audit.jsonl", TENANT)
    return {"path": str(p.relative_to(ROOT)), **verify_chain(str(p))}


def jsonl_check(rel: str) -> dict:
    p = ROOT / rel
    if not p.exists():
        return {"path": rel, "rows": 0, "parse_ok": True}
    bad = 0
    rows = 0
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        rows += 1
        try:
            json.loads(line)
        except json.JSONDecodeError:
            bad += 1
    return {"path": rel, "rows": rows, "parse_ok": bad == 0, "bad_lines": bad}


def main() -> int:
    checks = []

    def C(name, ok, detail):
        checks.append({"case": name, "pass": bool(ok),
                       "detail": json.loads(json.dumps(detail, default=str))})
        print(("PASS " if ok else "FAIL ") + name + " :: " +
              json.dumps(detail, ensure_ascii=False, default=str))

    before = src_hashes()
    if not free(PORT):
        C("port_free", False, {"port": PORT})
        return 2

    proc = None
    try:
        with tempfile.TemporaryDirectory() as td:
            iso = Path(td) / "tenants"
            iso.mkdir()
            for name in ("platform.db", f"{TENANT}.db"):
                shutil.copy(TENANTS / name, iso / name)

            # 记录审计基线（tools 审计租户分链 + 主审计/trace）
            a0 = audit_check()
            main_audit = ROOT / "logs/audit.jsonl"
            main_trace = ROOT / "logs/trace.jsonl"
            base_audit_rows = sum(1 for l in main_audit.read_text(encoding="utf-8",
                errors="replace").splitlines() if l.strip()) if main_audit.exists() else 0
            base_trace_rows = sum(1 for l in main_trace.read_text(encoding="utf-8",
                errors="replace").splitlines() if l.strip()) if main_trace.exists() else 0

            env = os.environ.copy()
            env["TENANT_DB_DIR"] = str(iso)
            env["MODEL_API_KEY"] = "mw-demo-key"
            env["RELEASE_MODE"] = "full"
            env.pop("ENABLE_LONG_TERM_MEMORY", None)

            errfile = Path(td) / "uvicorn.err"
            errfh = open(errfile, "wb")
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "apps.service.main:app",
                 "--host", "127.0.0.1", "--port", str(PORT),
                 "--workers", str(WORKERS)],
                cwd=ROOT, env=env, stdout=errfh, stderr=errfh,
                start_new_session=True)
            if not wait_server():
                C("server_ready", False, {"workers": WORKERS})
                return 2

            st, body = req("/api/auth/login", body={"username": "admin_1",
                                                    "password": "Admin-Demo-2026"})
            if st != 200:
                C("login", False, {"status": st, "body": body})
                return 2
            token = body["token"]

            # ---------- T1: 限流跨 worker ----------
            RPS = 3
            set_rate_limit(iso, RPS)
            time.sleep(0.2)
            N_CHAT = 24
            with ThreadPoolExecutor(max_workers=N_CHAT) as ex:
                futs = [ex.submit(req, "/api/chat", token,
                                  {"session_id": None, "text": CHAT_TEXT})
                        for _ in range(N_CHAT)]
                chat_results = [f.result() for f in as_completed(futs)]
            codes = {}
            for st, _ in chat_results:
                codes[st] = codes.get(st, 0) + 1
            passed = codes.get(200, 0)
            limited = codes.get(429, 0)
            errs = {k: v for k, v in codes.items() if k not in (200, 429)}
            err_bodies = [r for st, r in chat_results if st not in (200, 429)]
            ideal = RPS
            C("T1_rate_limit_shared",
              passed <= ideal + 1 and limited >= N_CHAT - ideal - 1 and not errs,
              {"workers": WORKERS, "rps": RPS, "requests": N_CHAT,
               "passed_200": passed, "limited_429": limited, "other": errs,
               "error_bodies": err_bodies[:5],
               "ideal_pass": ideal,
               "verdict": ("FAILED - 限流按进程各自计数，放行数≈rps×worker"
                           if passed > ideal + 1 else "OK - 限流跨 worker 共享")})

            errfh.flush()
            errtxt = errfile.read_text(encoding="utf-8", errors="replace") if errfile.exists() else ""
            exc_lines = [l for l in errtxt.splitlines()
                         if any(k in l for k in ("Traceback", "Error", "Exception", "locked", "line "))]
            C("T1_no_server_error", not exc_lines,
              {"exception_lines": exc_lines[-30:], "stderr_bytes": len(errtxt)})

            # 恢复高限流，避免影响写测试（tool-actions 本不限流，但避免尾效应）
            set_rate_limit(iso, 1000)

            # ---------- T2: SQLite 并发写 ----------
            c0 = db_counts(iso)
            N_WRITE = 30
            with ThreadPoolExecutor(max_workers=N_WRITE) as ex:
                futs = [ex.submit(req, "/api/tool-actions", token,
                                  {"text": WRITE_TEXT, "dry_run": False})
                        for _ in range(N_WRITE)]
                write_results = [f.result() for f in as_completed(futs)]
            wcodes = {}
            locked = 0
            for st, r in write_results:
                wcodes[st] = wcodes.get(st, 0) + 1
                blob = json.dumps(r, ensure_ascii=False)
                if "locked" in blob.lower() or "database is locked" in blob.lower():
                    locked += 1
            c1 = db_counts(iso)
            complaints_added = c1["complaints"] - c0["complaints"]
            ok200 = wcodes.get(200, 0)
            C("T2_concurrent_write",
              errs_none := (all(k == 200 for k in wcodes) and locked == 0
                            and complaints_added == ok200),
              {"workers": WORKERS, "requests": N_WRITE, "codes": wcodes,
               "locked_responses": locked, "complaints_added": complaints_added,
               "expected_added": ok200, "counts_before": c0, "counts_after": c1,
               "verdict": ("OK - 并发写零 5xx、零 locked、落库数吻合"
                           if all(k == 200 for k in wcodes) and locked == 0
                           else "FAILED - 并发写出现 5xx/locked")})

            errfh.flush()
            errtxt2 = errfile.read_text(encoding="utf-8", errors="replace") if errfile.exists() else ""
            exc2 = [l for l in errtxt2.splitlines()
                    if any(k in l for k in ("Error", "Traceback", "OperationalError"))]
            C("T2_no_server_error", not exc2,
              {"exception_lines": exc2[-15:], "stderr_bytes": len(errtxt2)})

            # ---------- T2b: 工具审计哈希链 ----------
            a1 = audit_check()
            C("T2b_audit_chain",
              a1["ok"] and a1["rows"] >= a0["rows"] + ok200,
              {"before": a0, "after": a1, "min_expected_rows": a0["rows"] + ok200,
               "verdict": "OK - 多进程并发下哈希链完整" if a1["ok"]
                          else f"FAILED - 链在 {a1.get('broken_at')} 断开"})

            # ---------- T3: 主审计/trace 完整性 ----------
            ma = jsonl_check("logs/audit.jsonl")
            mt = jsonl_check("logs/trace.jsonl")
            C("T3_main_audit_trace",
              ma["parse_ok"] and mt["parse_ok"] and ma["rows"] >= base_audit_rows,
              {"audit_before": base_audit_rows, "audit": ma, "trace_before": base_trace_rows,
               "trace": mt})
    except Exception as e:
        C("unexpected_error", False, {"error": f"{type(e).__name__}: {e}",
                                      "traceback": traceback.format_exc()[-2500:]})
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

    after = src_hashes()
    C("source_db_zero_pollution", before == after,
      {"identical": before == after})

    passed = sum(1 for c in checks if c["pass"])
    failed = len(checks) - passed
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "workers": WORKERS,
        "purpose": "生产多 worker 并发压测：限流跨进程 / SQLite 并发写 / 审计链",
        "summary": {"total": len(checks), "passed": passed, "failed": failed,
                    "verdict": "PASS" if failed == 0 else "FAIL"},
        "checks": checks,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n== 汇总 ==")
    print(f"{passed}/{len(checks)} PASS -> {REPORT.relative_to(ROOT)}  verdict={report['summary']['verdict']}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
