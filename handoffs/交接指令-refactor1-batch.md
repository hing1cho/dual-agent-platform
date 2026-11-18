# 交接指令 — REF1 批次（冻结后一次重构：labels+靶子+拆分+消环+accept_lib）

> 前置：M4F1 签收 ✓ + **手术纪律生效**（每步全量绿再下一步，零回归破功即停机回滚该任务）。开新会话粘贴；审计用 审计指令-refactor1-batch.md。排他会话纪律生效。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（REF1 重构批次）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/docs/process/CHANGE-PLAN-REVIEW-2026-11-18-v1.md（D5/外部 P2=授权链）+ specs/refactor1-batch/proposal.md（断言影响面盘点）
3. 论证目录/specs/refactor1-batch/ 四件（specs S1–S6/design/tasks T00–T13）
4. 论证目录/docs/plan/横切技术契约-v0.1.md（§6 形状守恒/§9 git）
5. 论证目录/docs/solutions/ 全部（0005 全量回归纪律/0007 影响面判定式/0012/0013 课二）
6. 论证目录/demo/apps/service/main.py（1252 行现状）+ tests/（引用族）

【任务】执行 specs/refactor1-batch/tasks.md 的 T00–T13。**手术纪律：每步全量 pytest 绿再 commit；任何一步零回归破功=停机回滚该任务并登记，不跨任务带病推进。**

【完成的定义】T13 出口：labels 三类真值落库+验收判据（行数=三类计数）+badcase 闭环判据三缺一穷举+main.py ≤200 行全仓 files_over_400=0+base/ 零 apps import+11 accept 迁移断言守恒+gate 25+run_eval 零回归 ×2+十验收 rc=0+RETURN.md+**停止，交审计**。

【自检方式】每步全量 pytest；grep 判据（from apps.service in base/=0/files_over_400=0/datetime.now 四业务目录=0）；labels 行数=三类计数重放亲测；transition 三缺一穷举；迁移 diff 断言守恒抽查。

【范围边界】判定四级顺序/安全层/包判定语义零 diff（judge.py 本体零改动；router.py 允许位置移动禁语义改动，tasks 申报）；契约 §6 形状零改动；run_eval 主口径零改动；L-2 上浮/B-S14/OTLP 不做（v1.1/B-S14 变更单另立）；报告叙事禁写占位串字面量。

【停止条件】①某步零回归修复 2 次仍破功（停机回滚该步交计划会话）②spec 歧义 ③清单外依赖 ④拆分中发现行为不可逐位守恒（即存在隐藏耦合）→ 停交计划会话。
```

## 用户操作清单

1. 开新执行会话粘贴本指令
2. RETURN 回计划会话核验 → 派审计（审计指令-refactor1-batch.md，用户亲自）→ 签收
