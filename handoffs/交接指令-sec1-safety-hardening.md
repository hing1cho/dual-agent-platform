# 交接指令 — SEC1 安全整固批（外部审计两轮修复）

> 前置：**A M4-2 签收 ✓（派发基线 tag 以其 SIGNOFF 记录为准）**+本 spec 用户批准+CHANGE-PLAN-SEC1-v1 批准。开新会话粘贴；审计用 审计指令-sec1-safety-hardening.md。排他会话纪律生效。

## 派发参数

- 模型/key：**零模型调用**（纯规则修复，无 key 需求）。
- 端口：8000；依赖：**零新增**。
- 派发基线=A M4-2 签收 tag（T00 核验在位）。
- 期望库边界：变更单①两类（refund 类期望+对抗新增 ≤12 条）——超范围=停止条件①。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（SEC1 安全整固批：外部审计两轮修复）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/process/项目审计-2026-11-20/ 全部六件（ROUND1/ROUND2/EVIDENCE/DOCS-AUDIT/FRONTEND/NOT-CHECKED——本批的需求源与验收探针）
4. 论证目录/docs/process/CHANGE-PLAN-SEC1-v1.md（变更单①-⑤，已批）
5. 论证目录/specs/sec1-safety-hardening/ 四件（proposal 亲证记录/specs S1–S12/design/tasks T00–T11）
6. 论证目录/demo/apps/service/{judge,routers/chat,routers/shadow}.py+base/{orders/refund_executor,tenants/rbac,workflow/{closure,shadow,handoff},packs/schema,knowledge/search,eval/golden}.py+apps/service/recompute.py（修复面）
7. 论证目录/demo/docs/solutions/ 全部 14 篇

【任务】执行 specs/sec1-safety-hardening/tasks.md 的 T00–T11（TDD a/b；每任务一 commit；commit 前 check_protected+check_control_plane）。

【关键边界】
- **judge.py 零 diff**（全程 grep 判据）：退款守卫/订单解析/域守卫全在执行器/编排/校验/loader 层；判定顺序铁律零触碰（0003）。
- **核算口径**：Must 2=解析订单号（用户拍板）——点名 SO-单退该单（存在/归属/状态校验）；未点名=转人工不执行；恒首单语义退役。
- **期望库边界=变更单①两类**（refund 类期望+对抗新增 ≤12 条），逐 ID 清单入 RETURN；超范围=停止条件①（0013 课一）。
- **base v1.4 只加值**：硬拒元组+quote:approve、schema 三加严；既有包缺项补包=加法，不削检查。
- **shadow promote 真实切正式**（同事务 UPDATE+端点测试）；accept_shadow 去手工 UPDATE=检查严格化。
- **回滚归因**：after_sales 关联粒度（非整 session 全删）+诚实矩阵措辞更正（变更单③；M3 历史件不改写）。
- **CI**：ci.yml 三步（venv/lock diff/gate）+check_ci 环境断言；GitHub 真跑=登记待推送核对（范围外）。
- **对抗测试义务**：每修一条至少 1 反题（审计探针=验收命令），逐 ID 清单入 RETURN；测试/检查只增不减（铁律 6）。
- A M4-2 交付物（工单/团队/ROI/model 轨）零触碰；B/A 既有消费面行为变更仅限本 spec S1–S11。

【完成的定义】T11 出口：审计探针全转绿复跑 ×2+gate 全项 ×2+run_eval（B）N/N ×2+run_eval_factory 60/60 ×2 零回归+十一验收+accept 家族+verify_traces+grep 判据（judge.py 零 diff 等）+judge_lite 对拍全等+check_deps 零新增+期望变更逐 ID 清单+诚实矩阵更正+RETURN.md+**停止，交审计**（用户亲自派发）。

【自检方式】每步全量 pytest；审计同款探针亲自复跑定性转绿；期望变更逐 ID 对账；reverse 反题（守卫词表误伤测试=正常话术不受影响）；grep 判据。

【范围边界】A M4-2 内容零触碰；判定层零改动；多进程压测/人工浏览器走查/登录锁定（范围声明）；验收剧本（总装期）。

【停止条件】①期望变更超①边界 ②judge.py 出现 diff ③两侧契约测试修后仍红 ④既有包需删改语义（非加法）⑤B 回归红非两类期望 ⑥派发参数缺失/前置不满足。
```

## 用户操作清单

1. 过目批准本 spec 四件+CHANGE-PLAN-SEC1-v1（变更单①期望边界 ≤12 条为数量授权，请亲批）
2. **等 A M4-2 签收后**开新执行会话粘贴本指令
3. RETURN 回计划会话核验 → 派审计（审计指令-sec1-safety-hardening.md）→ 签收
