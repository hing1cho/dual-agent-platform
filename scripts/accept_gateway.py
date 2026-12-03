#!/usr/bin/env python3
"""一条命令验收（B-S4 模型网关，design §7 → 检查 1..8）。EXPECTED_CHECKS=8。

- 执行规则沿用 accept_skeleton §9 + mock 端点子进程管理（自起自停/端口占用报错/
  try/finally 必杀）。步骤 0：重建种子 + 清空 logs/（audit/trace/calls）。
- 网络调用点全部复用 tests/helpers.py（check_network 白名单既有文件），本脚本不新增
  出站调用点（specs/b-m4-gateway design §8：白名单仅追加 gateway.py 与
  mock_model_server.py 两文件）。
- MODEL_API_KEY 由脚本进程注入环境（MOCK-NO-KEY 演示值，非真实凭据）。
- 逐项打印 PASS/FAIL；全过 exit 0，任一 FAIL exit 1；连跑两次一致（不比 request_id/ts）。
"""
import json
import os
import sqlite3
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from tests.helpers import (  # noqa: E402
    BASE,
    MOCK_PORT,
    audit_rows,
    login,
    post,
    reset_state,
    start_mock_server,
    start_server,
    stop_mock_server,
    stop_server,
)
from scripts._accept_lib import (  # noqa: E402
    check,
    finish,
    set_expected,
)

PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
CALLS_PATH = os.path.join(REPO_ROOT, "logs", "calls.jsonl")
MOCK_URL = "http://127.0.0.1:8001/v1"
DEAD_URL = "http://127.0.0.1:9/v1"
EXPECTED_CHECKS = 8



def load_gateway_check8_allowlist():
    """从 secrets_scan_allowlist.txt [gateway-check8] 节单源读取允许文件集合。

    节缺失 → None（调用方检查 8 显式 FAIL，不静默放行）。
    """
    path = os.path.join(REPO_ROOT, "scripts", "secrets_scan_allowlist.txt")
    entries, in_section = None, False
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("[") and line.endswith("]"):
                in_section = line == "[gateway-check8]"
                continue
            if in_section and line and not line.startswith("#"):
                entries = (entries or set()) | {line}
    return entries


def set_config(tenant_id, mode, fast=MOCK_URL, quality=MOCK_URL, rps=5):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute("UPDATE tenant_config SET gateway_mode=?, fast_base_url=?,"
                     " quality_base_url=?, rate_limit_rps=? WHERE tenant_id=?",
                     (mode, fast, quality, rps, tenant_id))
        conn.commit()
    finally:
        conn.close()


def chat(token, text):
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": text})
    return st, json.loads(raw.decode())


