# 交接指令 — M4 合并批次（B-S10 计费 + B-S11 看板 + B-S12 影子 + 底座 v1.0 冻结）

> 前置：M3 补充包签收 ✓ + ADR-05 lab 签收 ✓ + **D1–D4 已拍板（2026-11-17，用户回复"aaaa"→全 A，逐字留痕见 proposal 决策点表；D2=A 超出计划会话推荐属用户裁量）**。开新会话粘贴；审计用 审计指令-m4-batch.md。排他会话纪律生效。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（M4 合并批次）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【派发参数（用户已拍板 2026-11-16）】
- D1（AI 边缘场景生成）=**A**　D2（A5 可替换时钟）=**A**（M4 采纳重构，scope=design §9/tasks T11）　D3（A1 低置信口径）=**A**　D4（FR-B08 指标范围）=**A**
- D1=A 时需 MODEL_API_KEY（沿用 deepseek-chat/reasoner+转发器先例；key 只走环境变量）；D1=B/C 无 key 可全程。
- 前置：m3-supplement-signoff tag 在位+ADR-005 已冻结+gate 21 项基线绿。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§1 BE- 生效/§3 时钟注入/§6 加 step 规则）
4. 论证目录/docs/process/CHANGE-PLAN-M3-ADJ-v1.md（C04 处置表=M4 强制消费项）+ specs/m4-batch/proposal.md（C04 消费记录/断言影响面盘点）
5. 论证目录/docs/product/共享底座规格-v0.2.md（F-04/F-08/F-13 行）+ PRD-B FR-B08/09/10 行（唯一来源）
6. 论证目录/docs/plan/切片路线图-v0.1.md（B-S10/11/12 行）+ 验收剧本-v0.2.md（幕 9.5/9.6）
7. 论证目录/docs/solutions/ 全部 13 篇（0012 课一 checklist/0013 课二断言影响面）
8. 论证目录/specs/m4-batch/ 四件：proposal → specs → design → tasks
9. 论证目录/demo/specs/m3-supplement/RETURN.md + demo/specs/adr05-lab/ 对应件（上一批终态）

【任务】执行 specs/m4-batch/tasks.md 的 T00–T15（D 拍板值按 proposal 落点执行；D2=A 时钟任务=T11）。

【完成的定义】T15 出口：pytest 全量+gate **24 项**+七验收+run_eval 零回归 ×2+底座 v1.0 冻结记录+可计费对账误差 0+影子三断言+仿真库台账 ≥50+RETURN.md+每任务一 commit（TDD a/b）+契约 §6 shadow_promoted 加 step 登记。

【自检方式】每任务验证命令自检；24h 窗边界注入 now 实测；对账误差 0 复算；影子零计量/零发送断言；变更触发台账 FAIL→回归→PASS 循环实测；断言影响面（accept_skeleton 检查 5/8 等）逐处授权链留痕；时钟注入 grep 口径维持（新增计费/影子模块零 datetime.now）。

【范围边界】判定四级铁律/安全层/路由零触碰；B M3 标注批不做（#8/#10/#15 终值非本批次）；真实支付通道/Superset 部署/CSAT 采集（D4=B 才做）/跨境包不做；key 只走环境变量；报告叙事禁写占位串字面量；run_eval 主口径 60 条零改动。

【停止条件】①环境/依赖 ②spec 歧义 ③需改契约/阈值/期望（D 拍板范围外）④修后仍 FAIL ⑤清单外依赖 ⑥D1–D4 拍板值缺失 ⑦ADR-007 评估证据与预设裁决规则冲突（如 Superset 断网成本实测显著更优）→ 停交计划会话。
```

## 用户操作清单

1. 拍板 proposal 决策点 D1–D4，填入上方占位符
2. 开新执行会话粘贴本指令
3. RETURN 回计划会话核验 → 派审计（审计指令-m4-batch.md）→ 签收（M4 出口=底座 v1.0 冻结；tag m4-exit 随签收）
