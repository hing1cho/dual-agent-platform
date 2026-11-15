#!/usr/bin/env python3
"""一条命令验收：租户隔离切片（specs/b-m2-tenant-isolation design §10）。

- 步骤 0：重建种子（含 platform.db）+ 清空 logs/audit.jsonl；自起自停服务；端口占用报错。
- 检查项（EXPECTED_CHECKS=8）：
  1 登录/登出/错误密码；2 无 token 401+denied 1 行；3 权限矩阵关键 6 组合现场复验；
  4 会话越权 404+存在性不泄漏（两响应归一 request_id 后逐字节一致）；
  5 租户 2 订单号文本不泄漏租户 2 数据；6 service account 白名单内通过/外 403/跨租户 404；
  7 席位耗尽与释放；8 成功路径审计 3 行不变式。
- 仅标准库。逐项 PASS/FAIL；全过 exit 0，任一 FAIL exit 1。
- 连跑两次：检查项集合/计数/退出码一致（不比 token/request_id/ts/session_id）。
"""
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TENANT1 = "retail_demo_1"
TENANT2 = "retail_demo_2"
EXPECTED_CHECKS = 8
RESULTS = []
# 租户 2 独有数据（不得出现在租户 1 主体可见响应里）
T2_ONLY = ("SO-2-001", "碳钢螺栓 M10", "不锈钢型材 304", "圆锥滚子轴承", "P-2-001")


def check(no, desc, ok, extra=""):
    print(f"{'PASS' if ok else 'FAIL'} 检查{no} {desc}" + (f"（{extra}）" if extra else ""))
    RESULTS.append(ok)
    return ok


def api(path, payload=None, method=None, token=None, raw=False):
    if path == "/api/chat":  # 限流节奏（用户批准 2026-11-15：种子 rps=5 与既有连发冲突，断言零改动）
        time.sleep(0.3)
    url = f"http://127.0.0.1:8000{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read()
            return r.status, (body if raw else json.loads(body.decode()))
    except urllib.error.HTTPError as e:
        body = e.read()
        return e.code, (body if raw else json.loads(body.decode()))


def audit_rows():
    rows = []
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    return rows


def denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def denied_delta(before):
    return denied_count() - before


def envelope_ok(body):
    return (isinstance(body, dict) and set(body) == {"error"}
            and set(body["error"]) == {"code", "message", "request_id"}
            and body["error"]["code"].startswith("E_"))


