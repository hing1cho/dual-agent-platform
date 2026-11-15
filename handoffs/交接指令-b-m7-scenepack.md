# 交接指令 — B M2 切片 7（场景包机制 F-13）

> 前置：B-S5 已签收 ✓。开新会话粘贴；审计用 审计指令-b-m7-scenepack.md。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md（§4/§5/§6）、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§1/§2/§6）、docs/process/CHANGE-PLAN-B5-ADJ-v1.md（C02 RBAC 先例）、CHANGE-FIX-C1-CLOSE-v1.md（C2 报告字面量纪律）
4. 论证目录/docs/product/共享底座规格-v0.2.md 的 F-13 行（唯一来源）
5. 论证目录/docs/solutions/ 全部 10 篇
6. 论证目录/specs/b-m7-scenepack/ 四件：proposal → specs → design → tasks

【任务】
执行 specs/b-m7-scenepack/tasks.md 的 T00–T08：F-13 场景包机制真实化（schema v1 校验器/loader platform 校验 E6/租户 pack_id 选择/retail 包迁移 v1.1.0/F-13 验收题=新增 digital3c 包且控制面哈希不变/扩展点占位）。行为以 specs.md S1–S8 为准，契约以 design.md 为准。

【完成的定义】
T08 出口：accept_scenepack.py 8/8 ×2 + gate.sh **19 项** ALL PASS（用例 19 经 T07 授权）+ pytest 全量 + 既有全验收零回归 + RETURN.md + 每任务一 commit。

【自检方式】每任务验证命令自检；TDD 红绿证据入 RETURN；F-13 验收题核心=复制新包后控制面哈希不变且功能可跑（正向+反向）。

【范围边界】判定逻辑零改动（四级铁律/意图匹配机制不触碰）；不做 A 侧包/跨境包/热更新/UI/扩展点实现。报告叙事禁写占位串字面量（C2）。

【停止条件】①环境/依赖；②spec 歧义；③需改契约/期望；④修后仍 FAIL；⑤清单外依赖；⑥前置不满足（基线 gate 不 18 项）。

【返回】demo/specs/b-m7-scenepack/RETURN.md（逐任务+红绿+accept ×2+偏差清单，没有写"无"）。完成即停。
```

## 用户操作清单
1. 开新会话粘贴（确认无并发会话占用 demo）→ 等 RETURN.md。
2. RETURN 回来 → 派审计（审计指令-b-m7-scenepack.md）→ 修复→复审（≤2 轮）→ 签字。
3. 签收后计划会话起草 B-S6 收尾登记 → B-S6 派发（M2 出口最后一片）。
