# 交接指令 — 门禁批次 G1–G3（specs/gates-g1-g3/）

> 用法：用户开**全新会话**（执行 agent），把「执行指令」整段粘贴进去。G1 完成后再派切片 2（交接指令-b-m2-tenant-isolation.md）；切片 2 签收后回本文件派 T-G2/T-G3。审计用「审计指令」独立文件。
> 角色纪律（PLAYBOOK §5）：执行者无权改 spec/测试期望/阈值；审计者只读；merge 与签字权在用户。

---

## 执行指令（整段粘贴给执行 agent；先派 G1 部分）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【第一步：必读，按序】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/CONSTRAINTS.md（重点 §1 强制层与 G1–G3 待落地清单、§3 反作弊）
3. 论证目录/docs/process/G1-gate用例清单.md（13 条用例，逐条实现逐条反向验证）
4. 论证目录/docs/process/CHANGE-PLAN-S2-ADJ-v1.md（C01 铁律 1 扩展、用例 13 批复）
5. 论证目录/docs/solutions/ 全部 6 篇（尤其 0005：列表型交付物逐行、红转绿全量回归）
6. 论证目录/specs/gates-g1-g3/ 四件：proposal.md → specs.md → design.md → tasks.md

【任务（本轮只做 G1）】
执行 specs/gates-g1-g3/tasks.md 的 T-G0 与 T-G1-1..T-G1-10，在论证目录/demo/ 仓库内落地统一门禁 gate.sh（13 项用例）+ CI workflow + pre-commit hook + 控制面/防削弱基线 + 消费者契约最小形态。契约以 design.md 为准，行为以 specs.md S1–S4 为准。每条检查必须"故意喂坏样本能红"（negative_checks.sh），只验证 pass 不验证 fail 的门禁不是门禁。

【完成的定义】
tasks.md T-G1-10 出口：gate.sh 13 项全 PASS（exit 0）+ 反向验证 12 条 FAIL 捕获记录（用例 11 结构检查 N/A）+ demo/specs/gates-g1-g3/RETURN-g1.md + TG0–TG1-10 每任务一 commit。git status 干净（坏样本全部还原）。

【自检方式】
每任务按 tasks.md 验证命令自检；反向验证输出逐条进 RETURN-g1.md；最后全量 gate.sh。

【范围边界】
只做 T-G0 与 T-G1-*。T-G2-*/T-G3-* 属下一轮派发（切片 2 签收后），本轮禁止做。零新增第三方依赖；不做切片 2 的身份模型；不动 spike-m0；既有检查语义只增不减。

【停止条件（任一触发即停，写报告交回，不许即兴发挥）】
① Python<3.10 或依赖装不上；② spec/design 歧义或矛盾；③ 需要改契约/阈值/检查期望才能继续；④ 反向验证喂坏样本后对应检查不红；⑤ 必须引入清单外依赖。
检查不许被削弱：删断言/放宽阈值/skip=事故，停下交回用户批准。

【返回格式】
demo/specs/gates-g1-g3/RETURN-g1.md：每任务 {改动文件, 验证命令, 输出摘要, commit hash} + 反向验证 13 条输出 + gate.sh 完整输出 + 偏差清单（没有写"无"）。完成后停止，不做切片 2 也不做 G2/G3。
```

---

## 第二轮派发提示（切片 2 签收后，用户回本会话取用）

同一份执行指令，仅替换【任务】段为：「执行 specs/gates-g1-g3/tasks.md 的 T-G2-0..T-G2-4 与 T-G3-0..T-G3-4；前置确认见各 T-x-0；RETURN 写 demo/specs/gates-g1-g3/RETURN-g2g3.md」。必读清单追加 specs/b-m2-tenant-isolation/design.md（G2 期望快照依赖切片 2 鉴权契约）。

---

## 用户操作清单

1. 开新会话 → 粘贴上方「执行指令」（G1 轮）→ 等 RETURN-g1.md。
2. 带 RETURN 回计划会话：第一动作=提醒派审计（审计指令-gates-g1-g3.md，仅审 G1 范围）→ AUDIT.md → Critical=0 且 Important=0 → 你签字。
3. G1 签收后才可派发切片 2 执行（交接指令-b-m2-tenant-isolation.md）——CONSTRAINTS §1 铁则。
4. 切片 2 签收后回本会话取第二轮派发提示（G2/G3）→ 执行 → 审计（同一审计指令文件，范围=验收时点已完成的 T-G2/T-G3 部分）。
5. 任何会话触发停止条件 → 交回计划会话裁决；争议以 spec 文本为唯一依据。