def norm(raw: bytes) -> bytes:
    """逐字节比较用：归一 request_id（不比 request_id，design §10）。"""
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def main():
    # 步骤 0：重建种子 + 清空审计日志
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    if os.path.exists(AUDIT_PATH):
        os.remove(AUDIT_PATH)

    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", 8000))
    except OSError:
        print("端口 8000 被占用，请释放后重跑")
        sys.exit(2)
    finally:
        probe.close()

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", "8000"],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ready = False
        for _ in range(50):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=1) as r:
                    if json.loads(r.read().decode()).get("ok"):
                        ready = True
                        break
            except Exception:
                time.sleep(0.2)
        if not ready:
            print("FAIL 服务 10 秒内未就绪")
            sys.exit(1)

        # ---------- 检查 1：登录/登出/错误密码 ----------
        d0 = denied_count()
        st, body = api("/api/auth/login", {"username": "admin_1",
                                           "password": "Admin-Demo-2026"}, method="POST")
        token_hex_ok = (st == 200 and body.get("principal_type") == "user"
                        and body.get("tenant_id") == TENANT1 and body.get("role") == "admin"
                        and len(body.get("token", "")) == 24
                        and all(c in "0123456789abcdef" for c in body.get("token", "")))
        t1 = body.get("token") if st == 200 else None
        st_w, body_w = api("/api/auth/login", {"username": "admin_1",
                                               "password": "Wrong-Password"}, method="POST")
        st_o, body_o = api("/api/auth/logout", method="POST", token=t1)
        st_r, body_r = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=t1)
        ok1 = (token_hex_ok and st_w == 401 and envelope_ok(body_w)
               and body_w["error"]["code"] == "E_AUTH"
               and st_o == 200 and body_o == {"ok": True}
               and st_r == 401 and body_r["error"]["code"] == "E_AUTH"
               and denied_delta(d0) == 2)  # 错误密码 + 已登出 token 复用
        check(1, "登录 24hex/错误密码 401 E_AUTH/登出立即失效/包络形状", ok1)

        # 重新登录供后续检查使用
        st, body = api("/api/auth/login", {"username": "admin_1",
                                           "password": "Admin-Demo-2026"}, method="POST")
        admin1 = body["token"]
        agent1 = api("/api/auth/login", {"username": "agent_1",
                                         "password": "Agent-Demo-2026"},
                     method="POST")[1]["token"]
        viewer1 = api("/api/auth/login", {"username": "viewer_1",
                                          "password": "Viewer-Demo-2026"},
                      method="POST")[1]["token"]
        st, body = api("/api/auth/login", {"type": "service",
                                           "client_id": "svc_after_sales_1",
                                           "client_secret": "Svc-Demo-2026"}, method="POST")
        svc1 = body["token"]

        # ---------- 检查 2：无 token 401 + denied 恰 1 行 ----------
        d0 = denied_count()
        st, body = api("/api/chat", {"session_id": None, "text": "我要退款"})
        rows = audit_rows()
        ok2 = (st == 401 and envelope_ok(body) and body["error"]["code"] == "E_AUTH"
               and denied_delta(d0) == 1
               and rows[-1]["tenant_id"] is None and rows[-1]["session_id"] is None
               and rows[-1]["detail"]["error_code"] == "E_AUTH")
        check(2, "无 token 401 E_AUTH+包络+denied 恰 1 行（tenant/session=null）", ok2)

        # ---------- 检查 3：权限矩阵关键 6 组合现场复验（pytest 已穷举） ----------
        d0 = denied_count()
        st_vc, b_vc = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=viewer1)
        st_au, b_au = api("/api/tenant/users", token=agent1)
        st_sd, b_sd = api("/dashboard", token=svc1)
        st_su, b_su = api("/api/tenant/users", token=svc1)
        st_ac, b_ac = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=admin1)
        st_aa, b_aa = api("/api/tenant/users", token=admin1)
        ok3 = (st_vc == 403 and b_vc["error"]["code"] == "E_FORBIDDEN"
               and st_au == 403 and b_au["error"]["code"] == "E_FORBIDDEN"
               and st_sd == 403 and b_sd["error"]["code"] == "E_FORBIDDEN"
               and st_su == 403 and b_su["error"]["code"] == "E_FORBIDDEN"
               and st_ac == 200 and b_ac["status"] == "resolved"
               and st_aa == 200
               and {u["username"] for u in b_aa["users"]} == {"admin_1", "agent_1", "viewer_1"}
               and all("password" not in u and "hash" not in u for u in b_aa["users"])
               and denied_delta(d0) == 4)  # 4 个拒绝组合各 1 行 denied
        check(3, "矩阵 6 组合（viewer×chat/agent×admin/svc×dashboard/svc×admin 拒；"
                 "admin×chat/admin×users 过）", ok3)

        # ---------- 检查 4：会话越权 404 + 存在性不泄漏 ----------
        d0 = denied_count()
        _, r_a1 = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=agent1)
        t1_session = r_a1["session_id"]
        agent2 = api("/api/auth/login", {"username": "agent_2",
                                         "password": "Agent-Demo-2026"},
                     method="POST")[1]["token"]
        _, r_a2 = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=agent2)
        t2_session = r_a2["session_id"]
        st_x, raw_x = api("/api/chat", {"session_id": t2_session, "text": "我要退款"},
                          token=agent1, raw=True)
        st_n, raw_n = api("/api/chat", {"session_id": "sess-000000000000", "text": "我要退款"},
                          token=agent1, raw=True)
        body_x = json.loads(raw_x.decode())
        ok4 = (st_x == 404 and body_x["error"]["code"] == "E_CROSS_TENANT"
               and st_n == 404 and norm(raw_x) == norm(raw_n)
               and denied_delta(d0) == 2)
        check(4, "会话越权 404 E_CROSS_TENANT+存在/不存在响应逐字节一致", ok4)

        # ---------- 检查 5：租户 2 订单号文本不泄漏租户 2 数据 ----------
        d0 = denied_count()
        st, body = api("/api/chat", {"session_id": None, "text": "我要退款，订单 SO-2-001"},
                       token=agent1)
        answer = body.get("answer", "")
        ok5 = (st == 200 and "SO-1-001" in answer
               and all(s not in answer for s in T2_ONLY)
               and denied_delta(d0) == 0)
        check(5, "含 SO-2-001 的文本判定仅命中租户 1 库（answer 无租户 2 数据）", ok5)

        # ---------- 检查 6：service account 白名单内通过/外 403/跨租户 404 ----------
        d0 = denied_count()
        st_in, b_in = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=svc1)
        st_out1, b_out1 = api("/dashboard", token=svc1)
        st_out2, b_out2 = api("/api/tenant/users", token=svc1)
        st, body = api("/api/auth/login", {"type": "service",
                                           "client_id": "svc_after_sales_2",
                                           "client_secret": "Svc-Demo-2026"}, method="POST")
        svc2 = body["token"]
        st_ct, b_ct = api("/api/chat", {"session_id": t1_session, "text": "我要退款"},
                          token=svc2)
        ok6 = (st_in == 200 and b_in["billable"] is True
               and st_out1 == 403 and b_out1["error"]["code"] == "E_FORBIDDEN"
               and st_out2 == 403 and b_out2["error"]["code"] == "E_FORBIDDEN"
               and st_ct == 404 and b_ct["error"]["code"] == "E_CROSS_TENANT"
               and denied_delta(d0) == 3)  # 白名单外×2 + 跨租户×1，越权 100% 拦截
        check(6, "svc 白名单内通过/白名单外 403/跨租户 404（越权全拦截）", ok6)

        # ---------- 检查 7：席位耗尽与释放（tenant2 limit=2） ----------
        d0 = denied_count()
        # agent_2 已登录（1 个有效人类 token）
        admin2 = api("/api/auth/login", {"username": "admin_2",
                                         "password": "Admin-Demo-2026"},
                     method="POST")[1]["token"]  # 2/2 满
        st_full, b_full = api("/api/auth/login", {"username": "viewer_2",
                                                  "password": "Viewer-Demo-2026"},
                              method="POST")  # 第 3 个 → 403
        api("/api/auth/logout", method="POST", token=admin2)  # 释放
        st_re, b_re = api("/api/auth/login", {"username": "viewer_2",
                                              "password": "Viewer-Demo-2026"},
                          method="POST")  # 释放后可登录
        ok7 = (st_full == 403 and envelope_ok(b_full)
               and b_full["error"]["message"] == "seat_limit_exceeded"
               and st_re == 200 and b_re.get("tenant_id") == TENANT2
               and denied_delta(d0) == 1)
        check(7, "席位 2/2 满后第 3 登录 403 seat_limit_exceeded/登出释放后可登录", ok7)

        # ---------- 检查 8：成功路径审计步序（refund=契约 §6 例外一 4 行，D9 接线） ----------
        d0 = denied_count()
        st, body = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=agent1)
        rows = [r for r in audit_rows() if r["request_id"] == body.get("request_id")]
        ok8 = (st == 200 and body["status"] == "resolved" and body["billable"] is True
               and [r["step"] for r in rows]
               == ["received", "judged", "refund", "metered"]
               and denied_delta(d0) == 0)
        check(8, "成功路径审计 received→judged→refund→metered（恰 4 行）", ok8)

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    print(f"\n共 {len(RESULTS)} 项检查，{sum(RESULTS)} 项 PASS（期望 {EXPECTED_CHECKS}）")
    assert len(RESULTS) == EXPECTED_CHECKS, \
        f"实际检查数 {len(RESULTS)} != EXPECTED_CHECKS {EXPECTED_CHECKS}"
    if all(RESULTS):
        print("验收结论：全部 PASS")
        sys.exit(0)
    print("验收结论：存在 FAIL")
    sys.exit(1)


if __name__ == "__main__":
    main()
