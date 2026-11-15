# 交接指令 — M3 补充任务包（C04 四项：D9 接线 + escalation_reason + kappa CI + 引用判定）

> 前置：M3 签收 ✓（tag m3-exit）+ **D1 用户拍板**（见 proposal 决策点；D1 未拍板不得派发）。开新会话粘贴；审计用 审计指令-m3-supplement.md。排他会话纪律生效。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（M3 补充任务包）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§3 时钟注入/§6 含 refund/sla_breach 两例外与加字段规则）
4. 论证目录/docs/process/CHANGE-PLAN-M3-ADJ-v1.md（C04 处置表=本批次授权链；D9 行含三条硬要求）
5. 论证目录/docs/product/共享底座规格-v0.2.md F-07 行 + PRD-B FR-B05/07 行（唯一来源）
6. 论证目录/docs/solutions/ 全部 12 篇
7. 论证目录/specs/m3-supplement/ 四件：proposal → specs → design → tasks
8. 论证目录/demo/specs/m3-batch-bs8s9/RETURN.md（M3 终态与 D9 申报原文）

【任务】
执行 specs/m3-supplement/tasks.md 的 T00–T06。**D1 已由用户拍板=A（批准 expected.json 8 条期望答案变更为执行结果话术，2026-11-15 AskUserQuestion）**；D1=A 时 T01 含 data/eval/expected.json 8 条期望变更（变更前后 run_eval 双跑留证）；D1=B 时 T01 话术保留桩语义+明示提示、期望零改动。

【完成的定义】
T06 出口：pytest 全量+gate.sh 21 项+七验收+run_eval 零回归 ×2+契约 §6 两例外真实链路复核记录（T1）+escalation_reason 契约加字段登记（T2）+kappa CI/引用判定算例绿（T3/T4）+RETURN.md+每任务一 commit（TDD a/b）。

【自检方式】每任务验证命令自检；退款路径审计 4 行/trace 投影对账（verify_traces）；escalated 四类 reason 逐类实测；kappa CI 算例；时钟注入 grep 口径维持。

【范围边界】判定四级铁律/安全层/路由零触碰（B-S6 交付）；仿真库/周报导出/看板/可替换时钟/sqlite adapter 不做（C04 范围外）；key 只走环境变量；报告叙事禁写占位串字面量。

【停止条件】①环境/依赖；②spec 歧义；③需改契约/阈值/期望（D1 授权范围外）；④修后仍 FAIL；⑤清单外依赖；⑥前置不满足。
```

## 用户操作清单

1. 拍板 proposal 决策点 D1（A/B），填入上方占位符
2. 开新执行会话粘贴本指令
3. RETURN 回计划会话核验 → 派审计（审计指令-m3-supplement.md）→ 签字
