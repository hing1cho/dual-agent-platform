# 交接指令 — M3 批次（B-S8 状态机 + B-S9 评测机制，合并批次）

> 前置：B-S6 签收 ✓（M2 出口）。开新会话粘贴；审计用 审计指令-m3-batch.md。排他会话纪律生效。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（M3 合并批次：B-S8 办结状态机 + B-S9 评测机制）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§1/§2/§3 时钟注入铁律/§6——refund/sla_breach 新 step 形状登记）
4. 论证目录/docs/process/CHANGE-PLAN-M2-B6-ADJ-v1.md（C4：本批次 T00 执行 helpers.post 超时 5s→12s，已授权）
5. 论证目录/docs/product/共享底座规格-v0.2.md 的 F-04/F-07 行 + PRD-B FR-B05/06/07 行（唯一来源）
6. 论证目录/docs/plan/合成数据与评测规划-v0.1.md（§3 边界样本/§5 标注协议/§7 badcase）
7. 论证目录/docs/solutions/ 全部 **11** 篇（2026-11-15 勘误 CHANGE-PLAN-M3-ADJ-v1 C03；原写 10 篇漏 0011 口径裁定通道）
8. 论证目录/specs/m3-batch-bs8s9/ 四件：proposal → specs → design → tasks

【任务】
执行 specs/m3-batch-bs8s9/tasks.md 的 T00–T12：B-S8（售后状态机 reducer/24h 重开回滚/自动退款执行器五路/审批分离/交接与 SLA——时钟注入铁律全程）+ B-S9（黄金集消费机制 kappa 挂起/Badcase 闭环含 c-blk-005）。行为以 specs.md 为准，契约以 design.md 为准；T00 先落 D5 超时修复（已授权 C4）。

【完成的定义】
T12 出口：accept_closure.py 8/8 ×2 + gate.sh **21 项** ALL PASS（用例 21 经 T11 授权）+ pytest 全量 + 六验收零回归 + #8 kappa 挂起如实声明 + RETURN.md + 每任务一 commit（TDD a/b）。

【自检方式】每任务验证命令自检；时钟注入（业务代码零 datetime.now grep 断言）；重开回滚计数误差 0；审批分离全拦截；执行器五路。

【范围边界】判定四级铁律/安全层零触碰（B-S6 交付）；黄金集标注列空=kappa 挂起（不造假）；不做看板/影子/多轮/流式/新依赖；key 只走环境变量；报告叙事禁写占位串字面量（C2）。

【停止条件】①环境/依赖；②spec 歧义；③需改契约/阈值/期望；④修后仍 FAIL；⑤清单外依赖；⑥前置不满足。

【返回】demo/specs/m3-batch-bs8s9/RETURN.md（逐任务+红绿+accept ×2+偏差清单，没有写"无"）。完成即停。
```

## 用户操作清单
1. 确认 B-S6 已签收（M2 出口）且无并发会话 → 开新会话粘贴 → 等 RETURN。
2. RETURN → 派审计（审计指令-m3-batch.md）→ 修复→复审（≤2 轮）→ 签字 → M3 出口 → 计划会话出 M4 批次（B-S10/11/12）。
