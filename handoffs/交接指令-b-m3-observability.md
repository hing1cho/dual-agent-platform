# 交接指令 — B M1 切片 3（可观测真实化，F-06 薄层 trace）

> 用法：用户开**全新会话**（执行 agent），把「执行指令」整段粘贴进去。**派发前置：切片 2 已签收 + G1–G3 已签收 + CHANGE-PLAN-B3B4-ADJ-v1 已批准**（均已满足）。审计用「审计指令」独立文件。
> 角色纪律（PLAYBOOK §5）：执行者无权改 spec/测试期望/阈值；审计者只读；merge 与签字权在用户。

---

## 执行指令（整段粘贴给执行 agent）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【第一步：必读，按序】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md（§4 粒度 §5 分工 §6 TDD）
3. 论证目录/CONSTRAINTS.md（强制层与反作弊）
4. 论证目录/docs/plan/横切技术契约-v0.1.md（§2 错误包络/§6 审计与 trace——本切片落地 trace 机制）
5. 论证目录/docs/process/CHANGE-PLAN-B3B4-ADJ-v1.md（C01 Langfuse 改判/C02 trace 登记/C03 gate 扩展授权——本切片口径）
6. 论证目录/docs/product/共享底座规格-v0.2.md 的 F-06 行（验收口径唯一来源）
7. 论证目录/docs/solutions/ 全部 6 篇
8. 论证目录/specs/b-m3-observability/ 四件：proposal.md → specs.md → design.md → tasks.md

【任务】
执行 specs/b-m3-observability/tasks.md 的 T00–T10，把 F-06 的"请求号全链路"从审计 3 行不变式升级为 trace span 串联真实化：base/audit/trace.py + logs/trace.jsonl（契约 §6 C02 形状逐字）+ judge 判定依据暴露（只加 hits 字段，判定逻辑零改动）+ main.py 埋点 + trace 查询端点 + verify_traces.py 对账（含篡改反向红）+ accept_observability.py（8 项）+ gate.sh 用例 16（授权任务）+ 诚实矩阵。行为以 specs.md S1–S8 为准，契约以 design.md 为准。trace 行/span 形状逐字照 CHANGE-PLAN-B3B4-ADJ-v1 C02，不得自创第二套。

【完成的定义】
tasks.md T10 出口：accept_observability.py 8/8 + accept_skeleton.py 11/11 + accept_tenant.py 8/8 + pytest 全绿 + gate.sh 16 项 PASS（用例 16 经 T09 授权新增）+ RETURN.md + T00–T10 每任务一 commit。

【自检方式】
每任务按 tasks.md 验证命令自检；T01/T02/T04 先红后绿，红绿证据入 RETURN.md；verify_traces 篡改反向红是硬验收。

【范围边界】
只做 T00–T10。不引入 Langfuse（C01 已改判生产参考）、不做哈希链/告警/可视化 UI/配置端点/F-02 网关本体/A 产品/任何顺手优化。judge 判定逻辑零改动（只允许加 hits 返回字段）。零新增第三方依赖。

【停止条件（任一触发即停，写报告交回，不许即兴发挥）】
① Python<3.10 或依赖装不上；② spec/design 歧义或矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入清单外依赖；⑥ 派发前置不满足（基线 gate.sh 不 15 项全 PASS 等）。
检查不许被削弱：既有测试/审计不变式零改动（specs.md S7 只增不减）；删断言/放宽阈值/skip=事故，停下交回用户批准。

【返回格式】
demo/specs/b-m3-observability/RETURN.md：每任务 {改动文件, 验证命令, 输出摘要, commit hash} + 红绿证据 + accept_observability 完整输出（两次）+ 篡改反向红输出 + 偏差清单（没有写"无"）。完成后停止，不做 B-S4。
```

---

## 用户操作清单

1. 开新会话 → 粘贴「执行指令」→ 等 RETURN.md。
2. 带 RETURN 回计划会话：第一动作=提醒派审计（审计指令-b-m3-observability.md）→ AUDIT.md → Critical/Important → 修复 → 复审 → **最多 2 轮修复→复审**。
3. Critical=0 且 Important=0（或 Important 书面豁免记入 AUDIT.md）→ 你签字（merge/确认）→ 回计划会话。
4. 切片 3 签收后：计划会话放行 B-S4（交接指令-b-m4-gateway.md）。
5. 任何会话触发停止条件 → 交回计划会话裁决；争议以 spec 文本为唯一依据。
