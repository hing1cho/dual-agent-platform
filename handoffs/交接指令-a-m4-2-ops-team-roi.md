# 交接指令 — A M4-2 批次（设备工单+报价小组+ROI 看板）

> 前置：A M4-1 签收 ✓（tag a-m4-1-signoff）+**本 spec 用户批准**+CHANGE-PLAN-A4-2-v1 批准。开新会话粘贴；审计用 审计指令-a-m4-2-ops-team-roi.md。排他会话纪律生效。

## 派发参数

- 模型/key：**双轨**——rule 轨=主验收轨（无 key 全绿）；model 轨（决策点 2 已批）=解析员/合规员经 gateway，**key 需求**：执行侧用 Keychain 取用命令自行注入（`export MODEL_API_KEY=$(security find-generic-password -s MODEL_API_KEY -w)`，CHANGE-PLAN-KEYCHAIN-KEY-v1）；**余额预检 402/无 key=挂起登记降级 rule，不阻塞主批**（M4F1 D-env 先例）。
- 端口：8000（单服务双域延续，不占新端口）。
- 依赖：**零新增第三方依赖**。
- 前置核验：a-m4-1-signoff tag 在、git 干净、端口净态——任一不满足=停止条件⑥。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（A M4-2 批次：A-S5 设备工单+A-S6 报价小组+A-S7 ROI 看板）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§1 ID/§3 时钟/§6 形状守恒含第 10/11 例/§8 测试金字塔/§10 依赖纪律）
4. 论证目录/docs/process/CHANGE-PLAN-A4-2-v1.md（随批变更单：base v1.3/gate 29/契约第 12 例/阈值 #20）
5. 论证目录/specs/a-m4-2-ops-team-roi/ 四件（proposal 断言影响面盘点/specs S1–S7/design/tasks T00–T09）
6. 论证目录/demo/apps/factory/ 消费面（quotes/costing/ratecard/parse/search/replenish/cpq_views/recompute）+base/{tenants/rbac,workflow/approval,knowledge/store}.py
7. 论证目录/demo/scripts/run_eval_factory.py+_accept_lib.py（runner/验收先例）
8. 论证目录/demo/docs/solutions/ 全部 14 篇（0012 包内不一致/0013 断言影响面/0014 签收镜像四步）

【任务】执行 specs/a-m4-2-ops-team-roi/tasks.md 的 T00–T09（TDD a/b；每任务一 commit；commit 前跑 check_protected+check_control_plane 当 lint）。

【关键边界】
- **base 升级只加行**：RBAC workorder:manage 仅入 A 角色集合（knowledge_engineer+admin），B 三角色行零 diff；两侧契约测试全绿义务。
- **域隔离**：设备工单（MW-）独立状态机，不触 B closure.py、不与 A M3 补录工单（WO-）混用；衔接仅一处=零命中拒答转补录（replenish.open_ticket 复用）。
- **报价小组=确定性编排+双轨**：四站编排/交接/审批终点全确定性；**核算员恒 rule**（F-05 红线：金额永不经过模型——team.py 核算段无 gateway 调用=结构性断言）；model 轨仅解析员特征草稿（经规则校验器才入库）+合规审查说明（pass/fail 权威=规则）；role prompt 进版本库 apps/factory/roles/（不进代码字符串）；降级留痕不静默+双口径并记（铁律 9）；难档 refused 终止不给假数；交接审计 team_handover 每站恰 1 行（session_id=null）+trace 子 span 投影对账；编排不持有 quote:approve（issue 仍需 approver token=结构性不可绕过，铁律 7）；产出与独立 costing 对拍误差 0。
- **ROI 看板全重算**：四指标带 n/分母/窗口/来源；未签发截尾+签发率同屏；拒答率 runtime 口径与 #19 并记不互算（0011 课一）；知识命中率恒挂起不填估计值；对账独立 SQL 复算误差 0。
- **回填走治理**：工单办结回填只经 knowledge 版本链 draft→publish，无旁路；回填前/后检索双态亲测。
- **预测性维护/排产/真模型轨/自由多智能体=范围外**（诚实矩阵登记，不冒充）。
- **依赖白名单制**：零新增；runner 步骤 0 清场+端口净态探针；计数行四处同步（CONSTRAINTS/G1/README/AGENTS 文档地图——0014/总汇教训入 checklist）。

【完成的定义】T09 出口：accept_a4_2 9/9 ×2+gate 29 ALL PASS ×2+run_eval_factory 60/60 ×2+run_eval（B）60/60 ×2 零回归+十一验收+pytest 全量+反向红亲测（择一加强桩先验红力度）+grep 判据全 0+judge_lite/pack 零 diff+**model 轨两分支亲测（有 key=双轨出数带 n；无 key/402=挂起登记降级留痕——两分支都要留证）**+诚实矩阵+RETURN.md+**停止，交审计**（用户亲自派发）。

【自检方式】每步全量 pytest；工单穷举+双步办结反题亲测；回填双态亲测；团队对拍误差 0 亲测；不可绕过反题亲测（engineer 调 issue=403）；ROI 对账误差 0 亲测；grep 判据（零 datetime.now/零宿主域 import/judge_lite 零 diff/check_doc_numbers 真值 29）。

【范围边界】核算员 model 化/金额经模型（F-05 永不放宽）；工单意图模型化（后续）；预测性维护/IoT（显式排除）；B 侧零改动；ERP API 连接器/低代码编排 UI/模板市场（P1）；验收剧本（后续）。

【停止条件】①spec 歧义 ②修后仍 FAIL ③清单外依赖 ④发现 B 侧行为被 A 改动影响（隔离破坏=立即停机）⑤两侧契约测试修后仍红 ⑥派发参数缺失/前置不满足。
```

## 用户操作清单

1. 过目批准本 spec 四件+CHANGE-PLAN-A4-2-v1（决策点三项：base v1.3 RBAC 加行/团队纯规则轨/变更单）
2. 开新执行会话粘贴本指令
3. RETURN 回计划会话核验 → 派审计（审计指令-a-m4-2-ops-team-roi.md，用户亲自）→ 签收
