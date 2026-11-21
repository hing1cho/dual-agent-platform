#!/usr/bin/env python3
"""G2 仿真回归重放 runner（tasks T-G2-3，specs/gates-g1-g3 specs.md S5，design §8）。

合成演示数据 · 规则替身（非模型判定）· 只计量不收费。

执行规则照 accept_skeleton.py §9（design §8）：
- 步骤 0 重建种子 + 清空审计日志；另预建越权用例固定会话（sess-t1-fixed-01 归租户 1、
  sess-t2-fixed-01 归租户 2，供跨租户越权用例引用）；
- sys.executable -m uvicorn 自起自停（cwd=仓库根）；health 轮询 10 秒超时；
- 端口 8000 占用直接报错退出（探针 SO_REUSEADDR 与 uvicorn 绑定条件一致）；
- try/finally 必杀服务进程；仅标准库。

带鉴权重放（切片 2 契约，specs/b-m2-tenant-isolation design §4/§6）：
- 先以 admin_1 / admin_2 登录取 token（登录为步骤不计用例）；
- 每条 case 以 as_user 的 token 调 POST /api/chat（租户身份=token，body 不带 tenant_id）；
- 逐条比对 expected.json：HTTP 状态 / status / answer（整串）/ billable /
  审计行序列（含 denied 行；成功路径恰好 3 行不变式）/ judged.detail.intent / error.code；
- 失败逐条打印 `FAIL case_id=<id> request_id=<rid> 期望... 实际...`（可定位到具体 case）；
- 结尾断言 passed==EXPECTED_CASES(66，SEC1 T01c：60 既有+6 对抗)；全过 exit 0，任一 FAIL exit 1。
"""
import datetime
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)  # 脚本方式直跑自举（--golden 需 import base.eval.golden）
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
SESSIONS_PATH = os.path.join(REPO_ROOT, "data", "eval", "sessions.json")
EXPECTED_PATH = os.path.join(REPO_ROOT, "data", "eval", "expected.json")
EXPECTED_CASES = 66
LOGIN = {"admin_1": ("Admin-Demo-2026", "retail_demo_1"),
         "admin_2": ("Admin-Demo-2026", "retail_demo_2")}
FIXED_SESSIONS = [("sess-t1-fixed-01", "retail_demo_1"),
                  ("sess-t2-fixed-01", "retail_demo_2")]

# REF1 T02（specs/refactor1-batch specs.md S1 第 4 条 J1/tasks T02 授权；design §1
# 回放器扩展=消费侧，重放主口径零改动）：escalated/reopened/disputed 三类人工干预
# 事件在重放处写 labels(synthetic=1)。事件→source 映射（值域⊆labels 四枚举）：
# escalated→escalation_closed（labels.py 模块注释口径：chat 判定 escalated 的重放
# 回写）/reopened→reopen/disputed→approve（争议处置）。回写走 base.workflow.labels
# .write_label 唯一写入出口（T01），本模块不直写 SQL。
THREE_EVENT_SOURCES = {"escalated": "escalation_closed",
                       "reopened": "reopen",
                       "disputed": "approve"}
REPLAY_LABEL_TEXT = {"escalated": "chat 判定 escalated（重放回写）",
                     "reopened": "办结重开（重放回写）",
                     "disputed": "退款争议处置（重放回写）"}
REPLAY_LABELER = "replay:run_eval"


def write_replay_label(tenant, request_id, event_status, *, now=None, labeler=None):
    """三类事件→labels 回写一行 synthetic=1（重放真值，S1 第 4 条/铁律 1）。

    事件类越界 ValueError（不落库）；request_id 必备（真值必须可溯源到 request）。
    """
    if event_status not in THREE_EVENT_SOURCES:
        raise ValueError(f"重放事件类越界（三类={sorted(THREE_EVENT_SOURCES)}）:"
                         f" {event_status!r}")
    if not request_id:
        raise ValueError("重放回写 request_id 必备（真值必须可溯源）")
    from base.workflow.labels import write_label
    db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{tenant}.db"))
    try:
        return write_label(db, source=THREE_EVENT_SOURCES[event_status],
                           label=REPLAY_LABEL_TEXT[event_status],
                           labeler=labeler or REPLAY_LABELER,
                           now=now or datetime.datetime.now(),
                           request_id=request_id, synthetic=1)
    finally:
        db.close()


