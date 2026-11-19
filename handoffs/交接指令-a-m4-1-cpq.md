# 交接指令 — A M4-1 批次（A-S4 CPQ+F-08 计量接线）

> 前置：A M3 签收 ✓（tag a-m3-signoff）+**本 spec 用户批准**+**CHANGE-PLAN-A4-CPQ-v1 批准（proposed 待批——用户 2026-11-20 拍板"先看正文再批"，派发前须亲批，批注状态改 approved 并回写工作区权威源）**。开新会话粘贴；审计用 审计指令-a-m4-1-cpq.md。排他会话纪律生效。

## 派发参数

- 模型/key：**本批次零模型调用，无 key 需求**（CPQ 全链路确定性代码+成本引擎；真模型轨/F-02 归因=范围外待 key）。
- 端口：8000（单服务双域延续，不占新端口）。
- 依赖：**零新增第三方依赖**（stdlib+Decimal+fastapi/pytest 既有）。
- 生成器种子：seed=20261120（两次 diff=0 进验收）。
- 前置核验：a-m3-signoff tag 在、git 干净、端口净态、变更单状态=approved——任一不满足=停止条件⑥。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（A M4-1 批次：A-S4 CPQ+F-08 计量接线）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§1 ID/§3 时钟/§4 整数分/§6 形状守恒+第 11 例/§10 依赖纪律）
4. 论证目录/docs/process/CHANGE-PLAN-A4-CPQ-v1.md（已批 gate 28/D-A2 解除/base v1.2.0/契约第 11 例变更单）
5. 论证目录/specs/a-m4-1-cpq/ 四件（proposal 断言影响面盘点/specs S1–S10/design §1–§9/tasks T00–T11）
6. 论证目录/docs/product/PRD-FactoryAgent-工业知识Agent平台-v0.2.md §4.1（五层口径与费率参数逐字——不本地改值）+FR-A05 行
7. 论证目录/demo/base/billing/meter.py+base/tenants/rbac.py+base/workflow/{closure,approval}.py（底座消费面模式）+demo/apps/factory/ 全家（A M1–M3 消费面现状）+demo/scripts/_accept_lib.py+run_eval_factory.py/eval_factory_metrics.py
8. 论证目录/demo/docs/solutions/ 全部（0012 包内不一致/0013 断言影响面与取证序列/0010 空跑验证/A M3 自省两条）

【任务】执行 specs/a-m4-1-cpq/tasks.md 的 T00–T11（TDD a/b；每任务一 commit）。

【关键边界】
- **五层成本口径零新造**：层名 L1–L5 与费率参数逐字引自 PRD-A §4.1（管理 0.12/利润 0.25/税 0.13/良率 0.98/毛坯损耗 0.05/余量 3mm/外协管理 0.08/季节上浮 0.15/学习曲线 0.05/快估系数 2.5）——不本地改值；公式结构与档位边界=specs/design 冻结的 Demo 合成口径，不得自行"优化"；QuoteFlow【实跑】数字不得出现在任何输出。
- **judge_lite/pack 零触碰**：judge_lite.py 对 a-m3-signoff 零 diff+machining pack 零 diff=每任务 grep 守恒判据；CPQ 走 API 面，不进 chat 意图；"帮我签发"红线由包 escalation_keywords 承载（M04 先例），勿动。
- **签发红线（铁律 7）**：quote:approve 仅 approver 行（RBAC 加行=B M1 预留位兑现，B 三角色行零 diff）；发起≠审批绑定校验+自批自签 403 E_FORBIDDEN+denied 1 行；draft→issued 状态穷举；未审批 verify=not_issued。
- **快估不进签发**：难档禁快轨 refused 不给假数（宁可拒答）；报价草稿一律正式轨五层明细（FR-A05 报价单须逐层导出金额+费率卡版本号）。
- **计量=方案 B 双事件**（变更单②）：chat resolved→metered(resolution)；报价签发→metered(quote_issued)；escalated/unresolved/denied 恒无 metered；既有零计量断言族严格化同步=变更单②预授权（只增不减无放宽，每处 commit 注明授权链）；test_zero_metering_invariant 语义反转=检查加严。
- **生成器独立真值算式**：gen_factory_cpq_data 不 import 引擎（双实现对拍）；数量逐 ID 点数 40/20（0013 课一）；seed=20261120 两次 diff=0；数字不得模型生成。
- **审计形状**：cpq_event 行=契约 §6 第 11 例逐字（变更单§4）；不写 trace（retested 先例）；verify_traces 只在 runner 清场后跑（0013 课三取证序列）。
- **零底座 breaking**：base v1.2.0=加法演进（RBAC 两行加 action+meter 白名单加值）；BILLABLE_EVENT_TYPE 单值常量保留；B 消费面（run_eval/judge.py/closure/approval/B 对账）零改动零回归。
- **依赖白名单制**：零新增；任何"顺手"依赖=停止条件③。manifest/protected 每 commit 重算（最小插入/单行重算，A M3 自省②）。

【完成的定义】T11 出口：gate 28 ALL PASS ×2+accept_a4_cpq 9/9 ×2+runner 60/60 ×2（步序分支后三指标不变）+run_eval 60/60 ×2（B 零回归）+十一验收 11/11+pytest 全量+verify_traces（清场后）+反向红亲测+签发红线/bump 失效/回流验收题亲测+诚实矩阵+RETURN.md+**停止，交审计**（用户亲自派发）。

【自检方式】每步全量 pytest；引擎=手算 fixture+生成器对拍双证；runner 连跑两次比对亲测；反向红亲测（meter 白名单临时剔除 quote_issued→签发对账红→还原+hash 复位核验）；grep 判据（judge_lite/pack 零 diff/B 三角色矩阵零 diff/apps/factory 零 datetime.now/零宿主域 import/check_deps 零新增/check_doc_numbers 真值 28）。

【范围边界】A-S5/S6/S7（A M4-2，前置=本片签收）；多工艺域/DWG；真模型轨与 F-02 归因接线（待 key）；pack 意图扩展与 chat 内 CPQ 路由；quote 拒单态/改稿重提；收费/阶梯结算（只计量不收费）；A 侧影子接线；B 侧任何改动；验收剧本文本更新（总装期）。

【停止条件】①spec 歧义 ②修后仍 FAIL ③清单外依赖 ④发现 B 侧行为被 A 改动影响（隔离破坏=立即停机）⑤base v1.2.0 消费者契约红/审计形状与变更单登记不一致 ⑥派发参数缺失/前置不满足（含变更单未批）。
```

## 用户操作清单

1. **先批变更单**：过目 CHANGE-PLAN-A4-CPQ-v1 正文（gate 28/D-A2 解除+断言同步预授权/base v1.2.0/契约第 11 例/阈值 #13 注记/白名单登记）→ 批准后本会话或计划会话改状态 approved
2. 过目批准本 spec 四件（决策点已拍板：方案 B 双事件计量）
3. 开新执行会话粘贴本指令
4. RETURN 回计划会话核验 → 派审计（审计指令-a-m4-1-cpq.md，用户亲自）→ 签收
