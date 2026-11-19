# Proposal — A M4-1 批次：A-S4 CPQ 工作流（FR-A05）+ F-08 计量接线（D-A2 解除）

> 日期：2026-11-20 ｜ 状态：**待批准**（决策点两项已拍板 2026-11-20：计量口径=方案 B 双事件；变更单=先看正文再批[proposed]——派发前置=本 spec 批准+CHANGE-PLAN-A4-CPQ-v1 批准）
> 授权链：路线图 A-S4 行（FR-A05：机加工最小本体/§4.1 五层成本 L1–L5 引擎/报价草稿/审批链/签发红线；出口判据=端到端+逐项可重算误差 0+费率卡变更令旧签名失效）+预研拆两批拍板 §6（A M4-1=A-S4 CPQ+F-08 计量接线[D-A2 解除]，关键路径第一拍）+PRD-A FR-A05 行+PRD-A §4.1（五层成本口径与费率参数逐字，"具体计算公式与字段白名单在 A-S4 的 spec 中冻结"=本 spec 冻结）+PRD-A §7（签发率/截尾=A-S7 消费预留）+底座规格 F-07/F-08 行（验收口径唯一来源）+附件 D §2（历史报价 40/询盘 20，数字由生成器写不得模型生成）+契约 §1（Q-/INQ- 前缀）/§3（时钟）/§4（整数分）/§6（审计形状）+横切 §10（依赖纪律）。
> 0012 课一 checklist：路线图 A-S4 行承诺+底座 F-07/F-08 验收列已逐句映射 specs.md S1–S10 与 tasks T00–T11（"逐项可重算误差 0"=S3/S6+S9 检查②；"未经审批不可签发"=S6；"费率卡变更令旧签名失效"=S7；"解释页逐层下钻"=S8；"quote_outcome 回流"=S7/S9；F-07 验收=状态穷举+审批分离=S6；F-08 验收=计量行数==重算数误差 0=S9——无一句承诺悬空，范围外登记见下）。

## 为什么是这一片

A M3 签收后 A 侧已有骨架（A M1）+知识管道（A M2）+问答评测（A M3），FR-A05 报价 CPQ 整条链路待建——这是 A 侧第一条"流程 Agent"链路，也是**D-A2 零计量裁定的解除点**（A M1 登记"A M4 接 F-08 收口"，A M1 RBAC 矩阵 approver 行注释"A M4 定名预留"）。本片同时冻结 A-S5/S6/S7（A M4-2）依赖的对象形状：本体表结构/费率卡对象/quote_outcome 落地形状（预研 §6：spec 不立在移动地上，A M4-2 起草前置=本片签收）。

## 关键事实（研究结论，防拍脑袋）