def check_labels_criterion(events, rows):
    """J1 验收判据（specs/refactor1-batch specs.md S1 第 4 条，机器可否证）：
    labels 行数=三类事件计数；逐 request 恰 1 行；全部 synthetic=1（铁律 1）；
    行集合与事件 request 集合一致。rows 形状=labels 7 列元组。"""
    assert len(rows) == len(events), (
        f"labels 行数 {len(rows)} != 三类事件计数 {len(events)}（J1 判据）")
    assert all(e[1] for e in events), "事件缺 request_id（真值必须可溯源）"
    assert {r[1] for r in rows} == {e[1] for e in events}, (
        "labels 行与事件 request 集合不一致（J1 判据）")
    assert len(rows) == len({r[1] for r in rows}), (
        "逐 request 恰 1 行被破坏（J1 判据）")
    assert all(r[6] == 1 for r in rows), (
        "重放回写行存在 synthetic!=1（铁律 1/J1 判据）")


def api(path, payload=None, token=None):
    if path == "/api/chat":  # 限流节奏（用户批准 2026-11-15：种子 rps=5 与既有连发冲突，断言零改动）
        time.sleep(0.3)
    url = f"http://127.0.0.1:8000{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def audit_rows(rid):
    rows = []
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    row = json.loads(line)
                    if row.get("request_id") == rid:
                        rows.append(row)
    return rows


