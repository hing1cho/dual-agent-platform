# Proposal — A M4-2 批次：设备工单+报价小组+ROI 看板（A-S5/A-S6/A-S7，引用底座@v1.2→v1.3）

> 日期：2026-11-20（2026-11-21 决策点三项全批+角色轨升格双轨）｜ 状态：**已批准（2026-11-21 用户拍板：base v1.3 加行/本批双轨/变更单批准）**；派发前置=A M4-1 签收 ✓（a-m4-1-signoff）+CHANGE-PLAN-A4-2-v1 已批——**即刻可派**
> 授权链：预研拆两批拍板 §6（A M4-2=A-S5/S6/S7，起草前置=A M4-1 签收 ✓）+路线图 A-S5/A-S6/A-S7 行+PRD-A FR-A12/FR-A18/FR-A08 行+FR-A12 定位句（老师傅经验资产化，总汇 §9 #16）+§9 #4（回填结构化进本体）+#17（预测性维护显式排除）+A M4-1 签收（本体/费率卡/quote_outcome 形状已冻结=本批消费面）+底座 §3 加法演进纪律（A M4-1 v1.2.0 先例）+ADR-007（看板 string.Template 薄层）+B-S11/S12 看板先例+A M3 挂起先例（#8/#19）+铁律 7（审批分离）+排期原则。

## 为什么是这一批

A M4-1 把 CPQ 单链路（询盘→草稿→审批→签发→回流）跑通后，A 侧 M4 剩余三片：**设备工单**（第二条业务线，异构场景包=无成本模型，F-13 扩展点再证）、**报价小组**（FR-A18 角色化编排——数字员工形状的 A 侧兑现：角色 prompt+工具权限+交接契约，不做自由对话式多智能体）、**ROI 看板**（FR-A08 指标闭环，消费 A M3 评测口径与 A M4-1 计量数据）。三片依赖 A M4-1 落地形状（quotes/costing/ratecard/parse/search），同控制面批次。

## 关键事实（研究结论，防拍脑袋）

1. **消费面已冻结（A M4-1 签收）**：quotes.py（transition_quote/issue_quote/verify_quote/record_outcome）、costing.py（五层 Decimal+快估禁难轨）、ratecard.py（publish/latest_published）、parse.py/search_factory、recompute.py（A 侧计量重算）、cpq_views.py（HTML 渲染先例）。本批纯消费+新增，零改判定层（judge_lite 零 diff 判据延续）。
2. **F-13 异构包再证**：maintenance pack（platform=factory，无成本模型槽位）=只加包文件+数据、控制面哈希不变（B-S7/A M1 先例）；设备工单走检索→处置→工单，不走 CPQ 域。
3. **报价小组=确定性编排+双轨角色**（2026-11-21 拍板本批双轨）：编排/交接/留痕/审批终点全确定性（12-factor 大部分确定性代码）；**rule 轨**=解析员 parse.py+核算员 costing.py+合规员规则校验（全验收主轨）；**model 轨**=解析员特征抽取草稿+合规审查说明经 gateway（F-02 两档/降级留痕/成本归因全套复用，role prompt 进版本库），**核算员恒确定性**（F-05 红线：数字必须来自成本引擎，金额永不经过模型）；model 输出经规则校验器才入库、不触碰金额/签发判定；**人类审批人=既有 issue_quote（quote:approve）终点**——编排自身不持审批权限（结构性不可绕过，铁律 7）；余额预检 402/无 key=挂起登记降级 rule（M4F1 D-env 先例，不阻塞主批）。
4. **ROI 看板数据源全在库**：询盘/报价/计量（billable_events event_type=resolution+quote_issued）/chat 审计行——全部重算推导（recompute 先例）；知识命中率分母=剔除应拒答题**依赖 G-A60 标注→机制就绪+挂起如实**（#8/#19 先例）；拒答率看板 runtime 口径与评测口径 #19 **两口径并记不互算**（0011 课一跨指标纪律）。
5. **零宿主域 import 延续**：工单状态机/团队编排/ROI 重算=apps/factory 自持（同构独立实现先例）；base 变更仅 RBAC 加行（决策点 1）。
6. **ID 契约**：设备工单前缀 **MW-**（A M3 补录工单已占 WO-，防撞，契约 §1 精神）。

## 范围内

