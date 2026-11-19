# Proposal — A M1 切片：FactoryAgent 骨架+行业权限（A-S1，引用底座@v1.0）

> 日期：2026-11-19 ｜ 状态：spec 起草完成；派发前置齐备（REF1 签收 ✓=底座 v1.0+重构后干净地基）
> 授权链：路线图 A-S1 行（M1：引用底座@v1.0，跨租户 0 泄漏+行业权限矩阵）+PRD-A FR-A01（多租户与组织权限：知识工程师/审批人两行业角色权限矩阵）+FR-A07（可观测与审计：引用 F-02/06）+底座 v1.0 冻结记录（A 侧消费授权）+**排期原则（2026-11-18 用户拍板）：演示优先=顺序重排非范围裁剪，全流程不变**。

## 为什么是最快出演示的第一拍

底座 v1.0 已含 F-01 多租户/F-02 网关/F-06 审计 trace 的**全部实现**（B 侧 M1–M4 踩坑固化）——A M1 是纯消费切片：apps/factory 脚手架接线底座+A 域种子+行业角色矩阵+config-only 薄场景包（A-S0 spike 形态按 schema v1 正式化）。B-S1 用了 12 任务，A M1 因白嫖压到 ~8 任务。

## 范围

1. **apps/factory 脚手架**：FastAPI app（factory）复用 base@v1.0——auth（login/logout，复用 base.tenants 全套）/health/widget（A 侧）/机加工 chat-lite（**规则替身**：A 包 intents→config 回答或 escalated，非模型判定铁律 9）；审计/trace/计量白嫖 base.audit+base.billing（步序不变式同 B）。
2. **行业角色权限矩阵**（FR-A01）：base/tenants/rbac.py 增两角色 `knowledge_engineer`（知识工程师：knowledge:manage/search/chat:send/dashboard:view）/`approver`（审批人：dashboard:view/chat:send/admin:approve 之外报价审批预留=A M4 接入）；**B 侧三角色零改动**（加行不改行）；test_rbac 矩阵扩展（A 角色穷举）。
3. **A 域种子+租户**：factory_demo 租户（platform.db 增 factory 用户：知识工程师/审批人）+机加工域最小种子（零件/工序 config 数据随包 data 槽）。
4. **config-only 薄场景包正式化**（A-S0 spike 形态→schema v1）：`apps/factory/packs/machining_query.json`（platform=**factory**，intents=图纸/工艺/成本查询 config 回答，escalation_keywords 沿用 spike 词表）；E6 loader 校验 factory 归属；**控制面零改动**（新 pack 文件+新 app 文件=新增非改判定）。
5. **跨租户 0 泄漏渗透**（出口判据）：A 租户↔B 租户互访 404 逐字节一致+denied 审计（复用 pen_test 形态）+行业权限矩阵穷举（FR-A01 验收）。

## 范围外

知识管道/解析（A M2）；问答评测/公开集（A M3）；CPQ/成本引擎/设备工单/报价小组/ROI（A M4）；私有化（A M5）；B-S13/B-S14（按用户拍板后置）；混合检索（v1.1 牌②）。

## 决策点

无新增（A-S0 裁决+FR-A01 口径已定；角色 action 集合=计划会话按 FR-A01 拟定，异常交审计定性如 D-RBAC-1 先例）。

## 断言影响面盘点（0013 课二）

- **rbac.py 加行** → test_rbac 矩阵断言（B 侧 8 动作穷举零改动+新增 A 角色穷举用例）；protected 重算。
- **新文件**（apps/factory/**、packs/machining_query.json、seed 增量）→ manifest 登记（control_plane 42→N）；A chat-lite 审计步序=复用 B 形状（received→judged→responded，不计量=A 包 auto_actions 空导致 resolved 不入计费？——**设计裁定：A M1 骨架 chat-lite 一律 responded 零计量**（骨架期不接 F-08 计费，A M4 接入），避免计量语义提前发明）。
- **check_pack_platform**：factory pack 入列（check 脚本若枚举 packs 目录自动覆盖）。
- **check_doc_numbers 真值联动**：specs 目录 13→14（a-m1 新增）+test 文件数增加——checker "存在才对账"不触发；若白名单文档新增计数行须与真值一致。
- gate 25 项不变（A 验收=pytest 内新测试族+accept_factory 暂不入 gate，A M2 后随批入列——避免本批扩 gate；**A M1 出口=pytest 全量+十一验收零回归+新测试族全绿**）。
