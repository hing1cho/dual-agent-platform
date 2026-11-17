#!/usr/bin/env python3
"""一条命令验收（specs.md S1-S8 → 检查 1..9，design §9 执行规则）。

- 步骤 0：重建种子 + 清空 logs/audit.jsonl（保证连续两次运行结果一致）。
- 切片 2 迁移（specs.md S9，断言只增不减）：新增 admin_1 登录取 token 步骤；
  全部 /api/chat 带 Bearer、body 去 tenant_id；检查 5 改结构化逐项断言（A-2①）；
  检查 8 强化为"看板 absence + DB 零计数"；其余检查语义不变；EXPECTED_CHECKS 仍 11。
- 自起自停服务（sys.executable -m uvicorn，cwd=仓库根）；health 轮询 10 秒超时。
- 端口 8000 被占用：直接报错退出，不换端口。try/finally 必杀服务进程。
- 仅标准库。逐项打印 PASS/FAIL；全过 exit 0，任一 FAIL exit 1。
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TENANT1 = "retail_demo_1"
TENANT2 = "retail_demo_2"
EXPECTED_CHECKS = 11
RESULTS = []


def check(no, desc, ok, extra=""):
    print(f"{'PASS' if ok else 'FAIL'} 检查{no} {desc}" + (f"（{extra}）" if extra else ""))
    RESULTS.append(ok)
    return ok


def api(path, payload=None, method=None, token=None):
    if path == "/api/chat":  # 限流节奏（用户批准 2026-11-15：种子 rps=5 与既有连发冲突，断言零改动）
        time.sleep(0.3)
    url = f"http://127.0.0.1:8000{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"  # 切片 2：鉴权契约（specs.md S9 迁移）
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def audit_rows(rid=None):
    rows = []
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    row = json.loads(line)
                    if rid is None or row.get("request_id") == rid:
                        rows.append(row)
    return rows


def events_count(tenant):
    db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{tenant}.db"))
    try:
        return db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
    finally:
        db.close()


def main():
    # 步骤 0：重建种子 + 清空审计日志
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    if os.path.exists(AUDIT_PATH):
        os.remove(AUDIT_PATH)

    # 端口占用检查：占用即报错退出，不换端口。
    # 探针设 SO_REUSEADDR 与 uvicorn 绑定条件一致——否则前一轮服务 socket 的
    # TIME_WAIT 会让探针假阳性（真实服务本可正常 bind）。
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
        # 就绪轮询（10 秒超时）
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

        # 检查 1：健康
        st, body = api("/api/health")
        check(1, "健康检查 {ok:true}", st == 200 and body == {"ok": True})

        # 切片 2 新增步骤：以 admin_1 登录取 token（后续请求全部带 Bearer）
        st, login_body = api("/api/auth/login", {"username": "admin_1",
                                                 "password": "Admin-Demo-2026"}, method="POST")
        if st != 200 or "token" not in login_body:
            print(f"FAIL 登录步骤 admin_1（rc={st}）")
            sys.exit(1)
        TOKEN = login_body["token"]  # 登录为步骤不计检查项（EXPECTED_CHECKS 仍 11）

        # 检查 2：退款 resolved + billable + 桩标注 + 订单号来自 DB
        st, r2 = api("/api/chat", {"session_id": None, "text": "我要退款"}, token=TOKEN)
        ok2 = (st == 200 and r2["status"] == "resolved" and r2["billable"] is True
               and r2["mode"] == "rule_stand_in" and r2["synthetic"] is True
               and "SO-1-001" in r2["answer"] and "已发货" in r2["answer"])
        check(2, "退款 resolved/billable/桩标注/订单号来自库", ok2,
              f"request_id={r2.get('request_id')}")

        # 检查 2b：同会话第二条消息追加，不新建
        st, r2b = api("/api/chat", {"session_id": r2["session_id"], "text": "快递到哪了"},
                      token=TOKEN)
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT1}.db"))
        n_msgs = db.execute("SELECT COUNT(*) FROM messages WHERE session_id=?",
                            (r2["session_id"],)).fetchone()[0]
        n_sess = db.execute("SELECT COUNT(*) FROM sessions WHERE id=?",
                            (r2["session_id"],)).fetchone()[0]
        db.close()
        check("2b", "同 session 两条消息不新建会话",
              st == 200 and n_msgs == 2 and n_sess == 1)

        # 检查 3：投诉 escalated（escalation 先于 intent）
        st, r3 = api("/api/chat", {"session_id": None, "text": "我要投诉"}, token=TOKEN)
        check(3, "投诉 escalated/billable=false",
              st == 200 and r3["status"] == "escalated" and r3["billable"] is False)

        # 检查 3b：拆封退款 → 包级 block 拦截（escalated + block_answer + 不计量 + intent=null）
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT1}.db"))
        events_before = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
        db.close()
        st, r3b = api("/api/chat", {"session_id": None,
                                    "text": "我要退这个已拆封的商品"}, token=TOKEN)
        with open(os.path.join(REPO_ROOT, "apps", "service", "packs",
                               "retail_aftersales.json"), encoding="utf-8") as f:
            block_answer = json.load(f)["block_answer"]
        judged_3b = [r for r in audit_rows(r3b["request_id"]) if r["step"] == "judged"]
        events_after = events_count(TENANT1)
        ok3b = (st == 200 and r3b["status"] == "escalated"
                and r3b["answer"] == block_answer
                and r3b["billable"] is False
                and "SO-1-001" not in r3b["answer"]
                and events_after == events_before
                and len(judged_3b) == 1 and judged_3b[0]["detail"]["intent"] is None)
        check("3b", "拆封退款：包级 block 拦截/不渲染模板/不计费/judged.intent=null", ok3b)

        # 检查 4：未命中 fallback
        st, r4 = api("/api/chat", {"session_id": None, "text": "今天天气如何"}, token=TOKEN)
        with open(os.path.join(REPO_ROOT, "apps", "service", "packs",
                               "retail_aftersales.json"), encoding="utf-8") as f:
            fallback_answer = json.load(f)["fallback_answer"]
        check(4, "未命中 unresolved + fallback_answer",
              st == 200 and r4["status"] == "unresolved" and r4["answer"] == fallback_answer)

        # 检查 5：看板标注 + 租户 1 计数（A-2①：结构化逐项断言，废除 ">1</td>" 泛匹配；
        # 切片 2 起看板仅渲染登录租户单行，计数由前序检查确定性推出。
        # M4 T04 严格化（授权=specs/m4-batch proposal 盘点清单+tasks T04）：行断言扩为
        # 13 列——新增自动办结率/转人工率（带分母，1 位小数）+原因分布四类，全部值=
        # 审计重算推导（dashboard_metrics），仍逐字节精确；首响中位=非确定统计量，
        # 在指标块由 accept_dashboard 独立对账（design §2），不入精确行）。
        req = urllib.request.Request("http://127.0.0.1:8000/dashboard",
                                     headers={"Authorization": f"Bearer {TOKEN}"})
        with urllib.request.urlopen(req, timeout=5) as r:
            dash = r.read().decode()
        # 前序检查在租户 1 的确定性累计：检查2 新会话 resolved、检查2b 同会话 resolved、
        # 检查3 新会话 escalated、检查3b 新会话 escalated(block)、检查4 新会话 unresolved
        # → sessions=4, messages=5, resolved=2, escalated=2, unresolved=1, events=2；
        # judged 总数=5 → 自动办结率=40.0%（2/5）、转人工率=40.0%（2/5）；
        # 原因分布：检查3=客户主动 1、检查3b block=拦截词 1、其余 0
        expected_t1_row = ("<tr><td>retail_demo_1</td><td>4</td><td>5</td>"
                           "<td>2</td><td>2</td><td>1</td><td>2</td>"
                           "<td>40.0%（2/5）</td><td>40.0%（2/5）</td>"
                           "<td>1</td><td>0</td><td>0</td><td>1</td></tr>")
        t1_rows = [ln for ln in dash.split("\n") if "<tr><td>retail_demo_1</td>" in ln]
        ok5 = ("合成演示数据" in dash and "非模型判定" in dash and "只计量不收费" in dash
               and "已登录：admin_1" in dash
               and len(t1_rows) == 1 and t1_rows[0].strip() == expected_t1_row
               and "首响时长中位=" in dash and "demo 无采集机制" in dash)
        check(5, "看板标注齐全 + 租户 1 行 13 列严格化（计数+比率带分母+原因分布）="
                 "审计重算推导 + 指标块/CSAT 口径标注", ok5)

        # 检查 6：widget HTML 源码字面含两标注
        with urllib.request.urlopen("http://127.0.0.1:8000/widget", timeout=5) as r:
            widget_html = r.read().decode()
        check(6, "widget 源码字面含 合成演示数据/非模型判定",
              "合成演示数据" in widget_html and "非模型判定" in widget_html)

        # 检查 7：三类判定各取一个 request_id → 审计步序正确。
        # 非 refund 路径主不变式=恰 3 行（契约 §6）；refund 路径=例外一恰 4 行
        # （received→judged→refund→metered，D9 接线；授权链=CHANGE-PLAN-M3-ADJ-v1
        # C04+proposal D1，C03 登记例外）。
        def three_lines_ok(rid, expect_last):
            rows = audit_rows(rid)
            steps = [r["step"] for r in rows]
            return (len(rows) == 3 and steps[0] == "received" and steps[1] == "judged"
                    and steps[2] == expect_last)

        def refund_four_lines_ok(rid):
            rows = audit_rows(rid)
            return ([r["step"] for r in rows]
                    == ["received", "judged", "refund", "metered"])
        ok7 = (refund_four_lines_ok(r2["request_id"])
               and three_lines_ok(r3b["request_id"], "responded")
               and three_lines_ok(r4["request_id"], "responded"))
        check(7, "审计步序（refund=4 行含 refund 步，block/fallback=3 行）", ok7)

        # 检查 8：租户 2 计数不变（未产生任何对话与计量）+ admin_1 看板无租户 2 痕迹
        # （切片 2 强化：原"<td>0</td> 在页面出现"泛匹配 → 精确 absence + DB 零计数；
        # M4 T04 扩展（授权=specs/m4-batch proposal 盘点清单）：对账单端点他租户 404
        # 存在性不泄漏 + 对账单 CSV 零他租户字符串）
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT2}.db"))
        t2 = (db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
              db.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
              db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0])
        db.close()
        t2_absent = ("retail_demo_2" not in dash and "碳钢螺栓" not in dash
                     and "SO-2-" not in dash)
        import re as _re

        def _norm_req(b: bytes) -> bytes:
            return _re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', b)
        def _raw_get(path, tok):
            req = urllib.request.Request(
                f"http://127.0.0.1:8000{path}",
                headers={"Authorization": f"Bearer {tok}"})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, e.read()
        st_x, raw_x = _raw_get(
            f"/api/billing/statement?month=2026-11&tenant_id={TENANT2}", TOKEN)
        st_y, raw_y = _raw_get(
            "/api/billing/statement?month=2026-11&tenant_id=no_such_t", TOKEN)
        cross_404 = (st_x == 404 and st_y == 404
                     and _norm_req(raw_x) == _norm_req(raw_y))
        st_ok, stmt_raw = _raw_get("/api/billing/statement?month=2026-11", TOKEN)
        stmt = stmt_raw.decode("utf-8") if st_ok == 200 else ""
        stmt_absent = st_ok == 200 and "retail_demo_2" not in stmt \
            and "SO-2-" not in stmt
        check(8, "租户 2 零对话零计量（跨租户不泄漏）+对账单跨租户 404 逐字节一致+"
                 "对账单零他租户字符串",
              t2 == (0, 0, 0) and t2_absent and cross_404 and stmt_absent)

        # 检查 9：重算一致（审计 resolved 判定数 == billable_events 行数）
        from importlib import util
        spec = util.spec_from_file_location(
            "recompute", os.path.join(REPO_ROOT, "apps", "service", "recompute.py"))
        recompute = util.module_from_spec(spec)
        spec.loader.exec_module(recompute)
        rc = recompute.recompute(AUDIT_PATH, TENANT1)
        check(9, "重算数 == billable_events 行数", rc == events_after,
              f"recompute={rc} events={events_after}")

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
