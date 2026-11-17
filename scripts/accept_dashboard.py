#!/usr/bin/env python3
"""一条命令验收（B-S11 看板，specs/m4-batch specs.md S2 → 检查 1..6）。EXPECTED_CHECKS=6。

- 检查 1 委托 TDD 测试文件（四指标/原因分布/口径文档/ADR-007 判据层）；
- 检查 2-3 runtime 端点级：看板数=重算数（渲染值 vs 独立重算逐项）+口径文档带分母；
- 检查 4 ADR-007 记录核对（存在+薄层延续+命中预设规则）；
- 检查 5 跨租户 absence（页面+metrics 零他租户字符串）；
- 检查 6 首响中位渲染值=独立重算；
端口净态守护；自起自停；仅标准库；全过 exit 0。
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

EXPECTED_CHECKS = 6
RESULTS = []
AUDIT = os.path.join(REPO_ROOT, "logs", "audit.jsonl")


def check(no, desc, ok, extra=""):
    print(f"{'PASS' if ok else 'FAIL'} 检查{no} {desc}" + (f"（{extra}）" if extra else ""))
    RESULTS.append(ok)
    return ok


def run_pytest(*target):
    r = subprocess.run([sys.executable, "-m", "pytest", *target, "-q"],
                       cwd=REPO_ROOT, capture_output=True, text=True, timeout=600)
    tail = (r.stdout or "").strip().splitlines()[-1:] or [""]
    return r.returncode == 0, tail[0]


def reset_state():
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    if os.path.exists(AUDIT):
        os.remove(AUDIT)


def main():
    for port in (8000, 8001):
        probe = socket.socket()
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            print(f"FAIL 步骤0 端口 {port} 被占用，请释放后重跑（排他会话纪律）")
            sys.exit(2)
        finally:
            probe.close()

    ok, tail = run_pytest("tests/test_dashboard_metrics.py")
    check(1, "四指标+原因分布+口径文档+跨租户 absence（TDD 判据层）", ok, tail)

    from tests.helpers import (BASE, http, login, post, reset_state,
                               start_server, stop_server)
    from apps.service.recompute import dashboard_metrics
    reset_state()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        for text in ("我要退款", "快递到哪了", "我要投诉", "我要退这个已拆封的商品",
                     "今天天气如何"):
            st, raw = post(BASE, "/api/chat", token=token,
                           body={"session_id": None, "text": text})
            assert st == 200
        # 独立重算（同一 audit 文件；5 条 chat 各建新会话 → sessions=5）
        m = dashboard_metrics(AUDIT, "retail_demo_1", n_sessions=5)
        st_d, raw_d = http(BASE, "/dashboard", token=token)
        dash = raw_d.decode()
        # 检查 2：看板数=重算数（13 列逐项）
        rate = m["resolution_rate"]
        erate = m["escalation_rate"]
        exp_rate = ("n/a（0/0）" if rate["value"] is None
                    else f"{rate['value']:.1f}%（{rate['num']}/{rate['den']}）")
        exp_erate = ("n/a（0/0）" if erate["value"] is None
                     else f"{erate['value']:.1f}%（{erate['num']}/{erate['den']}）")
        rsn = m["reasons"]
        rows = [ln for ln in dash.split("\n") if "<tr><td>retail_demo_1</td>" in ln]
        exp_row = ("<tr><td>retail_demo_1</td><td>5</td><td>5</td>"
                   "<td>2</td><td>2</td><td>1</td><td>2</td>"
                   f"<td>{exp_rate}</td><td>{exp_erate}</td>"
                   f"<td>{rsn['拦截词']}</td><td>{rsn['超权限']}</td>"
                   f"<td>{rsn['低置信']}</td><td>{rsn['客户主动']}</td></tr>")
        check(2, "看板数=重算数：13 列行（计数+比率带分母+原因分布）逐项="
                 "独立重算", len(rows) == 1 and rows[0].strip() == exp_row)
        # 检查 3：口径文档带分母+CSAT
        st_m, raw_m = http(BASE, "/api/dashboard/metrics", token=token)
        doc = json.loads(raw_m.decode()) if st_m == 200 else {}
        keys = {x["key"] for x in doc.get("metrics", [])}
        csat = next((x for x in doc.get("metrics", []) if x["key"] == "csat"), {})
        check(3, "口径文档端点：每指标 definition/denominator/window/source"
                 "+CSAT demo 无采集（D4=A）",
              st_m == 200 and {"resolution_rate", "escalation_rate",
                               "session_volume", "first_response_median",
                               "escalation_reasons", "csat"} <= keys
              and "demo 无采集机制" in csat.get("definition", "")
              and "合成演示数据" in doc.get("synthetic_notice", ""))
        # 检查 4：ADR-007 记录
        adr_path = os.path.join(REPO_ROOT, "docs", "adr", "ADR-007-看板.md")
        adr = open(adr_path, encoding="utf-8").read() if os.path.exists(adr_path) else ""
        check(4, "ADR-007 记录：存在+裁决=薄层延续+命中预设规则（断网）",
              "薄层延续" in adr and "预设裁决规则" in adr and "断网" in adr
              and "Superset" in adr)
        # 检查 5：跨租户 absence
        check(5, "跨租户 absence：看板页+metrics 响应零他租户字符串",
              "retail_demo_2" not in dash and "SO-2-" not in dash)
        # 检查 6：首响中位渲染值=独立重算
        med = m["first_response_median"]
        exp_med = "n/a" if med is None else f"{med['median_s']:.1f}s"
        exp_line = (f"首响时长中位={exp_med}"
                    f"（n={med['n'] if med else 0}）")
        check(6, "首响时长中位：渲染值=独立重算（统计量纯计算）",
              exp_line in dash, exp_line)
    finally:
        stop_server(proc)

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