1. **五层成本口径零新造**：层名 L1–L5=材料/加工/管理/利润/税+费率参数（管理 0.12/利润 0.25/税 0.13/良率 0.98/毛坯损耗 0.05/余量 3mm/外协管理 0.08/季节上浮 0.15/学习曲线 0.05/快估系数 2.5）逐字引自 PRD-A §4.1，**不本地改值**；费率卡对象 v1.0 已发布/v1.1 草稿利润 0.26 同源。**公式结构（层间组合/舍入/档位边界）=本 spec 按 PRD 授权冻结的 Demo 合成口径**——QuoteFlow 历史项目公式不在参考面（预研 §7 白名单纪律），不复刻外部公式；验收口径=对合成成本真值的重算一致性（PRD §15：非真实工厂估算精度，演示时如实说明）。
2. **QuoteFlow【实跑】数字不得移用**（§4.1 诚实边界）：成本估算偏差 0.00%/费率覆盖 20/20/快轨 3636 vs 10161 属 QuoteFlow 历史项目，本片报告/验收剧本引用纪律=只写本片 A-EVAL 实测。
3. **计量口径=方案 B（用户 2026-11-20 拍板）**：A chat resolved（pack 答出/RAG 答出）→metered（event_type="resolution"，复用底座常量）；**报价签发动作→metered（event_type="quote_issued"，新事件类型）**。meter.py 事件类型白名单加法演进（BILLABLE_EVENT_TYPE 单值常量保留，B 消费面零 diff）→底座 v1.1.0→**v1.2.0**（与 RBAC 加行同一 bump，加法演进=底座 §3 自动跟随类，变更单授权+两侧消费者契约测试）。
4. **RBAC 加行=A M1 预留位兑现**：approver 行加 `quote:approve`（A M1 T02 注释"A M4 接入时定名，M1 不授予"）、knowledge_engineer 行加 `quote:write`；**B 三角色行零 diff**（test_factory_rbac B 子矩阵字面断言守护不变）。费率卡发布=knowledge:manage 复用（口径治理域，零新动作）。
5. **快估不进签发**（PRD §4.1"难档不给默认值、直接禁用快轨"）：快估=询盘初筛参考价（本体默认参数直算×快估系数 2.5，标注"快估"），**难档拒答快估（不给假数）**；报价单签发必须走正式轨五层明细（FR-A05"报价单须逐层导出金额与费率卡版本号"）——快估与签发红线无冲突。
6. **pack/judge_lite 零触碰**：四级判定/判定顺序/machining pack 零 diff 为每任务 grep 守恒判据（"帮我签发"已在包 escalation_keywords=M04 修复先例，CPQ 走 API 面不进 chat 意图）；cost_query intent 答案模板"逐件报价走 CPQ"字面仍然成立，pack 零改动。
7. **审计形状**：报价域操作行=新 step `cpq_event`（契约 §6 第 11 例登记，随变更单）；签发计量=metered 行 detail={"event_type": "quote_issued"}（metered 形状不变、事件类型值域加值=加法演进）；quote 操作行不写 trace（retested 先例口径）——**verify_traces 取证纪律：必须在 runner 清场后跑**（0013 课三取证序列，写进 accept/审计指令）。
8. **回流验收题采纳为机器判据**（FR-A05 验收列 D8=A 拍板原文"验收题候选"，本片升级机器判据）：回流一次实际工时→费率卡版本 bump→旧报价签名失效可复现（accept 检查⑥）。
9. **生成器独立真值算式**（judge_lite 对拍先例）：gen_factory_cpq_data.py 内嵌独立算式写 40 条历史报价真值（不 import 引擎），验收=引擎重算 vs 存储真值逐层误差 0+手算 fixture 三层抽检——双实现对拍使"逐项可重算"验收有意义（非同源恒真，D-T06-1 自守卫教训）。

## 范围内

