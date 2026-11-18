#!/usr/bin/env python3
"""一条命令验收（B-S8 办结状态机，design §7 → 检查 1..8）。EXPECTED_CHECKS=8。

- 检查 1-7 委托对应 TDD 测试文件（穷举/边界回滚/执行器五路/审批分离/交接单/
  SLA/幂等——测试即规格符合性，单一来源不重写断言）；
- 检查 8 零系统时钟 grep：base/workflow|orders|eval 业务代码零 datetime.now
  （时钟注入铁律，契约 §3；与 tests/test_closure_state.py 同口径独立复扫）；
- 本脚本不新增出站调用点（pytest 子进程内由既有白名单文件承载网络调用，
  tests/helpers.py）；
- 逐项打印 PASS/FAIL；全过 exit 0，任一 FAIL exit 1；连跑两次一致（不比
  request_id/ts）。

REF1 T11（specs/refactor1-batch specs.md S5/design §5）：公共样板迁
scripts/_accept_lib.py（check/run_pytest/port_guard/footer）——检查 1-8 断言
文本/集合逐条守恒零改动（footer 三形状语义等价归一）。
"""
import glob
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import (  # noqa: E402
    check,
    finish,
    port_guard,
    run_pytest,
    set_expected,
)

EXPECTED_CHECKS = 8


def main():
    set_expected(EXPECTED_CHECKS)
    # 步骤 0：净态守护（端口占用直接报错，不换端口——accept_skeleton §9 同口径；lib）
    port_guard(8000, 8001)

    ok, tail = run_pytest("tests/test_closure_state.py")
    check(1, "状态迁移穷举：合法迁移全图+非法迁移 ≥6 类+时钟注入可重放", ok, tail)

    ok, tail = run_pytest("tests/test_reopen_rollback.py")
    check(2, "24h 重开回滚：23h59m59s/24h00m01s 注入时钟边界+billable 重放误差 0"
             "+reopen 端点", ok, tail)

    ok, tail = run_pytest("tests/test_refund_executor.py")
    check(3, "退款执行器五路：成功/失败回滚/disputed 入队/幂等/超限零写入"
             "（≤100 元=10000 分）", ok, tail)

    ok, tail = run_pytest("tests/test_approval_separation.py")
    check(4, "审批分离：自批自签全组合拦截+admin:approve 仅 admin+svc 机制级"
             "硬拒+端点 403/404", ok, tail)

    ok, tail = run_pytest("tests/test_handoff_sla.py::"
                          "test_escalated_creates_handoff_row")
    check(5, "转人工交接单：escalated→handoffs 行（摘要截断+判定依据）", ok, tail)

    ok, tail = run_pytest("tests/test_handoff_sla.py", "-k", "sla")
    check(6, "SLA 审计：24h 常量注入 now/超时 sla_breach（detail 形状逐字）/"
             "恰 24h 不超/未超零审计", ok, tail)

    ok, tail = run_pytest("tests/test_refund_executor.py", "-k", "duplicate")
    check(7, "幂等拒绝：同 request 重复退款请求防刷，零新写入", ok, tail)

    # 检查 8：零 datetime.now grep（业务代码=base/workflow|orders|eval 全部 .py）
    violations = []
    for pat in ("base/workflow/**/*.py", "base/orders/**/*.py", "base/eval/**/*.py"):
        for p in glob.glob(os.path.join(REPO_ROOT, pat), recursive=True):
            with open(p, encoding="utf-8") as f:
                if "datetime.now" in f.read():
                    violations.append(os.path.relpath(p, REPO_ROOT))
    check(8, "时钟注入铁律：base/workflow|orders|eval 业务代码零 datetime.now",
          violations == [], f"违规={violations}" if violations else "0 命中")

    finish()


if __name__ == "__main__":
    main()
