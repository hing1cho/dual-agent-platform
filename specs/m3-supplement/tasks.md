# Tasks — M3 补充任务包

> 前置=M3 签收 ✓（tag m3-exit）；授权=CHANGE-PLAN-M3-ADJ-v1 C04 + 本 proposal D1（用户拍板后方可派发）；TDD a/b 拆分；排他会话纪律。

## T00 文档同步
spec 四件+指令对入 demo；AGENTS demo 副本阶段段（M3 出口达成+本批次执行中）。commit `T00`。

## T01 执行器接线（TDD）
tests/test_chat_refund_wiring.py（成功/失败/幂等三路 runtime 级+审计 4 行+trace 投影）→红；main.py 接线+trace 主 span+桩提示移除→绿。**仅 D1=A 时含 expected.json 8 条期望变更（变更前后 run_eval 双跑留证）**。commit `T01a/b`。

## T02 escalation_reason（TDD）
tests/test_escalation_reason.py（四类逐类+缺省+契约加字段）→红；router 映射函数+audit 组装+契约 §6 登记→绿。commit `T02a/b`。

## T03 kappa CI（TDD）
CI 算例断言→红；golden.py SE/CI→绿。commit `T03a/b`。

## T04 引用判定（TDD）
三态构造样本→红；golden.py citations 比对→绿。commit `T04a/b`。

## T05 既有回归+诚实矩阵
pytest 全量+gate 21+七验收+run_eval ×2 零回归；IMPLEMENTATION_STATUS F-07/FR-B05 行 chat 接线边界句据实更新。commit `T05`。

## T06 收尾
终态回归 ×2+RETURN（逐任务+偏差清单）；**停止，交审计**。commit `T06`。