1. **费率卡对象** `apps/factory/ratecard.py`：版本化（v1.0 published 参数逐字 10 项/v1.1 draft 利润 0.26 其余同 v1.0）、publish 动作（draft→published，版本链追加不改写）、latest_published 语义。
2. **机加工最小本体**（零件—工序—设备—材料四表，工厂自持 apps/factory DDL；成本项=报价逐层行 factory_quote_layers）+CPQ 生成器 `scripts/gen_factory_cpq_data.py`（seed 固定 diff=0：本体 2 租户+历史报价 40[20/租户]+询盘 20[10/租户，含难单/应拒单]+费率卡种子；**独立真值算式**）。
3. **五层成本引擎** `apps/factory/costing.py`：纯函数（公式冻结 design §3；Decimal 精确算术+cents 单点舍入；输入校验 fail closed）+**快估四档**（件大小×难度；易档=系数 2.5；难档禁快轨 refused）。
4. **报价对象+状态机+签名** `apps/factory/quotes.py`：draft→issued 穷举（reducer 纯函数）、审批分离（发起≠审批绑定校验+自批自签 403，approval.py 模式同构独立实现）、签名=sha256(canonical payload+rate_card_version)（Demo 口径防篡改指纹，生产=非对称签名留生产设计）、验签三态（valid/not_issued/rate_card_superseded+signature_mismatch）。
5. **CPQ 端点** `apps/factory/routers/cpq.py`（新文件，factory.py 302 行近 400 约束）：询盘/快估/报价草稿/报价单/解释页（JSON+HTML 双形态）/verify/签发/publish/outcome；RBAC=quote:write/quote:approve/dashboard:view/knowledge:manage；审计行 cpq_event+签发 metered。
6. **F-08 计量接线**：chat 编排层 resolved→metered（resolution）+RAG 答出同步+issue 端点 metered（quote_issued）；meter.py 白名单加值；**A 侧重算器** `apps/factory/recompute.py`（同构独立实现+对拍 B recompute 全等测试，judge_lite 先例）；对账=计量行数==billable_events 行数按 event_type 误差 0（F-08 验收口径）。
7. **零计量断言族严格化同步**（0013 课二预授权清单见下节）+runner 步序分支（answered→metered/refused→responded）。
8. **gate 27→28**：`scripts/accept_a4_cpq.py`（EXPECTED_CHECKS=9，_accept_lib 复用）；gate.sh/G1 清单/check_doc_numbers 真值⑤=28+白名单 gate 总数行同步（变更单①）。
9. **阈值登记=无新增行**（本片全部判据=精确算术/红线类，非统计阈值）；阈值表 #13 行补 A 侧对账实测注记（变更单⑤）。

## 范围外（禁止顺手做）

- A-S5 设备工单/A-S6 报价小组/A-S7 ROI 看板（A M4-2，**起草前置=本片签收**；角色化编排上浮 base 与否=A M4-2 决策点，本片零上浮先例）
- 多工艺域成本引擎/钣金装备域（OQ-A2 Demo 限机加工）；DWG 原生解析（P1）
- 真模型轨/gateway model 接线/F-02 成本归因接线（待 key 伴生，M4F1 D-env 先例）
- pack 意图扩展（"报价"引导词进 chat）与 chat 内 CPQ 路由——CPQ=API 面，pack 零触碰（扬弃登记）
- quote 拒单态/改稿重提/审批驳回流（FR-A05 无此要求）；阶梯计价收费（demo 只计量不收费，FR-B09 先例同口径）
- A 侧影子模式接线（shadow_mode=B 侧消费列，A 侧零触碰=诚实矩阵登记）
- 设备工单计量（A M4-2 再议）；B 侧零改动（run_eval 60/60、judge.py、B 三角色矩阵、closure/approval 模块）
- 验收剧本文本更新（机制就绪后总装期统一刷新）；Docker/A M5 结论预设（预研 §4.1 登记，不进本片）

## 断言影响面盘点（0013 课二；逐文件 grep 预盘，T00 复核落 EXECUTION-NOTES）

**A. D-A2 解除=零计量断言族（严格化同步预授权随变更单②，方向性=只增不减/对齐新契约形状，无一条放宽）**
- tests/factory/test_factory_chat.py：L205 `billable is False`→True（intent resolved）；L209-210 步序 `["received","judged","responded"]`→`["received","judged","metered"]`（resolved 用例）；L282-299 trace 投影同步；文件头 docstring D-A2 段同步。escalated/unresolved 用例（L221/L232）零改动。
- tests/factory/test_factory_chat_rag.py：L4 docstring；L103 billable→True（RAG 答出）；L106/L120 答出步序末位 metered；L142/L156 拒答 4 行不变；L190/L205 pack resolved→metered。
- tests/factory/test_factory_observability.py：L10 docstring+L150-162 `test_zero_metering_invariant_all_factory_requests` **语义反转**（D-A2 加硬→计量形状加硬：resolved 恰 1 行 metered/escalated+unresolved+denied 恒无 metered——检查加严方向，E8 授权）。
- tests/factory/test_run_eval_factory.py：L49/L56 fixtures audit_steps、L126 billable 字面量、L140-161 步序期望（按 expected_status 分支）。
- scripts/eval_factory_metrics.py：L19 RAG_STEPS 单常量→answered/refused 双常量+compare_case L49 按 expected_status 分支（口径更精确）。
- scripts/run_eval_factory.py：文件头 docstring 步序描述同步（逻辑走 metrics 层）。
- apps/factory/routers/factory.py：chat 编排层计量段+docstring+widget HTML"骨架期零计量"文案同步。
- data/synthetic/seed.py：L203-205 "本表恒空"注释同步。
- IMPLEMENTATION_STATUS.md（demo 副本）：F-08 行 A 侧消费/FR-A07 行边界文本（T10）。

