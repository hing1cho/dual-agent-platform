# 交接指令 — B M1 切片 2（租户隔离真实化，F-01）

> 用法：用户开**全新会话**（执行 agent），把「执行指令」整段粘贴进去。**派发前置：G1 已签收（specs/gates-g1-g3/AUDIT.md + 用户签字）**——CONSTRAINTS §1：G1 未落地前本切片不得派发执行。审计用「审计指令」独立文件。
> 角色纪律（PLAYBOOK §5）：执行者无权改 spec/测试期望/阈值；审计者只读；merge 与签字权在用户。

---

## 执行指令（整段粘贴给执行 agent）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【第一步：必读，按序】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md（§4 粒度 §5 分工 §6 TDD）
3. 论证目录/CONSTRAINTS.md（强制层与反作弊）
4. 论证目录/docs/plan/横切技术契约-v0.1.md（§1 ID/§2 错误包络/§6 审计——本切片生效统一包络与 denied）
5. 论证目录/docs/process/CHANGE-PLAN-S2-ADJ-v1.md（denied 审计事件口径）
6. 论证目录/docs/product/共享底座规格-v0.2.md 的 F-01 行（验收口径唯一来源）
7. 论证目录/docs/solutions/ 全部 6 篇
8. 论证目录/specs/b-m2-tenant-isolation/ 四件：proposal.md → specs.md → design.md → tasks.md

【任务】
执行 specs/b-m2-tenant-isolation/tasks.md 的 T00–T14，把切片 1 的"租户作用域桩"替换为真实 F-01：身份库+登录登出+鉴权中间件+统一错误包络+RBAC 矩阵+数据访问层强制租户作用域+席位薄层+Agent service account 动作白名单+denied 审计+渗透套件+一条命令验收。契约以 design.md 为准，行为以 specs.md S1–S10 为准。种子主体与密码逐字照 design §2，不得改名改值。

【完成的定义】
tasks.md T14 出口：accept_tenant.py 8/8 + accept_skeleton.py 11/11（迁移后）+ pytest 全绿（含渗透套件）+ gate.sh 13 项 PASS（基线经 T13 授权更新）+ RETURN.md + T00–T14 每任务一 commit。

【自检方式】
每任务按 tasks.md 验证命令自检；T02/T03/T05/T06 先红后绿，红绿证据入 RETURN.md；渗透套件全绿是硬验收（越权 100% 拦截）。

【范围边界】
只做 T00–T14。不做审批流/用户管理 UI/生产加固/真模型/RAG/A 产品/任何顺手优化。判定四级顺序与场景包逻辑不触碰。零新增第三方依赖（全标准库）。

【停止条件（任一触发即停，写报告交回，不许即兴发挥）】
① Python<3.10 或依赖装不上；② spec/design 歧义或矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入清单外依赖；⑥ G1 未落地（specs/gates-g1-g3/RETURN-g1.md 缺失或 gate.sh 不绿）。
检查不许被削弱：既有测试迁移只增不减断言强度（specs.md S9）；删断言/放宽阈值/skip=事故，停下交回用户批准。

【返回格式】
demo/specs/b-m2-tenant-isolation/RETURN.md：每任务 {改动文件, 验证命令, 输出摘要, commit hash} + 红绿证据 + 两个验收脚本完整输出（各两次）+ 渗透套件输出 + 偏差清单（没有写"无"）。完成后停止，不做 G2/G3。
```

---

## 用户操作清单

1. 确认 G1 已签收 → 开新会话 → 粘贴「执行指令」→ 等 RETURN.md。
2. 带 RETURN 回计划会话：第一动作=提醒派审计（审计指令-b-m2-tenant-isolation.md）→ AUDIT.md → Critical/Important → 修复 → 复审指令 → **每切片最多 2 轮修复→复审**。
3. Critical=0 且 Important=0（或 Important 书面豁免记入 AUDIT.md）→ 你签字（merge/确认）→ 回计划会话。
4. 切片 2 签收后：计划会话派 G2/G3 第二轮（交接指令-gates-g1-g3.md 第二轮派发提示）。
5. 任何会话触发停止条件 → 交回计划会话裁决；争议以 spec 文本为唯一依据。
