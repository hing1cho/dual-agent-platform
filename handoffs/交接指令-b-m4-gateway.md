# 交接指令 — B M1 切片 4（模型网关真实化，F-02）

> 用法：用户开**全新会话**（执行 agent），把「执行指令」整段粘贴进去。**派发前置：B-S3 已签收（specs/b-m3-observability/SIGNOFF.md，gate.sh 16 项 PASS）**。审计用「审计指令」独立文件。
> 角色纪律（PLAYBOOK §5）：执行者无权改 spec/测试期望/阈值；审计者只读；merge 与签字权在用户。

---

## 执行指令（整段粘贴给执行 agent）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【第一步：必读，按序】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md（§4 粒度 §5 分工 §6 TDD）
3. 论证目录/CONSTRAINTS.md（强制层与反作弊）
4. 论证目录/docs/plan/横切技术契约-v0.1.md（§2 错误包络/§4 整数分/§5 密钥/§6 trace）
5. 论证目录/docs/process/CHANGE-PLAN-B3B4-ADJ-v1.md（C03 gate 扩展授权/C04 阈值表登记路径）
6. 论证目录/docs/product/共享底座规格-v0.2.md 的 F-02 行（验收口径唯一来源）
7. 论证目录/docs/plan/M0实验方案-v0.1.md §1 ADR-06 行 + §5 ADR 模板（裁决规则与落档格式）
8. 论证目录/docs/solutions/ 全部 6 篇
9. 论证目录/specs/b-m4-gateway/ 四件：proposal.md → specs.md → design.md → tasks.md

【任务】
执行 specs/b-m4-gateway/tasks.md 的 T00–T13，把 F-02 模型网关从规则替身桩真实化（Demo mock 口径）：ADR-006 实测落档 + mock OpenAI 兼容端点（零 key 零真实出站）+ tenant_config 两档租户级配置 + base/gateway/gateway.py（stand_in 委托零行为差异 / model 模式经 LiteLLM 生成答案）+ 降级链 fast→quality→stand_in（留痕不静默）+ 租户级限流 429 + 成本归因 calls.jsonl + cost_report.py（误差≤5% 实测）+ accept_gateway.py（8 项）+ gate.sh 用例 17（授权任务）+ 诚实矩阵。行为以 specs.md S1–S9 为准，契约以 design.md 为准。

【完成的定义】
tasks.md T13 出口：accept_gateway.py 8/8 + accept_observability.py 8/8 + accept_skeleton.py 11/11 + accept_tenant.py 8/8 + pytest 全绿 + gate.sh 17 项 PASS（用例 17 经 T12 授权新增）+ RETURN.md（含成本归因实测值）+ T00–T13 每任务一 commit。

【自检方式】
每任务按 tasks.md 验证命令自检；T02/T03/T05/T06 先红后绿，红绿证据入 RETURN.md；判定铁律不变是硬验收（model 模式下 block 命中仍 escalated、不调模型）。

【范围边界】
只做 T00–T13。判定逻辑零改动（四级铁律 escalation→block→intent→fallback 仍由规则 judge 承担，judge 零触碰）；不做真模型/key 实测/路由阈值冻结（阈值表 #6 仍待 key）/配置端点/计费改动/A 产品/任何顺手优化。**不得修改阈值基线表（实测值只入 RETURN，C04）。**依赖只允许新增 litellm 及其传递依赖。
检查不许被削弱：依赖锁定/网络白名单/基线更新仅限 T12 授权任务；删断言/放宽阈值/skip=事故，停下交回用户批准。

【停止条件（任一触发即停，写报告交回，不许即兴发挥）】
① Python<3.10 / litellm 装不上或与运行环境不兼容；② spec/design 歧义或矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入 litellm 之外的新依赖；⑥ 派发前置不满足（B-S3 未签收或基线 gate.sh 不 16 项全 PASS）。
litellm 不可用时不得自换 One-API 或自研第二网关——ADR 裁决权在计划会话，交回。

【返回格式】
demo/specs/b-m4-gateway/RETURN.md：每任务 {改动文件, 验证命令, 输出摘要, commit hash} + 红绿证据 + accept_gateway 完整输出（两次）+ 成本归因实测值 + ADR-006 摘要 + 偏差清单（没有写"无"）。完成后停止。
```

---

## 用户操作清单

1. 确认 B-S3 已签收 → 开新会话 → 粘贴「执行指令」→ 等 RETURN.md。
2. 带 RETURN 回计划会话：第一动作=提醒派审计（审计指令-b-m4-gateway.md）→ AUDIT.md → Critical/Important → 修复 → 复审 → **最多 2 轮修复→复审**。
3. Critical=0 且 Important=0（或 Important 书面豁免记入 AUDIT.md）→ 你签字（merge/确认）→ 回计划会话。
4. 切片 4 签收后：计划会话登记阈值表 #12 实测值（C04，走变更单）→ M1 出口达成 → 下一批次进关键路径 B-S5 知识管道（届时另出 spec）。
5. 任何会话触发停止条件 → 交回计划会话裁决；争议以 spec 文本为唯一依据。
