# 交接指令 — A M1 切片（FactoryAgent 骨架+行业权限）

> 前置：REF1 签收 ✓（tag ref1-signoff）+底座 v1.0 ✓。开新会话粘贴；审计用 审计指令-a-m1-skeleton.md。排他会话纪律生效。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（A M1 切片：FactoryAgent 骨架+行业权限）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§6 形状守恒/§9）
4. 论证目录/docs/product/PRD-FactoryAgent-工业知识Agent平台-v0.2.md FR-A01 行+底座规格 F-01 行（唯一来源）
5. 论证目录/docs/plan/底座v1.0冻结记录.md（A 侧消费授权）+ specs/refactor1-batch/SIGNOFF.md（拆分后结构）
6. 论证目录/specs/a-m1-skeleton/ 四件（proposal 断言影响面盘点/specs S1–S5/design/tasks T00–T06）
7. 论证目录/docs/solutions/ 全部（0001 场景包不混装/0005/0009/0012/0013）
8. 论证目录/demo/apps/service/routers/（REF1 拆分后体系=挂载模板）+ demo/apps/service/packs/（pack 形态）+ demo/base/tenants/rbac.py（矩阵现状）

【任务】执行 specs/a-m1-skeleton/tasks.md 的 T00–T06（TDD a/b；每任务一 commit）。

【关键边界】
- **判定四级顺序语义同构但独立实现**（apps/factory 内 pack 驱动轻判定，不 import apps.service——环禁令 T04 已立 base/ 零 apps import 同款方向）；**判定主干 apps/service/judge.py 零 diff**。
- **A chat-lite 零计量**（骨架期不接 F-08，A M4 接入）；审计/trace 形状与 B 同构。
- 单服务双域：factory 路由挂既有 app（/factory/api 前缀），**不新建 uvicorn 入口不占新端口**（0009 教训）。
- platform=factory（E6 校验）；schema v1 全槽位；synthetic=1。
- B 侧三角色矩阵/既有测试/run_eval 主口径 **零改动**。

【完成的定义】T06 出口：跨租户 0 泄漏（A↔B 互访全组合 404 逐字节）+行业权限矩阵穷举+四级同构测试证明+审计/trace 白嫖接线+gate 25 零回归 ×2+run_eval 60/60+十一验收 rc=0+RETURN.md+**停止，交审计**（用户亲自派发）。

【自检方式】每步全量 pytest；跨租户反题亲测；矩阵穷举；grep 判据（apps/factory 零 datetime.now/judge.py 零 diff/零 apps.service import）。

【范围边界】知识管道/解析/CPQ/成本引擎/设备工单/报价小组/ROI 不做（A M2–M4）；混合检索不做；B 侧零改动；阈值表不改；报告叙事禁写占位串字面量。

【停止条件】①spec 歧义 ②修后仍 FAIL ③清单外依赖 ④发现 B 侧行为被 A 改动影响（隔离破坏=立即停机）。
```

## 用户操作清单

1. 开新执行会话粘贴本指令
2. RETURN 回计划会话核验 → 派审计（审计指令-a-m1-skeleton.md，用户亲自）→ 签收
