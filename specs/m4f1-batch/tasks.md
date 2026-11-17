# Tasks — M4F1 批次

> 前置=M4 签收 ✓（tag m4-exit）+**key 注入核验 SET**（T00 第一关；无 key=停止条件交计划会话，不静默兜底）。授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1。

## T00 同步+key 核对
spec 四件+指令对入 demo；AGENTS 副本阶段段=M4F1 执行中；key 状态核对（SET/空，不打印值）——**NOT SET=停止条件⑥'**；前置核验（m4-exit tag/gate 24 基线绿/端口净态）。commit `T00`。

## T01 真模型边缘补跑（D1=A）
gen_ai_edge_cases.py --source model（双档/自校验/留痕）→替换 ai_edge_cases.json（旧集留 raw）→SIMLIB generator 更新→test_simlib 严格化→影子库就绪。无 key 中途失效=如实登记挂起交计划会话。commit `T01`。

## T02 文档数字对账（TDD）
前置=活文档过时数字清零（CONSTRAINTS:31 等）；tests/test_doc_numbers.py（5 真值推算/白名单对账/故意错→FAIL/改回→PASS）→红；check_doc_numbers.py+gate 用例 25+清单更新→绿；protected 重算。commit `T02a/b`。

## T03 学习曲线（TDD）
tests/test_learning_curve.py（6 周时间轴可复现/三列每点带 n+口径版本/修复点注入变化如实含下降周次/分母冻结条款）→红；learning_curve.py+周报消费节→绿。commit `T03a/b`。

## T04 代理指标（TDD）
tests/test_proxy.py（启发式判定/代理标注/口径文档）→红；base/eval/proxy.py+阈值表行→绿。commit `T04a/b`。

## T05 影子燃料刷新
新库 shadow_report 重跑+报告数据源清单节（双源预留如实）+accept_shadow 数值断言随库重算。commit `T05`。

## T06 收尾
文本同步（诚实矩阵/阈值表/总汇）+gate **25 项**终态回归 ×2+run_eval ×2+七验收+RETURN.md+**停止，交审计**（审计派发=用户亲自，M4 口径延续）。commit `T06`。