def main():
    # B-S9 T06（design §5）：--golden=黄金集评测模式——只跑 F-04 黄金集消费机制
    # （base/eval/golden.py 单一出口），不跑 60 条重放；无参调用口径零改动
    # （gate 用例 14 不变）。标注列空=kappa 挂起（待标注，不填估计值）。
    import argparse

    from base.eval.golden import golden_report, print_report

    parser = argparse.ArgumentParser(description="G2 仿真回归重放 / 黄金集评测")
    parser.add_argument("--golden", action="store_true",
                        help="黄金集评测模式（GOLDEN_PATH 指向私藏目录，标注列空=挂起）")
    args = parser.parse_args()
    if args.golden:
        print_report(golden_report())
        sys.exit(0)

    # 步骤 0：重建种子 + 清空审计/trace + 预建越权固定会话
    # （trace 清空=M3 补充任务包 T01：verify_traces 对账以本 runner 日志为自洽集合，
    # 与既有清空 audit 同一意图；否则 pytest 期孤儿 trace 行致对账假红）
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    if os.path.exists(AUDIT_PATH):
        os.remove(AUDIT_PATH)
    trace_path = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
    if os.path.exists(trace_path):
        os.remove(trace_path)
    for sess_id, tenant in FIXED_SESSIONS:
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{tenant}.db"))
        try:
            db.execute("INSERT INTO sessions(id, tenant_id, created_at) VALUES(?,?,?)",
                       (sess_id, tenant, "2026-11-14T00:00:00"))
            db.commit()
        finally:
            db.close()

    # 端口占用检查（同 accept_skeleton：探针 SO_REUSEADDR 防 TIME_WAIT 假阳性）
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
    passed, failed = 0, 0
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

        # 登录取 token（步骤不计用例）
        tokens = {}
        for user, (password, _tenant) in LOGIN.items():
            st, body = api("/api/auth/login", {"username": user, "password": password})
            if st != 200 or "token" not in body:
                print(f"FAIL 登录步骤 {user}（rc={st}）")
                sys.exit(1)
            tokens[user] = body["token"]

        cases = json.load(open(SESSIONS_PATH, encoding="utf-8"))["cases"]
        expected = json.load(open(EXPECTED_PATH, encoding="utf-8"))["cases"]
        assert len(cases) == EXPECTED_CASES, \
            f"eval 库 {len(cases)} 条 != EXPECTED_CASES {EXPECTED_CASES}"
        assert len(expected) == EXPECTED_CASES, \
            f"期望快照 {len(expected)} 条 != EXPECTED_CASES {EXPECTED_CASES}"

        events = []  # T02 三类事件台账 [(tenant, request_id, event_status)]
        for c in cases:
            cid = c["case_id"]
            exp = expected[cid]
            st, body = api("/api/chat", {"session_id": c["session_id"], "text": c["text"]},
                           token=tokens[c["as_user"]])
            # T02 重放回写（specs/refactor1-batch S1 第 4 条）：三类事件处写
            # labels(synthetic=1)——物理事件即写真值，与用例断言成败无关
            # （真值不允许蒸发）。事件台账独立于回写成功先登记（反向红教训：
            # 若随回写登记，回写路径整体被禁则判据 0==0 空转不设防）；
            # 回写失败 fail closed（不静默吞真值）。
            event_status = body.get("status") if st == 200 else None
            if event_status in THREE_EVENT_SOURCES:
                rid_ev = body.get("request_id")
                events.append((LOGIN[c["as_user"]][1], rid_ev, event_status))
                try:
                    write_replay_label(LOGIN[c["as_user"]][1], rid_ev, event_status)
                except Exception as e:  # noqa: BLE001 —— 真值回写失败不静默
                    print(f"FAIL labels 重放回写失败 case_id={cid}: {e}")
                    sys.exit(1)
            errs = []
            if st != exp["expected_http_status"]:
                errs.append(f"http_status 期望 {exp['expected_http_status']} 实际 {st}")
            rid = body.get("request_id") or (body.get("error") or {}).get("request_id")
            if st == 200:
                if body.get("status") != exp["expected_status"]:
                    errs.append(f"status 期望 {exp['expected_status']} 实际 {body.get('status')}")
                if body.get("answer") != exp["expected_answer"]:
                    errs.append(f"answer 期望 {exp['expected_answer']!r} 实际 {body.get('answer')!r}")
                if body.get("billable") != exp["expected_billable"]:
                    errs.append(f"billable 期望 {exp['expected_billable']} 实际 {body.get('billable')}")
                if body.get("mode") != "rule_stand_in" or body.get("synthetic") is not True:
                    errs.append("桩标注缺失（mode/synthetic）")
            else:
                code = (body.get("error") or {}).get("code")
                if code != exp["expected_error_code"]:
                    errs.append(f"error.code 期望 {exp['expected_error_code']} 实际 {code}")

            rows = audit_rows(rid) if rid else []
            steps = [r["step"] for r in rows]
            if steps != exp["expected_audit_steps"]:
                errs.append(f"audit_steps 期望 {exp['expected_audit_steps']} 实际 {steps}")
            judged = [r for r in rows if r["step"] == "judged"]
            got_intent = judged[0]["detail"].get("intent") if judged else None
            if st == 200 and got_intent != exp["expected_intent"]:
                errs.append(f"judged.intent 期望 {exp['expected_intent']} 实际 {got_intent}")

            if errs:
                failed += 1
                print(f"FAIL case_id={cid} request_id={rid} " + "；".join(errs))
            else:
                passed += 1
                print(f"PASS case_id={cid} request_id={rid}")

        # T02 J1 验收判据（specs/refactor1-batch specs.md S1 第 4 条，机器可否证）：
        # 锚定①=期望库三类计数（独立于回写代码路径——反向红教训：判据若只对
        # 行数 vs 事件台账对账，整体禁用回写块则 0==0 空转不设防）；锚定②=逐
        # 事件租户 labels 行数=事件台账（逐 request 恰 1 行，全部 synthetic=1）。
        lib_expected = sum(1 for v in expected.values()
                           if v.get("expected_status") in THREE_EVENT_SOURCES)
        if len(events) != lib_expected:
            print(f"FAIL J1 三类物理事件总数 {len(events)} != 期望库计数 "
                  f"{lib_expected}（回写块被削弱或判定链漂移）")
            sys.exit(1)
        for tenant in sorted({t for t, _rid, _s in events}):
            db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                              f"{tenant}.db"))
            try:
                has_table = db.execute("SELECT COUNT(*) FROM sqlite_master WHERE"
                                       " name='labels'").fetchone()[0]
                rows = (db.execute("SELECT id, request_id, source, label, labeler,"
                                   " created_at, synthetic FROM labels").fetchall()
                        if has_table else [])
            finally:
                db.close()
            try:
                check_labels_criterion([e for e in events if e[0] == tenant], rows)
            except AssertionError as e:
                print(f"FAIL J1 labels 验收判据（{tenant}）: {e}")
                sys.exit(1)
        print(f"J1 labels 验收判据：labels 行数=三类事件计数 {len(events)}"
              f"（escalated+reopened+disputed）全过")

        print(f"\npassed={passed}/{EXPECTED_CASES}")
        if passed != EXPECTED_CASES:
            print("FAIL 存在未通过用例")
            sys.exit(1)
        # 变更触发台账快照（specs/m4-batch specs.md S4/design §4，tasks T07 授权）：
        # 全量回归成功→写四类哈希快照，供 check_change_trigger 发布闸比对；
        # 写失败不改变本 runner 结论（台账属留痕，闸判定在 gate 独立用例）
        try:
            from scripts.check_change_trigger import write_snapshot
            write_snapshot(result="PASS", cases=EXPECTED_CASES)
            print("变更触发台账快照已更新（data/eval/.last_regression_state.json）")
        except Exception as e:  # noqa: BLE001 —— 台账留痕失败不吞回归结论
            print(f"warn: 台账快照写入失败（不影响回归结论）: {e}")
        print("eval 回归结论：全部 PASS")
        sys.exit(0)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