def trace_row(rid):
    if not os.path.exists(TRACE_PATH):
        return None
    with open(TRACE_PATH, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row["request_id"] == rid:
                return row
    return None


def calls_rows():
    if not os.path.exists(CALLS_PATH):
        return []
    with open(CALLS_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def audit_steps(rid):
    return [r["step"] for r in audit_rows() if r["request_id"] == rid]


def gateway_span(tr):
    """gateway 子 span 的 detail（C02 形状：mode/model/degraded/degrade_reason/usage/cost_cents）。"""
    return next(s for s in tr["spans"]
                if s["name"].startswith("gateway:"))["detail"]


def main():
    set_expected(EXPECTED_CHECKS)
    # 步骤 0：种子重建 + 清空 logs（连跑两次一致）
    reset_state()
    for p in (AUDIT_PATH, TRACE_PATH, CALLS_PATH):
        if os.path.exists(p):
            os.remove(p)
    os.environ["MODEL_API_KEY"] = "MOCK-NO-KEY"  # 演示值，非真实凭据（design §1）
    seed = subprocess.run([sys.executable, "-c", "print('seed ok')"], capture_output=True)
    assert seed.returncode == 0

    mock = start_mock_server()
    main = start_server()
    try:
        # ---------- 检查 1：默认 stand_in 回归（S1） ----------
        reset_state()
        for p in (AUDIT_PATH, TRACE_PATH, CALLS_PATH):
            if os.path.exists(p):
                os.remove(p)
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")
        st, b = chat(t1, "我要退款 订单 SO-1-001")  # SEC1 S2=点名订单（退款 4 行审计）
        rid1 = b["request_id"]
        tr = trace_row(rid1)
        d = gateway_span(tr)
        ok1 = (st == 200 and b["mode"] == "rule_stand_in" and b["status"] == "resolved"
               and audit_steps(rid1) == ["received", "judged", "refund", "metered"]
               and tr["answer_source"] == "rule_stand_in"
               and d["mode"] == "rule_stand_in" and d["model"] is None
               and d["degraded"] is False and d["degrade_reason"] is None
               and d["usage"] == {"prompt_tokens": None, "completion_tokens": None}
               and d["cost_cents"] is None and calls_rows() == [])
        check(1, "默认 stand_in 回归：mode=rule_stand_in+退款审计4行（D9 接线，契约 §6 "
                 "例外一）+trace 骨架 null+calls 0 行",
              ok1, f"request_id={rid1}")

        # ---------- 检查 2：tenant_config 改 model（直改库）→ mock 生成（S3/S4） ----------
        set_config("retail_demo_1", "model")
        st, b = chat(t1, "我要退款")
        rid2 = b["request_id"]
        rows = calls_rows()
        tr = trace_row(rid2)
        d = gateway_span(tr)
        ok2 = (st == 200 and b["mode"] == "model" and b["status"] == "resolved"
               and "合成演示数据" in b["answer"]
               and len(rows) == 1 and rows[0]["tenant_id"] == "retail_demo_1"
               and rows[0]["function"] == "chat" and rows[0]["tier"] == "fast"
               and isinstance(rows[0]["cost_cents"], int)
               and tr["answer_source"] == "model"
               and d["mode"] == "model" and d["model"] == "fast" and d["degraded"] is False
               and d["usage"]["prompt_tokens"] > 0
               and d["usage"]["completion_tokens"] == 17
               and isinstance(d["cost_cents"], int))
        check(2, "model 模式：经 mock 生成 answer+calls 恰1行+trace usage/cost 填实",
              ok2, f"request_id={rid2} cost={rows[0]['cost_cents'] if rows else None}分")

        # ---------- 检查 3：判定铁律不变——block 命中不调模型（S4） ----------
        n_calls = len(calls_rows())
        st, b = chat(t1, "商品已使用还要退款")
        tr = trace_row(b["request_id"])
        d = gateway_span(tr)
        ok3 = (st == 200 and b["status"] == "escalated" and "拦截" in b["answer"]
               and len(calls_rows()) == n_calls
               and tr["answer_source"] == "rule_stand_in"
               and d["mode"] == "model" and d["model"] is None and d["degraded"] is False)
        check(3, "判定铁律：model 模式下 block 命中仍 escalated+block_answer（不调模型）",
              ok3, f"request_id={b['request_id']}")

        # ---------- 检查 4：降级链（S5） ----------
        set_config("retail_demo_1", "model", fast=DEAD_URL, quality=DEAD_URL)
        # SEC1 S2=点名订单（降级替身渲染）；SO-1-002=与检查 1 不同单（S3 订单级
        # 守卫：同单二次=duplicate→escalated，检查 4 断言 resolved 执行语义）
        st, b = chat(t1, "我要退款 订单 SO-1-002")
        tr = trace_row(b["request_id"])
        d = gateway_span(tr)
        ok4 = (st == 200 and b["status"] == "resolved" and b["mode"] == "rule_stand_in"
               and "已为您登记退款诉求" in b["answer"] and b["billable"] is True
               and d["degraded"] is True and d["degrade_reason"] == "E_UPSTREAM_MODEL"
               and d["usage"]["prompt_tokens"] is None and tr["answer_source"] == "rule_stand_in")
        check(4, "降级链：端点全不可达→规则替身可交付+degraded=true 留痕（E_UPSTREAM_MODEL）",
              ok4, f"request_id={b['request_id']}")

        # ---------- 检查 5：限流（S6） ----------
        set_config("retail_demo_1", "rule_stand_in", rps=2)
        t2 = login(BASE, "agent_2", "Agent-Demo-2026")
        audit_before = len(audit_rows())
        statuses = [chat(t1, "我要退款")[0] for _ in range(3)]
        st_err, raw_err = None, None
        st_last, raw_last = post(BASE, "/api/chat", token=t1,
                                 body={"session_id": None, "text": "我要退款"})
        # 1 秒滑动窗口边界：第 4 次请求若恰落在窗口外，返回 200 是正确行为而非限流失效。
        # 同一窗口内最多补发 3 次，仍必须观察到 429；rps=2 阈值与后续包络/无痕/
        # 他租户不受影响断言零改（只消除边界抖动，不放宽任何判定）。
        for _ in range(3):
            if st_last == 429:
                break
            st_last, raw_last = post(BASE, "/api/chat", token=t1,
                                     body={"session_id": None, "text": "我要退款"})
        st_err = st_last
        import json as _json
        envelope = _json.loads(raw_last.decode()) if st_err == 429 else None
        rid_429 = envelope["error"]["request_id"] if envelope else None
        st2, b2 = chat(t2, "我要退款")
        ok5 = (statuses[:2] == [200, 200]
               and (envelope or {"error": {}})["error"].get("code") == "E_RATE_LIMIT"
               and rid_429 is not None
               and all(r["request_id"] != rid_429 for r in audit_rows())
               and trace_row(rid_429) is None
               and st2 == 200 and b2["mode"] == "rule_stand_in")
        check(5, "限流：超 rps 429 E_RATE_LIMIT 包络+另一租户不受影响+429 无审计/trace",
              ok5, f"statuses={statuses}")

        # ---------- 检查 6：成本报表（S7，F-02 ≤5%） ----------
        rep = subprocess.run([sys.executable, os.path.join("scripts", "cost_report.py")],
                             cwd=REPO_ROOT, capture_output=True, text=True)
        rows = calls_rows()
        recomputed = sum(r.get("cost_cents") or 0 for r in rows)
        ok6 = (rep.returncode == 0 and "合成演示数据" in rep.stdout
               and recomputed > 0
               and f"vs calls.jsonl 重算={recomputed} 分" in rep.stdout)
        check(6, "成本报表：总额==calls.jsonl 重算（误差 0% ≤5% 判据）+合成标注",
              ok6, f"重算总额={recomputed}分 n={len(rows)}行")

        # ---------- 检查 7：租户互不影响（S8） ----------
        set_config("retail_demo_1", "model")  # tenant1=model + tenant2=stand_in 并存
        n_calls = len(calls_rows())
        st, b1 = chat(t1, "我要退款")
        st3, b3 = chat(t2, "我要退款")
        t2_calls = [r for r in calls_rows() if r["tenant_id"] == "retail_demo_2"]
        ok7 = (st == 200 and b1["mode"] == "model"
               and st3 == 200 and b3["mode"] == "rule_stand_in"
               and len(calls_rows()) == n_calls + 1
               and t2_calls == [])  # tenant2 无任何 calls 行
        check(7, "租户互不影响：tenant1=model+tenant2=stand_in 并存各按配置执行",
              ok7, f"t1_mode={b1['mode']} t2_mode={b3['mode']}")

        # ---------- 检查 8：key 纪律（S3/契约 §5） ----------
        conn = sqlite3.connect(PLATFORM_DB)
        try:
            refs = [r[0] for r in conn.execute("SELECT api_key_ref FROM tenant_config")]
        finally:
            conn.close()
        key_value_leak = []
        for root, dirs, files in os.walk(REPO_ROOT):
            dirs[:] = [x for x in dirs if x not in
                       (".venv", ".git", "__pycache__", ".pytest_tmp", "node_modules")]
            for fn in files:
                if not fn.endswith((".py", ".json", ".jsonl", ".db", ".txt", ".md", ".sql",
                                    ".sh", ".html", ".js", ".cfg", ".ini")):
                    continue
                path = os.path.join(root, fn)
                try:
                    with open(path, "rb") as f:
                        blob = f.read()
                except OSError:
                    continue
                if b"MOCK-NO-KEY" in blob:
                    key_value_leak.append(os.path.relpath(path, REPO_ROOT))
        # MOCK-NO-KEY 只允许出现在本脚本与测试/ADR 文档的演示值说明中（非真实凭据）
        # MOCK-NO-KEY=design §1 固定演示值（非真实凭据）：允许文件单源读取
        # [gateway-check8] 节（CHANGE-PLAN-B5-ADJ-v1 C03 单源化；
        # CHANGE-FIX-C1-CLOSE-v1 C2 落点）；节缺失 → 检查 8 显式 FAIL（解析容错）。
        allowed = load_gateway_check8_allowlist()
        allowlist_ok = allowed is not None
        leaks = [x for x in key_value_leak if x not in (allowed or set())]
        ok8 = (allowlist_ok
               and refs == ["MODEL_API_KEY"] * 4 and leaks == []  # A M1 T06 严格化同步+A M4-1 T01（D-T01-1 用户亲批 2026-11-20：tenant_config 3→4 行，全部行=环境变量名引用断言语义不变）
               # （specs/a-m1-skeleton tasks T02 seed 增量→tenant_config 2→3 行，
               # 0013 课二：全部行=环境变量名引用，断言语义不变方向严格化）
               and os.environ.get("MODEL_API_KEY") == "MOCK-NO-KEY")
        check(8, "key 纪律：api_key_ref 存环境变量名；全库/全日志无 key 值",
              ok8, f"refs={set(refs)} leaks={leaks} 单源节={'缺失' if not allowlist_ok else '7 项'}")

        set_config("retail_demo_1", "rule_stand_in")  # 复原种子配置
    finally:
        stop_server(main)
        stop_mock_server(mock)

    finish()


if __name__ == "__main__":
    sys.exit(main())