1. **maintenance pack**（apps/factory/packs/maintenance.json@1.0.0，platform=factory）：escalation/block/intent 槽位齐全、无成本模型、fallback 话术；**只加包+数据控制面哈希不变**（accept 检查）。
2. **设备工单状态机** `apps/factory/workorder.py`：MW- ID；状态 reported→diagnosed→fix_confirmed（处置确认）→closed（回访通过）穷举+时钟注入纯函数；**办结=两步门（处置确认+回访通过缺一不闭合）**；检索驱动处置建议（search_factory 带引用，无依据=拒答转补录工单复用 A M3 replenish 机制）。
3. **办结回填走治理**：处置记录（equipment/故障模式/处置摘要 metadata）→knowledge 新版本 draft→publish（A M2 版本链复用）；回填后同故障检索命中=闭环验证（飞轮语义）。
4. **设备工单 API** /factory/api/workorders/*（workorder:manage，base v1.3 加行）：创建/处置确认/回访办结/列表；跨租户 404 逐字节+denied 包络；种子设备工单 15 条（附件 D §2，生成器扩展 seed 固定）。
5. **报价小组编排** `apps/factory/team.py` + POST /factory/api/team/quote-run（quote:write 发起）：解析员→成本核算员→合规审查员→**终止于 draft+待人类审批**；交接审计 step=`team_handover`（每交接 1 行 detail={run_id,from_role,to_role,stage,quote_id}）+trace role 子 span 全留痕可回放；难档=编排终止如实（不给假数）；产出与独立 costing 调用对拍误差 0；**model 轨**（决策点 2 双轨）：解析员/合规员经 gateway mode=model（role prompt 版本库化+降级留痕+成本归因），rule 轨恒可用=主验收轨，model 轨实测带 n 双口径并记（余额预检前置）。
6. **ROI 看板** GET /factory/api/roi（dashboard:view）+口径文档端点：时效中位（未签发截尾+签发率同屏）/报价采纳率（金额+工艺路线零改动口径）/拒答率（runtime 口径，与 #19 不互算）/知识命中率（挂起如实）；全部重算推导+对账误差 0（accept 亲测）；HTML 渲染（cpq_views 先例）。
7. **gate 28→29**：`scripts/accept_a4_2.py`（EXPECTED_CHECKS=9）；G1 清单/check_doc_numbers/CONSTRAINTS 白名单联动（变更单②）。
8. **阈值登记**：#20 行（A ROI 指标 provisional：时效/签发率/采纳率实测带 n；知识命中率=挂起不出数）——变更单③。

## 范围外（禁止顺手做）

- 核算员 model 化/金额经模型（F-05 红线永不放宽）；工单意图模型化（后续批次）；自由对话式多智能体
- 预测性维护/IoT 信号（FR-A12 显式排除，总汇 §9 #17）；排产优化（P2）
- 自由对话式多智能体/低代码编排 UI/模板版本化（F-07 边界维持）
- 知识命中率出数（待 G-A60 标注）；B 侧看板/对话零改动（B run_eval 60/60 零回归）
- ERP/MES API 连接器（FR-A13=P1）；设备工单与 B 侧售后单状态机混用（域隔离：B closure.py 零 diff）
- 验收剧本/总装（后续批次）；工作流可视化编排（FR-A14=P1）

## 决策点（请用户随 spec 批准一并拍板）

1. **base v1.2.0→v1.3.0**（RBAC 加行 workorder:manage=knowledge_engineer+admin；两侧契约测试全绿义务）——推荐：工单域语义独立，不复用 knowledge:manage（域混用违反 0003"行业词进包机制进控制面"的域隔离精神）；加法演进=A M4-1 先例。
2. **报价小组角色轨=本批双轨**（2026-11-21 用户拍板「本批双轨」，key 在位=钥匙串条目核实 exists）：rule 轨全验收主轨+model 轨（解析员/合规员经 gateway，核算员恒确定性=F-05；余额预检 402=挂起登记降级 rule 不阻塞主批；双口径并记+铁律 9 标注）。
3. **变更单 CHANGE-PLAN-A4-2-v1**（base v1.3+gate 29+契约第 12 例 team_handover+阈值 #20）随本 spec 一并批准。

## 断言影响面盘点（0013 课二；逐文件 grep 预盘，执行 T00 复核落 EXECUTION-NOTES）

- **base/tenants/rbac.py 加行** → tests/contract/test_base_version.py（1.3.0）+test_consumer_a/b+test_rbac 穷举表集合断言+底座冻结记录追加+manifest 两行重算；**B 三角色行零 diff**（加行只涉 A 角色集合）。
- **新增 pack maintenance.json** → test_factory_pack_registered/plat 枚举断言扩展（machining+maintenance）+check_pack_platform+E6 错装反题+manifest 登记；**控制面哈希不变断言**（accept_scenepack 既有检查零回归）。
- **新增 apps/factory/{workorder,team,roi}.py+routers/{workorder,team,roi}.py** → main.py 挂载+manifest 重算+protected 新测试登记+check_network（零出站）+check_deps（零新增依赖）。
- **seed.py 设备工单 15 条** → test_seed 表集合断言严格化（+factory_workorders 表）+test_factory_rbac 表集合同步。
- **gate.sh 29** → protected 重算+G1 清单 29 行+check_doc_numbers 真值=29（CONSTRAINTS/G1/README/AGENTS 文档地图计数行四处同步——A M4-1 签收批教训：AGENTS 计数行别漏）。
- **chat 零触碰**：rag.py/judge_lite/pack 路径零 diff（grep 判据延续）；audit 步序新增 team_handover 行=**独立链路**（session_id=null 同 retested/cpq_event 先例，不入 chat 4 行不变式）。
- **阈值表 #20 新行** → 变更单③授权。

## 出口判据

1. `scripts/accept_a4_2.py` 全绿（gate 用例 29，EXPECTED_CHECKS=9）。
2. 设备工单：状态穷举+双步办结（缺回访不闭合）+检索处置带引用+无依据拒答转补录+回填走治理且回填后同故障可检索（飞轮闭环亲测）。
3. 报价小组：交接全留痕可回放（trace 投影==审计 team_handover 序列）+人类审批不可绕过（编排产 draft，issue 仍需 approver token）+产出与独立 costing 对拍误差 0+难档终止如实。
4. ROI 看板：四指标带分母/窗口/口径文档+对账误差 0+截尾+签发率同屏+知识命中率挂起如实（不填估计值）。
5. 既有全绿：gate 29 ALL PASS ×2+run_eval_factory 60/60 ×2+run_eval 60/60 ×2（B 零回归）+十一验收+pytest 全量+grep 三条+judge_lite 零 diff。
6. 每任务一 commit（TDD 红绿留证）+RETURN.md 全证据+**停止交审计**。
