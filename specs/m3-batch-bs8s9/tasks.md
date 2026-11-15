# Tasks — M3 批次（B-S8+B-S9）

> TDD 任务全部 a/b 拆分；前置=B-S6 签收 ✓；C2 报告字面量纪律；排他会话纪律。

## T00 文档同步+D5 落点
覆盖 docs/ + 本 spec 四件 + handoffs 一对；AGENTS 阶段段替换；**helpers.post 超时 5s→12s（CHANGE-PLAN-M2-B6-ADJ-v1 C4 授权）**+全量回归 ×2 取证；gate 20 项基线 PASS。commit `T00`。

## T01 状态机 reducer（TDD）
tests/test_closure_state.py（合法迁移全图+非法 ≥6 类+零 datetime.now grep 断言）→红；base/workflow/closure.py（design §1 DDL+reducer）→绿。commit `T01a/b`。

## T02 重开回滚（TDD）
tests/test_reopen_rollback.py（24h 内回滚+billable 重放误差 0+23h59m/24h01m 边界）→红；recompute 扩展+reducer 接入 →绿。commit `T02a/b`。

## T03 退款执行器（TDD）
tests/test_refund_executor.py（五路：成功/失败回滚/disputed/幂等/超限）→红；base/orders/refund_executor.py+refunds/disputes 表+audit step=refund（design §2 形状）→绿。commit `T03a/b`。

## T04 审批分离（TDD）
tests/test_approval_separation.py（自批自签全组合拦截+admin:approve 矩阵）→红；base/workflow/approval.py+RBAC 加行+审批端点 →绿。commit `T04a/b`。

## T05 交接与 SLA（TDD）
tests/test_handoff_sla.py（escalated 交接单/SLA 超时事件）→红；base/workflow/handoff.py →绿。commit `T05a/b`。

## T06 黄金集消费机制（TDD）
tests/test_golden_harness.py（空标注挂起/全标注比对/kappa 公式）→红；base/eval/golden.py+run_eval --golden 扩展 →绿。commit `T06a/b`。

## T07 Badcase 闭环（TDD）
tests/test_badcase.py（四类归因/c-blk-005 首条/证据链接）→红；badcases 表+入队机制 →绿。commit `T07a/b`。

## T08 accept_closure.py
8 项（design §7）；连跑两次一致。commit `T08`。

## T09 既有回归
全量 pytest+六验收+run_eval ×2 全绿。commit `T09`。

## T10 诚实矩阵
FR-B05/06 已实现+边界（生产抽检口径=设计目标）、F-04 升级、#8 挂起如实。commit `T10`。

## T11 门禁基线（授权任务）
gate.sh 用例 21=accept_closure；manifest/protected 重算（含 helpers.post 授权改动）；gate **21 项** ALL PASS ×2。commit `T11`。

## T12 收尾
终态回归 ×2+RETURN.md（逐任务+红绿+accept ×2+#8 挂起声明+偏差清单）。commit `T12`；**停止，交回**。
