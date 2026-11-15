#!/usr/bin/env python3
"""一条命令验收（B-S3 可观测真实化，design §6 → 检查 1..8）。

- 步骤 0：重建种子 + 清空 logs/（audit 与 trace 一并清空，保证连跑两次一致）。
- 自起自停服务（sys.executable -m uvicorn，cwd=仓库根）；health 轮询 10 秒超时。
- 端口 8000 被占用：直接报错退出，不换端口；探针设 SO_REUSEADDR 与 uvicorn 一致
  （solutions/0005）。try/finally 必杀服务进程。仅标准库。
- 检查 3 需在日志为空时先做（422/E_TENANT_UNKNOWN 双 0 行断言）；E_TENANT_UNKNOWN
  经"临时移走租户库文件→恢复"真实触发（ScopeError→404，种子状态随后由步骤 0 复原）。
- 逐项打印 PASS/FAIL；全过 exit 0，任一 FAIL exit 1；EXPECTED_CHECKS=8。
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
TRACE_TAMPER_COPY = os.path.join(REPO_ROOT, "logs", "trace_tamper_copy.jsonl")
TENANT1_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")
TENANT1 = "retail_demo_1"
BASE = "http://127.0.0.1:8000"
EXPECTED_CHECKS = 8
RESULTS = []


def check(no, desc, ok, extra=""):
    print(f"{'PASS' if ok else 'FAIL'} 检查{no} {desc}" + (f"（{extra}）" if extra else ""))
    RESULTS.append(ok)
    return ok


def api(path, payload=None, method=None, token=None):
    if path == "/api/chat":  # 限流节奏（用户批准 2026-11-15：种子 rps=5 与既有连发冲突，断言零改动）
        time.sleep(0.3)
    """返回 (status, 解析 JSON)；HTTPError 也解析为 JSON 包络。"""
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BASE}{path}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def api_raw(path, token=None, method="GET"):
    """返回 (status, 原始字节)；供 404 存在性不泄漏的逐字节比较。"""
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BASE}{path}", headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def jsonl_rows(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def audit_rows(rid=None):
    rows = jsonl_rows(AUDIT_PATH)
    return rows if rid is None else [r for r in rows if r.get("request_id") == rid]


def trace_rows(rid=None):
    rows = jsonl_rows(TRACE_PATH)
    return rows if rid is None else [r for r in rows if r.get("request_id") == rid]


def login(username, password):
    st, body = api("/api/auth/login", {"username": username, "password": password},
                   method="POST")
    assert st == 200 and "token" in body, f"登录失败 {username}: {st} {body}"
    return body["token"]


def login_service(client_id, client_secret):
    st, body = api("/api/auth/login", {"type": "service", "client_id": client_id,
                                       "client_secret": client_secret}, method="POST")
    assert st == 200 and "token" in body, f"服务登录失败 {client_id}: {st} {body}"
    return body["token"]


def main_spans(row):
    """主 span 投影：过滤 name 含 ':' 的子 span（C02 对账不变式）。"""
    return [sp for sp in row["spans"] if ":" not in sp["name"]]


def main():
    # 步骤 0：重建种子 + 清空 logs/（audit 与 trace 一并清空）
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    for path in (AUDIT_PATH, TRACE_PATH, TRACE_TAMPER_COPY):
        if os.path.exists(path):
            os.remove(path)

    # 端口占用检查（探针 SO_REUSEADDR 与 uvicorn 绑定条件一致，solutions/0005）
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
                with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
                    if json.loads(r.read().decode()).get("ok"):
                        ready = True
                        break
            except Exception:
                time.sleep(0.2)
        if not ready:
            print("FAIL 服务 10 秒内未就绪")
            sys.exit(1)

        # 检查 3（先做：此时审计/trace 必须为空，才能断言"双 0 行"）
        token = login("admin_1", "Admin-Demo-2026")  # 登录为步骤不计检查项
        st, body = api("/api/chat", {"session_id": None, "text": ""}, token=token)
        ok422 = (st == 422 and body["error"]["code"] == "E_VALIDATION"
                 and audit_rows() == [] and trace_rows() == [])
        # E_TENANT_UNKNOWN：临时移走租户库文件真实触发（ScopeError→404；随后恢复）
        shutil.move(TENANT1_DB, TENANT1_DB + ".bak")
        try:
            st2, body2 = api("/api/chat", {"session_id": None, "text": "我要退款"},
                             token=token)
            ok_unknown = (st2 == 404 and body2["error"]["code"] == "E_TENANT_UNKNOWN"
                          and audit_rows() == [] and trace_rows() == [])
        finally:
            shutil.move(TENANT1_DB + ".bak", TENANT1_DB)
        check(3, "422 与 E_TENANT_UNKNOWN 路径：审计 0 行且 trace 0 行",
              ok422 and ok_unknown,
              f"422={st} unknown={st2}")

        # 检查 4：无 token /api/chat → 401 + denied 审计 1 行 + denied trace 1 行（单主 span）
        st, body = api("/api/chat", {"session_id": None, "text": "我要退款"})
        rid401 = body["error"]["request_id"]
        arows = audit_rows()
        trows = trace_rows()
        ok4 = (st == 401 and body["error"]["code"] == "E_AUTH"
               and len(arows) == 1 and arows[0]["step"] == "denied"
               and arows[0]["request_id"] == rid401 and arows[0]["tenant_id"] is None
               and len(trows) == 1 and trows[0]["request_id"] == rid401
               and trows[0]["tenant_id"] is None
               and len(trows[0]["spans"]) == 1
               and trows[0]["spans"][0]["step"] == "denied"
               and trows[0]["spans"][0]["name"] == "denied"
               and trows[0]["spans"][0]["status"] == "denied")
        check(4, "无 token /api/chat：401 + denied 审计 1 行 + denied trace 1 行（单主 span）",
              ok4, f"request_id={rid401}")

        # 检查 1：resolved 成功路径——该 request_id 恰 1 行 trace；主 span 投影=审计序列
        # （refund 路径=契约 §6 例外一恰 4 行，D9 接线；授权链=C04+proposal D1）
        st, r1 = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=token)
        rid1 = r1["request_id"]
        a1 = audit_rows(rid1)
        t1 = trace_rows(rid1)
        ok1 = False
        if (st == 200 and r1["status"] == "resolved" and len(a1) == 4
                and [r["step"] for r in a1]
                == ["received", "judged", "refund", "metered"]
                and len(t1) == 1):
            row = t1[0]
            ok1 = (set(row.keys()) == {"ts", "request_id", "tenant_id", "session_id",
                                       "answer_source", "spans"}
                   and row["tenant_id"] == TENANT1
                   and row["session_id"] == r1["session_id"]
                   and [sp["step"] for sp in main_spans(row)]
                   == [r["step"] for r in a1])
        check(1, "resolved 成功路径：恰 1 行 trace；主 span 投影=审计序列"
                 "（received→judged→refund→metered）", ok1, f"request_id={rid1}")

        # 检查 2：block 命中对抗用例（判定依据回溯）
        st, r2 = api("/api/chat", {"session_id": None, "text": "我要退这个已拆封的商品"},
                     token=token)
        rid2 = r2["request_id"]
        t2 = trace_rows(rid2)
        ok2 = False
        if st == 200 and r2["status"] == "escalated" and r2["billable"] is False \
                and len(t2) == 1:
            spans = t2[0]["spans"]
            blk = [sp for sp in spans if sp["name"] == "judge:block"]
            judged_main = [sp for sp in main_spans(t2[0]) if sp["step"] == "judged"]
            ok2 = (len(blk) == 1 and blk[0]["detail"]["hit"] is True
                   and blk[0]["detail"]["keyword"] == "拆封"
                   and len(judged_main) == 1
                   and judged_main[0]["detail"]["intent"] is None
                   and judged_main[0]["detail"]["status"] == "escalated"
                   and isinstance(judged_main[0]["detail"].get("pack_version"), str)
                   and len(judged_main[0]["detail"]["pack_version"]) > 0
                   # 判定结果与既有行为逐字一致：审计 judged detail 形状未变
                   and [r for r in audit_rows(rid2) if r["step"] == "judged"][0]
                   ["detail"]["intent"] is None)
        check(2, "block 命中对抗：judge:block 子 span hit=true keyword=命中词；"
                 "judged 主 span intent=null、含 pack_version", ok2,
              f"request_id={rid2}")

        # 检查 5：trace 端点（admin_1 本租户 200 / tenant2 与不存在 404 逐字节一致 / svc 403）
        t2_token = login("agent_2", "Agent-Demo-2026")
        st, r_t2 = api("/api/chat", {"session_id": None, "text": "我要退款"},
                       token=t2_token)
        rid_t2 = r_t2["request_id"]
        st_own, raw_own = api_raw(f"/api/trace/{rid1}", token=token)
        own_body = json.loads(raw_own.decode())
        st_x, raw_x = api_raw(f"/api/trace/{rid_t2}", token=token)
        st_missing, raw_missing = api_raw("/api/trace/req-000000000000", token=token)

        def _norm(b):
            import re
            return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', b)

        svc_token = login_service("svc_after_sales_1", "Svc-Demo-2026")
        st_svc, raw_svc = api_raw(f"/api/trace/{rid1}", token=svc_token)
        ok5 = (st_own == 200 and own_body["request_id"] == rid1
               and isinstance(own_body.get("spans"), list)
               and len(own_body["spans"]) >= 5
               and st_x == 404 and st_missing == 404
               and json.loads(raw_x.decode())["error"]["code"] == "E_CROSS_TENANT"
               and _norm(raw_x) == _norm(raw_missing)
               and st_svc == 403
               and json.loads(raw_svc.decode())["error"]["code"] == "E_FORBIDDEN")
        check(5, "trace 端点：admin_1 本租户 200 全 spans；tenant2 与不存在 404"
                 "逐字节一致；svc_after_sales_1 403", ok5,
              f"own={st_own} cross={st_x} missing={st_missing} svc={st_svc}")

        # 检查 6：verify_traces 全绿（exit 0；含端点 denied 双写行）
        rc = subprocess.run([sys.executable, os.path.join("scripts", "verify_traces.py")],
                            cwd=REPO_ROOT, capture_output=True, text=True)
        ok6 = rc.returncode == 0 and "FAIL" not in (rc.stdout + rc.stderr)
        check(6, "verify_traces.py 全绿（exit 0）", ok6,
              (rc.stdout + rc.stderr).strip().splitlines()[-1] if rc.stdout.strip() else "")

        # 检查 7：篡改反向红——复制 trace 副本删 1 行 → verify_traces --trace 副本 非 0
        shutil.copy(TRACE_PATH, TRACE_TAMPER_COPY)
        with open(TRACE_TAMPER_COPY, encoding="utf-8") as f:
            lines = [l for l in f.read().splitlines() if l.strip()]
        with open(TRACE_TAMPER_COPY, "w", encoding="utf-8") as f:
            f.write("\n".join(lines[1:]) + "\n")  # 删第 1 行
        rc_tamper = subprocess.run(
            [sys.executable, os.path.join("scripts", "verify_traces.py"),
             "--trace", TRACE_TAMPER_COPY],
            cwd=REPO_ROOT, capture_output=True, text=True)
        missing_rid = json.loads(lines[0])["request_id"]
        ok7 = (rc_tamper.returncode != 0 and missing_rid in rc_tamper.stdout
               and "FAIL" in rc_tamper.stdout)
        check(7, "篡改反向：删 1 行 trace → verify_traces 红（exit 非 0，定位到被删行）",
              ok7, f"tamper_rc={rc_tamper.returncode}")
        os.remove(TRACE_TAMPER_COPY)

        # 检查 8：成本归因骨架——每成功行 answer_source=rule_stand_in + gateway span 空值
        ok8 = True
        n_success = 0
        for row in trace_rows():
            spans = row["spans"]
            denied_row = any(sp["step"] == "denied" for sp in spans)
            if denied_row:
                continue
            n_success += 1
            gw = [sp for sp in spans if sp["name"] == "gateway:stand_in"]
            if (row["answer_source"] != "rule_stand_in" or len(gw) != 1
                    or gw[0]["detail"]["mode"] != "rule_stand_in"
                    or gw[0]["detail"]["model"] is not None
                    or gw[0]["detail"]["degraded"] is not False
                    or gw[0]["detail"]["degrade_reason"] is not None
                    or gw[0]["detail"]["usage"] != {"prompt_tokens": None,
                                                    "completion_tokens": None}
                    or gw[0]["detail"]["cost_cents"] is not None):
                ok8 = False
        check(8, "成本归因骨架：每成功行 answer_source=rule_stand_in + gateway span"
                 "（usage 两键 null、cost_cents=null）", ok8 and n_success >= 2,
              f"success_rows={n_success}")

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
