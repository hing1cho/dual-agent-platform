# 交接指令 — B M1 切片 1（行走骨架）

> 用法：用户开一个**全新会话**（执行 agent），把下面「执行指令」整段粘贴进去。执行完成后再开一个新会话粘贴「审计指令」。两个会话都不需要本对话的任何上下文——交接包自包含。
> 角色纪律（PLAYBOOK §5）：执行者无权改 spec/测试期望/阈值；审计者只读；merge 与签字权在用户。

---

## 执行指令（整段粘贴给执行 agent）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【第一步：必读，按序】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md（流程，重点 §4 粒度 §5 分工 §6 TDD）
3. 论证目录/CONSTRAINTS.md（强制层与反作弊铁律）
4. 论证目录/docs/solutions/ 全部 4 篇（踩坑笔记，尤其 0003 判定顺序）
5. 论证目录/specs/b-m1-skeleton/ 四件：proposal.md → specs.md → design.md → tasks.md

【任务】
执行 specs/b-m1-skeleton/tasks.md 的 T00–T12，在论证目录/demo/ 建仓并交付 B 主链路行走骨架（全桩）。契约以 design.md 为准，行为以 specs.md 的 WHEN-THEN 为准。任务内所有相对路径一律相对仓库根（论证目录/demo），服务/脚本/测试从仓库根启动；种子数据、审计日志字段、验收脚本执行规则在 design.md 中逐字定义，不得自行变更。

【完成的定义】
tasks.md T12 出口：pytest 全绿 + scripts/accept_skeleton.py 全 PASS + IMPLEMENTATION_STATUS.md 与实况一致 + RETURN.md 证据报告 + T00–T12 每任务一 commit。

【自检方式】
每任务按 tasks.md 的验证命令自检；T05/T06 必须先看到测试失败再实现（红绿证据写进 RETURN.md）；最终全量回归 + 验收脚本。

【范围边界】
只做 T00–T12。不做真实租户隔离/真模型/RAG/外部组件/A 产品/任何顺手优化。依赖只允许 fastapi/uvicorn/pytest。

【停止条件（任一触发即停，写报告交回，不许即兴发挥）】
① Python<3.10 或依赖装不上；② spec/design 歧义或矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入清单外依赖。
检查不许被削弱：删断言/放宽阈值/skip 测试/改期望值=事故，必须停下交回用户批准。

【返回格式】
仓库/specs/b-m1-skeleton/RETURN.md（即 demo/specs/b-m1-skeleton/RETURN.md，与 tasks.md T12 一致）：每任务 {task_id, 改动文件, 验证命令, 输出摘要, commit hash} + T05/T06 红绿证据 + T11 验收脚本完整输出 + 偏差清单（没有写"无"）。完成后停止，不做切片 2。
```

---

## 审计指令（已拆为独立文件，2026-11-14）

**唯一来源 = 论证目录/handoffs/审计指令-b-m1-skeleton.md**（含防过度审计/防兜圈子机制：范围白名单、发现三要素、分级绑定处置、Minor 不修、复审只核验上轮问题、每切片最多 2 轮修复→复审）。执行完成后开新会话，粘贴该文件中的「审计指令」段。旧嵌入版废止，勿用。

---

## 用户操作清单

1. 开新会话 → 粘贴「执行指令」→ 等 RETURN.md。
2. **带 RETURN.md 回计划会话时，计划会话第一动作=提醒派审计**。开新会话 → 粘贴 审计指令-b-m1-skeleton.md 的「审计指令」→ 等 AUDIT.md。无 AUDIT.md 不进入签字。
3. Critical/Important → 把清单交回执行会话修复（修实现，不改检查）→ 新会话粘贴「复审指令」（只核验上轮问题+全量回归）。**每切片最多 2 轮修复→复审**，超限交计划会话给用户具体选项，不许第 3 轮自发循环。Minor/建议区本切片一律不修。
4. **Critical=0 且 Important=0**（或 Important 经用户书面豁免并记入 AUDIT.md）→ 你签字（merge/确认），回到计划会话（本会话）说"切片 1 已签收"→ 我出切片 2 spec（租户隔离，F-01 真实化）。
5. 任何会话触发停止条件 → 交回本会话裁决，不许执行 agent 自行改 spec；争议以 spec 文本为唯一依据，spec 歧义问用户。