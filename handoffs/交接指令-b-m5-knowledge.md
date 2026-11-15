# 交接指令 — B M2 切片 5（知识管道，F-03 + F-05 最小集）

> 用法：用户开**全新会话**（执行 agent），把「执行指令」整段粘贴进去。**派发前置：B-S4 已签收 ✓ + M0 实验批次已签收（ADR-004 冻结）**——M0 未签收不得派发。审计用「审计指令」独立文件。

---

## 执行指令（整段粘贴给执行 agent）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【第一步：必读，按序】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md（§4 粒度 §5 分工 §6 TDD）
3. 论证目录/CONSTRAINTS.md（强制层与反作弊）
4. 论证目录/docs/plan/横切技术契约-v0.1.md（§1 KB-ID/§2 错误包络/§6 审计不变式）
5. 论证目录/docs/process/CHANGE-PLAN-B5-ADJ-v1.md（C01 F-05 改判/C02 RBAC 加行/C03 gate+单源化/C04 KB-ID/C05 ADR-004 槽位）
6. 论证目录/docs/process/CHANGE-FIX-C1-CLOSE-v1.md（C2 常设规则：报告叙事禁写占位串字面量/交付树终态取证）
7. 论证目录/docs/product/共享底座规格-v0.2.md 的 F-03/F-05 行（验收口径唯一来源）
8. 论证目录/docs/plan/合成数据与评测规划-v0.1.md（§1 生成器架构/§2 数据规模/§3 对抗样本）
9. 论证目录/demo/docs/adr/ADR-004-检索栈.md（M0 冻结结论——检索槽位唯一依据）
10. 论证目录/docs/solutions/ 全部 8 篇
11. 论证目录/specs/b-m5-knowledge/ 四件：proposal.md → specs.md → design.md → tasks.md

【任务】
执行 specs/b-m5-knowledge/tasks.md 的 T00–T14：F-03 知识管道真实化（pack 驱动生成器 20/50 + 版本链/发布态/分块/FTS 检索/权限谓词进检索/CSV 导入）+ F-05 最小集（数值溯源校验/PII 自研薄层脱敏/注入标记与引用隔离/对抗回归）+ RBAC 加行 + allowlist 单源化 + gate 用例 18。行为以 specs.md S1–S10 为准，契约以 design.md 为准。T00 首要动作：把 M0 ADR-004 冻结结论填入检索槽位 RETRIEVAL_IMPL（design §5），实现不得偏离该结论。

【完成的定义】
tasks.md T14 出口：accept_knowledge.py 8/8 + 既有四验收脚本全绿（迁移后）+ pytest 全量 + gate.sh 18 项 PASS（用例 18 经 T13 授权新增）+ gen_data 两次 diff=0 + RETURN.md + 每任务一 commit（TDD 红绿拆分）。

【自检方式】
每任务按 tasks.md 验证命令自检；TDD 任务先红后绿证据入 RETURN.md；废止零召回/未发布不可见为行为级硬验收；数值溯源校验零误伤（既有全部测试零失败）。

【范围边界】
judge/四级铁律/场景包零触碰；不接对话回答（B-S6）；知识端点不写审计常规行；不做 UI；Presidio/LLM Guard/RAGFlow 不引入；报告叙事禁写占位串字面量。检查不许被削弱：既有断言迁移只增不减（T01/T07 授权件除外，均须 spec 明示）。

【停止条件（任一触发即停，交回计划会话）】
① 环境/依赖装不上；② spec/design 歧义或矛盾；③ 需改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入白名单外依赖（仅 ADR-004 结论内 jieba/embedding 系例外）；⑥ 前置不满足（M0 未签收/ADR-004 缺失/基线 gate 不 17 项 PASS）。

【返回格式】
demo/specs/b-m5-knowledge/RETURN.md：逐任务证据 + 红绿证据 + accept_knowledge 完整输出 ×2 + RETRIEVAL_IMPL 实现说明 + 偏差清单（没有写"无"）。完成后停止。
```

---

## 用户操作清单

1. 确认 M0 已签收 → 开新会话 → 粘贴「执行指令」→ 等 RETURN.md。
2. 带 RETURN 回计划会话：第一动作=提醒派审计 → AUDIT.md → 修复→复审（最多 2 轮）→ 你签字。
3. 签收后：计划会话登记阈值（#2/#6/#10/#11 若 M0 未全登）+ 复利笔记 0009 → 下一关键路径 B-S6 对话真实化 spec。
4. 任何停止条件 → 交回计划会话裁决；争议以 spec 文本为唯一依据。