**B. 表集合断言族（CPQ 新表只增）**
- tests/factory/test_factory_rbac.py L141+tests/factory/test_factory_import.py L274 `tables == {...}` 精确集合断言→+CPQ 表族（严格化同步随 T01 预授权）；T00 grep `tables ==` 逐处复核（含 test_seed.py）。

**C. base v1.2.0（加法演进，变更单③授权）**
- base/tenants/rbac.py（approver/knowledge_engineer 两行+A 注释行；B 三角色行零 diff）+base/billing/meter.py（事件类型白名单加值）+base/__init__.py __version__ 1.1.0→1.2.0+tests/contract/test_base_version.py 断言与 docstring 同步+两侧消费者契约测试 PASS。

**D. gate 27→28**
- gate.sh run 28（只增不减）+G1 清单第 28 行+demo 白名单 gate 总数行（CONSTRAINTS/README/IMPLEMENTATION_STATUS/AGENTS 副本/路线图/阈值表——行含 gate+总数声明词处）+check_doc_numbers 真值⑤=28 联动 PASS；工作区权威源副本随签收回同步（含 CONSTRAINTS 工作区副本 gate 计数行 25→28 漂移补齐=0006 课）。

**E. manifest/protected 重算**（A M2 自省③：每改一文件必同步重算哈希行，最小插入/单行重算）
- scripts/control_plane_manifest.txt+scripts/protected_baseline.txt：新增 apps/factory/{ratecard,costing,quotes,recompute}.py+routers/cpq.py+scripts/{gen_factory_cpq_data,accept_a4_cpq}.py+改动文件（routers/factory.py/eval_factory_metrics.py/base 三件）哈希行重算。
- 新增文件×三扫描器（check_network/check_secrets/check_labels）预授权面=0007 课二：生成器/accept 含 socket/urllib 样板→check_network 白名单登记（_accept_lib 同族先例）。

**F. 核对零改动项**：verify_traces.py（TERMINALS 已含 metered）、tests/contract/base_schema.py（AUDIT_STEPS 已含 metered）、accept_skeleton.py（B 域）、run_eval.py（B）、judge_lite.py/judge.py/machining pack、closure.py/approval.py（B 模块）。

## 出口判据

1. `scripts/accept_a4_cpq.py` 全绿（gate 用例 28，EXPECTED_CHECKS=9）×2。
2. runner 60/60 ×2（步序分支 sync 后）+三指标不变（#19 分母纪律）+run_eval（B）60/60 ×2 零回归。
3. 计量对账误差 0（resolution+quote_issued 双类，accept 检查⑧亲测）+反向红亲测（临时从 meter 白名单剔除 quote_issued→签发对账红→还原 hash 复位核验）。
4. 签发红线亲测（knowledge_engineer 自批 403 E_FORBIDDEN+denied 1 行；未审批 verify=not_issued）+bump 失效亲测（publish v1.1→旧签名 rate_card_superseded）+**回流验收题可复现**（outcome→bump→失效，检查⑥）。
5. judge_lite/machining pack/B 三角色矩阵零 diff 三 grep+base v1.2.0 两测契约 PASS+pytest 全量零回归+gate 28 ALL PASS ×2。
6. 每任务一 commit（TDD 红绿留证）+RETURN.md 全证据+**停止交审计**（用户亲自派发）。
