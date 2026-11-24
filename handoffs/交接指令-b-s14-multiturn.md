# 交接指令 — B-S14 切片（短期多轮上下文 L1）

> 前置：REF1 签收 ✓（routers/chat.py 终态）+key 在位（真模型轨验收，钥匙串直取）。开新会话粘贴；审计用 审计指令-b-s14-multiturn.md。排他会话纪律生效。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（B-S14 切片：短期多轮上下文 L1）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/docs/process/CHANGE-PLAN-B14-L1-v1.md（立项裁定+七护栏引用 ③）
3. 论证目录/specs/b-s14-multiturn/ 四件（proposal 断言影响面盘点/specs S1–S5/design/tasks T00–T06）
4. 论证目录/docs/plan/横切技术契约-v0.1.md（§6 加字段规则/§3 时钟）
5. 论证目录/docs/solutions/ 全部（0007/0012/0013 课二）
6. 论证目录/demo/apps/service/routers/chat.py+chat_segments.py（T10 终态结构）+ base/eval/proxy.py（#17 同族纯函数先例）+ scripts/gen_ai_edge_cases.py（--source 双路先例）
7. 论证目录/demo/specs/refactor1-batch/RETURN.md（拆分后终态）

【任务】执行 specs/b-s14-multiturn/tasks.md 的 T00–T06。**护栏 3 铁律：route/judge/safety 签名与语义零改动——记忆只参与已 resolved 后的答复生成；判定只看当前 text；安全层 escalation/block 路径与 L0 基线逐位一致（回归判据）**。

【完成的定义】T06 出口：助手回复落库（四结局全落）+窗口装配器（跨会话=0 可测/预算/确定性）+多轮接线（mode 门控）+对照题集 ≥15 条自校验+真模型轨省略实体命中+#16 首值 provisional 登记（n=题数）+trace context_turns+gate 25 终态回归 ×2+run_eval 零回归 ×2+十一验收+RETURN.md+**停止，交审计**。

【自检方式】L0 逐位一致（rule_stand_in 全量零回归）；跨会话隔离反题亲测；context_turns 与窗口输出一致性亲点；key 不打印不落盘；datetime grep 维持。

【范围边界】判定四级顺序/安全层/包判定语义零 diff；route/judge 签名零改动；L2/流式/摘要模型化/CSAT 不做；阈值表 #16 只登记首值不改行结构；run_eval 主口径 60 条零改动；报告叙事禁写占位串字面量。

【停止条件】①key 失效/402（真模型轨停，机制轨可继续，如实登记）②spec 歧义 ③修后仍 FAIL ④清单外依赖 ⑤安全层路径与 L0 不一致（护栏 3 破坏=立即停机）。
```

## 用户操作清单

1. 开新执行会话粘贴本指令
2. RETURN 回计划会话核验 → 派审计（审计指令-b-s14-multiturn.md，用户亲自）→ 签收
