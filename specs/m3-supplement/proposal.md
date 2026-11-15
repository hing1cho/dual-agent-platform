# Proposal — M3 补充任务包（C04 四项：D9 接线 + escalation_reason + kappa CI + 引用判定）

> 日期：2026-11-15 ｜ 状态：已批准（授权链=CHANGE-PLAN-M3-ADJ-v1 C04 处置表 + M3 SIGNOFF 裁定 1/2；前置=M3 签收 ✓）
> 角色：计划会话产出 spec，执行交独立 agent，审计交另一新上下文。**合并为一个执行会话**（四项同触 demo 排他窗口，分片出口判据独立）。

## 为什么是"补充任务包"而非切片

四项均为 M3 审计/对账登记的收口项（审计 A1①/A2/A3 + C04 表），体量小、互相独立、共享同一排他窗口与回归基线（M3 终态 380 passed/gate 21）。合并派发省两轮交接；**T1（D9 接线）含期望值变更，单独设决策点 D1**。

## T1 D9：退款执行器接线进 chat 判定路径（C04 行 2）

- 范围：`main.py` chat 判定链 resolved+intent=refund → `execute_refund` → 话术按结果分支（成功=原话术口径、失败=转人工核对话术+disputes）；`refund` 写 **trace 主 span**（verify_traces「主 span 投影==审计 step 序列」不变式）；移除桩话术"演示桩未接真实退款"提示。
- 审计事件：退款路径 4 条（received→judged→refund→metered/responded）、超限零 refund 事件、sla_breach 旁路——**契约 §6 两例外真实链路复核**（C04 硬要求③）。
- **决策点 D1（铁律 6/E8，须用户批准）**：`data/eval/expected.json` 8 条退款用例期望答案由桩话术改为执行结果话术（变更单授权=本 proposal D1；变更前后 run_eval 均须留证）。
- 不触碰：判定四级铁律/安全层/路由（B-S6 交付零改动，M3 审计已证 diff=空）。

## T2 escalation_reason 审计 detail 字段（C04 行 1）

- escalated 事件 detail 增 `escalation_reason` 字段（枚举：拦截词/超权限/低置信/客户主动；来源=判定四级链路既有上下文）；**契约 §6 加字段登记**（schema 演进只允许加字段，合规）；断言+测试；消费方=B-S11 看板（M4）。

## T3 kappa CI（C04 行 5，FR-B07"带 n 与 CI"）

- `base/eval/golden.py` kappa 输出增 95% CI（正态近似，n 与一致率同源；手写纯函数，不引依赖）；标注列空时 CI=挂起（与 kappa 同语义）；测试含已知算例。

## T4 引用判定机制（C04 行 6）

- golden 比对扩展：答案引用（citations）与黄金集标注比对机制（引用正确/缺失/多余三态），**标注列空=挂起**（同 #8 语义）；#10/#15 复冻依赖此机制。

## 范围外

- 仿真库/变更触发回归/周报导出（M4 强制消费项）；看板（B-S11）；端到端可替换时钟（A5 建议区，M4 口径候选）；sqlite3 adapter DeprecationWarning（A8，M4）。

## 出口判据（分片）

- **T1**：①chat 退款请求 runtime 实测走执行器（成功记账/失败 disputed/超限转人工三路话术与执行结果一致）；②退款路径审计 4 条+trace 投影对账 OK；③run_eval 60/60（新期望）×2；④契约两例外复核记录。
- **T2**：escalated 四类 reason 逐类实测入 detail；契约 §6 加字段登记；既有断言零削弱。
- **T3/T4**：算例测试绿；空标注挂起语义与 #8 一致；无新依赖。
- **通用**：pytest 全量+gate 21 项+七验收零回归 ×2；manifest/protected 重算随任务（授权=本 proposal+C04）；零 datetime.now 口径维持。

## 决策点

| ID | 问题 | 选项 | 推荐 | 用户拍板 |
|---|---|---|---|---|
| D1 | expected.json 8 条退款用例期望答案变更（桩话术→执行结果话术） | A) 批准（接线完整兑现"执行成功才可话术成功"） B) 不批准（T1 只接线执行器与审计事件、话术保留桩语义+明示提示，期望零改动） | **A**（B-S8 项 5 的本意；桩→真实的演示叙事核心） | **A（2026-11-15 用户 AskUserQuestion 拍板）**；**2026-11-16 C1 处置回写：授权文本"8 条"系计数遗漏，实测退款用例 9 条（c-edg-004 被漏计），范围经用户 2026-11-16 书面批准扩为 9 条——记录=specs/m3-supplement/AUDIT.md §13（审计 C1 处置路径 A5①）** |
