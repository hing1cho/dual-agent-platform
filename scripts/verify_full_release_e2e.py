#!/usr/bin/env python3
"""full 档真实执行 · HTTP 端到端验证（真实 uvicorn + 决策位 + mock 模型）。

与 verify_full_release.py（进程内三层）互补：本脚本走真实 /api/chat 入口，
让 model 模式的决策位产出 tool_plan，验证 full 档下写操作真实落库、
shadow 档只出计划——并对账源库零污染。

隔离纪律：
- TENANT_DB_DIR 指向临时副本（主进程 + uvicorn 子进程继承）；
- mock 模型只监听 127.0.0.1，返回合成决策 JSON；
- 档位用 RELEASE_MODE 环境变量临时覆盖，不改 release_config.json；
- 结束对账 data/tenants/*.db 的 SHA256 前后一致。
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
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PORT = 8000
MOCK_PORT = 8001
BASE = f"http://127.0.0.1:{PORT}"
TENANTS = ROOT / "data/tenants"
REPORT = ROOT / "reports/full_release_e2e_verify.json"
TENANT = "retail_demo_1"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def src_hashes() -> dict:
    return {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}


def free(port: int):
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


# ---------- 决策位 mock：按 system prompt 返回决策 JSON 或润色答复 ----------
DECISION_JSON = json.dumps({
    "intent": "complaint_urgent",
    "answerable": True,
    "need_info": [],
    "tool_plan": ["create_complaint", "create_handoff"],
    "draft_answer": "已收到您的投诉，我们会尽快处理。",
    "reason": "用户明确投诉服务",
}, ensure_ascii=False)


def make_mock_handler():
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            messages = payload.get("messages") or []
            system = "\n".join(m.get("content") or "" for m in messages
                               if m.get("role") == "system")
            if "决策助手" in system:
                content = DECISION_JSON
            else:
                content = "已收到您的投诉，我们会尽快处理。"
            body = json.dumps({
                "id": "chatcmpl-e2e", "object": "chat.completion", "created": 0,
                "model": payload.get("model") or "mock",
                "choices": [{"index": 0,
                             "message": {"role": "assistant", "content": content},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
                "synthetic": True,
            }, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    return H


def start_mock():
    srv = HTTPServer(("127.0.0.1", MOCK_PORT), make_mock_handler())
    t = Thread(target=srv.serve_forever, daemon=True)
    t.start()
    deadline = time.time() + 5
    ping = json.dumps({"model": "mock-e2e",
                       "messages": [{"role": "user", "content": "ping"}]}).encode()
    while time.time() < deadline:
        try:
            r = urllib.request.Request(
                f"http://127.0.0.1:{MOCK_PORT}/v1/chat/completions",
                data=ping, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(r, timeout=1) as resp:
                if resp.status == 200:
                    return srv
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("mock 未就绪")


def req(path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(f"{BASE}{path}", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def wait_server():
    for _ in range(50):
        try:
            with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
                if json.loads(r.read().decode()).get("ok"):
                    return True
        except Exception:
            time.sleep(0.2)
    return False


def set_model_mode(iso_dir: Path):
    """把隔离 platform.db 的 retail_demo_1 设为 model 模式。"""
    c = sqlite3.connect(iso_dir / "platform.db")
    try:
        c.execute("UPDATE tenant_config SET gateway_mode='model' WHERE tenant_id=?",
                  (TENANT,))
        c.commit()
    finally:
        c.close()


def db_counts(iso_dir: Path) -> dict:
    c = sqlite3.connect(iso_dir / f"{TENANT}.db")
    try:
        out = {}
        for t in ("complaints", "handoffs", "tool_call_log"):
            try:
                out[t] = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except sqlite3.OperationalError:
                out[t] = 0
        return out
    finally:
        c.close()


def main() -> int:
    checks = []

    def C(name, ok, detail):
        checks.append({"case": name, "pass": bool(ok),
                       "detail": json.loads(json.dumps(detail, default=str))})
        print(("PASS " if ok else "FAIL ") + name + " :: " +
              json.dumps(detail, ensure_ascii=False, default=str))

    before = src_hashes()
    if not free(PORT) or not free(MOCK_PORT):
        C("ports_free", False, {"port_8000": free(PORT), "port_8001": free(MOCK_PORT)})
        return 2

    mock = None
    proc = None
    try:
        mock = start_mock()
        with tempfile.TemporaryDirectory() as td:
            iso = Path(td) / "tenants"
            iso.mkdir()
            for name in ("platform.db", f"{TENANT}.db"):
                shutil.copy(TENANTS / name, iso / name)
            set_model_mode(iso)

            env = os.environ.copy()
            env["TENANT_DB_DIR"] = str(iso)
            env["MODEL_API_KEY"] = "e2e-demo-key"
            env["RELEASE_MODE"] = "shadow"

            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "apps.service.main:app",
                 "--host", "127.0.0.1", "--port", str(PORT)],
                cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not wait_server():
                C("server_ready", False, {})
                return 2

            st, body = req("/api/auth/login", body={"username": "admin_1",
                                                    "password": "Admin-Demo-2026"})
            if st != 200:
                C("login", False, {"status": st, "body": body})
                return 2
            token = body["token"]

            # ---- shadow 档：投诉 → 决策位有 tool_plan，但不应落库 ----
            time.sleep(0.3)
            st, r = req("/api/chat", token=token,
                        body={"session_id": None, "text": "你们这个东西我实在受不了了你们看着办"})
            counts_s = db_counts(iso)
            C("e2e_shadow_no_write",
              st == 200 and counts_s["complaints"] == 0 and counts_s["handoffs"] == 0 and
              "未真实执行写操作" in r.get("answer", ""),
              {"status_code": st, "chat_status": r.get("status"),
               "answer": r.get("answer"), "counts": counts_s})

            # ---- full 档：重启服务带 full 档（决策位 tool_plan 真实执行）----
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            env["RELEASE_MODE"] = "full"
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "apps.service.main:app",
                 "--host", "127.0.0.1", "--port", str(PORT)],
                cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not wait_server():
                C("server_ready_full", False, {})
                return 2
            st, body = req("/api/auth/login", body={"username": "admin_1",
                                                    "password": "Admin-Demo-2026"})
            token = body["token"]
            time.sleep(0.3)
            st, r = req("/api/chat", token=token,
                        body={"session_id": None, "text": "你们这个东西我实在受不了了你们看着办"})
            counts_f = db_counts(iso)
            C("e2e_full_real_write",
              st == 200 and counts_f["complaints"] == 1 and counts_f["handoffs"] == 1 and
              "已执行" in r.get("answer", ""),
              {"status_code": st, "chat_status": r.get("status"),
               "answer": r.get("answer"), "counts": counts_f})
    except Exception as e:
        C("unexpected_error", False, {"error": f"{type(e).__name__}: {e}",
                                      "traceback": traceback.format_exc()[-2000:]})
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        if mock is not None:
            mock.shutdown()

    after = src_hashes()
    C("source_db_zero_pollution", before == after,
      {"identical": before == after, "before": before, "after": after})

    passed = sum(1 for c in checks if c["pass"])
    report = {
        "generated_at": datetime_now(),
        "baseline_mode": "shadow",
        "purpose": "HTTP 端到端验证：model 模式决策位在 shadow/full 档的写操作差异",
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


def datetime_now():
    from datetime import datetime
    return datetime.now().astimezone().isoformat(timespec="seconds")


if __name__ == "__main__":
    raise SystemExit(main())
