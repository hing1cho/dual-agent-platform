#!/usr/bin/env python3
"""一条命令验收（specs.md S1-S8 → 检查 1..9，design §9 执行规则）。

- 步骤 0：重建种子 + 清空 logs/audit.jsonl（保证连续两次运行结果一致）。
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


def api(path, payload=None, method=None):
    url = f"http://127.0.0.1:8000{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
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

        # 检查 2：退款 resolved + billable + 桩标注 + 订单号来自 DB
        st, r2 = api("/api/chat", {"tenant_id": TENANT1, "session_id": None, "text": "我要退款"})
        ok2 = (st == 200 and r2["status"] == "resolved" and r2["billable"] is True
               and r2["mode"] == "rule_stand_in" and r2["synthetic"] is True
               and "SO-1-001" in r2["answer"] and "已发货" in r2["answer"])
        check(2, "退款 resolved/billable/桩标注/订单号来自库", ok2,
              f"request_id={r2.get('request_id')}")

        # 检查 2b：同会话第二条消息追加，不新建
        st, r2b = api("/api/chat", {"tenant_id": TENANT1, "session_id": r2["session_id"],
                                    "text": "快递到哪了"})
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT1}.db"))
        n_msgs = db.execute("SELECT COUNT(*) FROM messages WHERE session_id=?",
                            (r2["session_id"],)).fetchone()[0]
        n_sess = db.execute("SELECT COUNT(*) FROM sessions WHERE id=?",
                            (r2["session_id"],)).fetchone()[0]
        db.close()
        check("2b", "同 session 两条消息不新建会话",
              st == 200 and n_msgs == 2 and n_sess == 1)

        # 检查 3：投诉 escalated（escalation 先于 intent）
        st, r3 = api("/api/chat", {"tenant_id": TENANT1, "session_id": None, "text": "我要投诉"})
        check(3, "投诉 escalated/billable=false",
              st == 200 and r3["status"] == "escalated" and r3["billable"] is False)

        # 检查 3b：拆封退款 → 包级 block 拦截（escalated + block_answer + 不计量 + intent=null）
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT1}.db"))
        events_before = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
        db.close()
        st, r3b = api("/api/chat", {"tenant_id": TENANT1, "session_id": None,
                                    "text": "我要退这个已拆封的商品"})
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
        st, r4 = api("/api/chat", {"tenant_id": TENANT1, "session_id": None, "text": "今天天气如何"})
        with open(os.path.join(REPO_ROOT, "apps", "service", "packs",
                               "retail_aftersales.json"), encoding="utf-8") as f:
            fallback_answer = json.load(f)["fallback_answer"]
        check(4, "未命中 unresolved + fallback_answer",
              st == 200 and r4["status"] == "unresolved" and r4["answer"] == fallback_answer)

        # 检查 5：看板标注 + 租户 1 计数
        with urllib.request.urlopen("http://127.0.0.1:8000/dashboard", timeout=5) as r:
            dash = r.read().decode()
        t1_row = ("retail_demo_1" in dash and ">1</td>" in dash
                  and "resolved" in dash and "billable" in dash)
        ok5 = ("合成演示数据" in dash and "非模型判定" in dash and "只计量不收费" in dash
               and t1_row)
        check(5, "看板标注齐全 + 租户 1 有计数", ok5)

        # 检查 6：widget HTML 源码字面含两标注
        with urllib.request.urlopen("http://127.0.0.1:8000/widget", timeout=5) as r:
            widget_html = r.read().decode()
        check(6, "widget 源码字面含 合成演示数据/非模型判定",
              "合成演示数据" in widget_html and "非模型判定" in widget_html)

        # 检查 7：三类判定各取一个 request_id → 审计恰好 3 行，第三步正确
        def three_lines_ok(rid, expect_last):
            rows = audit_rows(rid)
            steps = [r["step"] for r in rows]
            return (len(rows) == 3 and steps[0] == "received" and steps[1] == "judged"
                    and steps[2] == expect_last)
        ok7 = (three_lines_ok(r2["request_id"], "metered")
               and three_lines_ok(r3b["request_id"], "responded")
               and three_lines_ok(r4["request_id"], "responded"))
        check(7, "三类判定各 3 行审计（resolved→metered，其余→responded）", ok7)

        # 检查 8：租户 2 计数不变（未产生任何对话与计量）
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT2}.db"))
        t2 = (db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
              db.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
              db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0])
        db.close()
        t2_dash_zero = all(f"<td>{t2[i]}</td>" in dash for i in range(3)) and \
            f"<td>{TENANT2}</td>" in dash
        check(8, "租户 2 零对话零计量（跨租户不泄漏）",
              t2 == (0, 0, 0) and t2_dash_zero)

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
