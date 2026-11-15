# 交接指令 — B M2 切片 6（对话真实化 FR-B03/04）

> 前置：B-S5 ✓ + **B-S7 ✓**（段1/段2 消费知识层）+ key 轨 T08 ✓。开新会话粘贴；审计用 审计指令-b-m6-dialogue.md。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§2/§6——judged span 加字段 segment 的演进规则）
4. 论证目录/docs/process/CHANGE-FIX-C1-CLOSE-v1.md（C2 报告字面量纪律）
5. 论证目录/docs/product/共享底座规格-v0.2.md 的 F-02/F-05 行 + docs/product/PRD-ServiceAgent-客服零售Agent平台-v0.2.md 的 FR-B03/04 行（唯一来源）
6. 论证目录/docs/plan/阈值基线表-v0.1.md（#9/#14 行——路由评测与 judge 口径）
7. 论证目录/docs/solutions/ 全部 10 篇
8. 论证目录/specs/b-m6-dialogue/ 四件：proposal → specs → design → tasks
9. 论证目录/demo/docs/adr/ADR-006-模型网关.md（真端点通道与遗留观察项：强档时延贴超时）

【任务】
执行 specs/b-m6-dialogue/tasks.md 的 T00–T09：FR-B03 三段式路由真实化（FAQ 直答/RAG 检索回答/任务型+低置信兜底；model 与 rule 双模）+ FR-B04 数字核验（合成订单服务+数值溯源 sources 扩展，模型生成数字禁止出现在答案）+ 安全层铁律保持规则实现（模型零参与，结构断言）+ 路由评测（#9 实测 ≥90%）+ gate 用例 20。行为以 specs.md S1–S6 为准，契约以 design.md 为准。

【完成的定义】
T09 出口：accept_dialogue.py 8/8 ×2 + gate.sh **20 项** ALL PASS（用例 20 经 T08 授权）+ pytest 全量 + 既有全验收零回归（离线模式铁律 9 标注保留）+ 路由评测 ≥90% 实测值 + RETURN.md + 每任务一 commit。

【自检方式】每任务验证命令自检；TDD 红绿证据入 RETURN；数字一致率 100% 与安全层模型零参与（结构断言）为硬验收。

【范围边界】安全层（escalation/block）模型零参与；四级铁律语义不变；不做状态机/退款执行（B-S8）/多轮/流式/新依赖。key 只走环境变量；报告叙事禁写占位串字面量（C2）。

【停止条件】①环境/依赖；②spec 歧义；③需改契约/阈值/期望；④修后仍 FAIL；⑤清单外依赖；⑥前置不满足（基线 gate 不 19 项/ADR-006 缺真端点节）。

【返回】demo/specs/b-m6-dialogue/RETURN.md（逐任务+红绿+accept ×2+路由评测报告+#9 实测值+偏差清单，没有写"无"）。完成即停。
```

## 用户操作清单
1. 确认 B-S7 已签收且无并发会话 → 开新会话粘贴 → 等 RETURN.md。
2. RETURN 回来 → 派审计（审计指令-b-m6-dialogue.md）→ 修复→复审（≤2 轮）→ 签字 → M2 出口确认（B-S5+S6+S7 三片齐）。
