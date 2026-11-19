# Specs — A M4-1 行为规格（WHEN-THEN）

> 审计第一段逐条核验本文件。判定逻辑零改动贯穿全部条目（judge_lite 四级铁律/判定顺序/pack 行为逐位不变；B 侧三角色矩阵零 diff；本片=CPQ 对象域+F-08 计量接线）。

## S1 费率卡对象（apps/factory/ratecard.py；PRD-A §4.1 逐字）

- WHEN 种子/生成器初始化费率卡
  THEN 恰两行：`v1.0 status=published`（params 逐字=管理 0.12/利润 0.25/税 0.13/良率 0.98/毛坯损耗 0.05/余量 3mm/外协管理 0.08/季节上浮 0.15/学习曲线 0.05/快估系数 2.5，published_at=注入钟）+`v1.1 status=draft`（利润 0.26，其余参数与 v1.0 相同）——**参数值不本地改值**；published 行版本链追加不改写。
- WHEN POST /factory/api/rate-cards/{version}/publish（knowledge:manage）
  THEN 该 version 必须 status=draft→published（published_at=注入 now）；已是 published=422 E_VALIDATION；不存在=404 存在性不泄漏；latest_published=已发布行中版本号最大者；发布后**不自动改任何既有报价行**——旧报价签名有效性由验签时的版本比较承载（S7）；写审计 1 行 step=`cpq_event`（detail.event="rate_card_published"，S9 cpq_event 条形状）。
- WHEN GET /factory/api/rate-cards（dashboard:view）
  THEN 本租户全部版本行（version/status/published_at/params 摘要）id 升序确定性；读操作零审计行。

## S2 机加工最小本体（apps/factory 自持 DDL；FR-A05 对象关系承载）

- WHEN 定义本体
  THEN 五对象=零件 factory_parts（part_no/名称/毛坯长宽高 mm/材料牌号/图号）—工序 factory_processes（part_no/seq/工序名/设备 id/单件工时分钟/外协 bool）—设备 factory_equipment（设备 id/名称/费率分每小时）—材料 factory_materials（牌号/单价分每 kg/密度 g/cm³）—**成本项 factory_quote_layers（报价逐层行，S5）**；对象关系经 part_no/equipment_id/grade 外键式关联承载，**不靠纯文档检索推成本**（FR-A05 要点逐字）；全部行 synthetic=1（铁律 1）。
- WHEN 生成器 `python3 scripts/gen_factory_cpq_data.py`（seed=20261120）
  THEN 写入 2 租户本体（零件≥6/租户含 TK-2026-0001/0002 与 A M2 种子工艺卡零件号对齐；工序含外协与磨削样本；设备≥4/租户；材料≥4/租户）+费率卡两行（S1）+历史报价 40（20/租户，status=issued、签发于 v1.0、逐层金额=**生成器内嵌独立算式**计算并存储，含合成成本真值）+询盘 20（10/租户，含难档单与无本体零件应拒单）；两次运行 diff=0；数量逐 ID 点数核对 40/20（0013 课一，不凭类别直觉）；manifest synthetic:true+种子指针。
- WHEN 历史报价行
  THEN layers 表逐行含 inputs（可重算输入集）与 refs（费率卡版本+工时定额来源+工艺卡引用），供 S3 重算与 S8 解释页消费。

## S3 五层成本引擎（apps/factory/costing.py 纯函数；公式冻结=本 spec 按 PRD-A §4.1 授权冻结的 Demo 合成口径）

- WHEN compute_layers(part, route, equipment_map, material, rate_card, qty, season_flag, repeat_flag) 执行
  THEN 按以下冻结公式逐层计算（金额一律整数分；费率以 JSON 字面量转 Decimal 精确算术；舍入=单点 cents()=quantize ROUND_HALF_UP，无 float 进位漂移；良率≤0/负数量/缺设备或材料=fail closed ValueError）：
  - 毛坯重量_g = (长+2×余量)×(宽+2×余量)×(高+2×余量) ÷1000 × 密度（余量=费率卡 3mm）
  - L1 材料 = cents(毛坯重量_g ÷1000 × 材料单价_分/kg × (1+毛坯损耗)) × 数量
  - L2 加工 = Σ_工序 cents(单件工时 ÷60 × 设备费率_分/时 × 数量 ÷ 良率 ×(1+外协管理 if 外协 else 1))（良率=费率卡 0.98 统一取值）
  - L3 管理 = cents((L1+L2) × 管理费率 × (1 + 季节上浮×season_flag − 学习曲线×repeat_flag))（season_flag=询盘月份∈{11,12}旺季=1；repeat_flag=同零件存在历史报价=1）
  - L4 利润 = cents((L1+L2+L3) × 利润率)
  - L5 税 = cents((L1+L2+L3+L4) × 税率)；总价=五层之和
- WHEN 每层输出
  THEN {layer:"L1..L5", name:<层名逐字>, amount_cents, inputs:<该层输入集>, refs:{rate_card_version, hours_source:<工序行标识+设备费率行>, process_card:<同零件 published 工艺卡 KB 引用或 null 留空不猜>}}——解释链一等公民数据基座（FR-A05）。
- WHEN 手算 fixture
  THEN 至少 3 组固定小样本（易档小件/难档含外协/旺季+重复件）期望值=人工逐层手算写入测试，引擎输出逐层全等（第三重独立验证，非仅生成器对拍）。
- WHEN 引用引擎结果
  THEN 标注"对合成真值的重算一致性口径（PRD-A §15），非真实工厂估算精度"；QuoteFlow【实跑】数字不得在任何输出出现（§4.1 诚实边界）。

## S4 快估四档（costing.py 档位函数；PRD-A §4.1"难档不给默认值、直接禁用快轨"）

- WHEN 档位判定（件大小×难度四档）
  THEN 件大小=毛坯重量 ≤5000g 为小件（否则大件）；难度=工序数 ≤3 且无磨削且无外协为易（否则难）；四档=小-易/大-易/**可快估**、小-难/大-难=**禁快轨**。档位边界与判据=本 spec 冻结（变更走变更单）。
- WHEN 快估计算（可快估档）
  THEN 快估值=cents(五层合计（本体默认参数直算）× 快估系数 2.5)，响应含 `quick_estimate:true`+`"快估参考价，非正式报价，不进签发"` 标注——**快估不进报价单签发**（FR-A05 报价单须逐层导出=正式轨专属）。
- WHEN 难档询盘请求快估
  THEN 响应 `refused:true, reason:"difficult_tier_quick_track_disabled"`，**不给默认系数、不给假数**（宁可拒答）；不落任何状态行（纯计算无副作用）。
- WHEN 报价草稿生成
  THEN 一律走正式轨（工艺匹配本体路线+费率卡 latest_published）——快估值不得作为草稿金额来源。

## S5 询盘与报价草稿（apps/factory/quotes.py+routers/cpq.py；契约 §1 ID）

- WHEN POST /factory/api/inquiries（quote:write）
  THEN 建 factory_inquiries 行（id=`INQ-<租户号>-<4位序>` 契约 §1；part_no/qty/requirements/created_by=principal/created_at=注入钟）；part_no 不在本体=照常建单（询盘本身有效），匹配失败在报价环节拒答。
- WHEN POST /factory/api/quotes（quote:write，body=inquiry_id）
  THEN 工艺匹配=该零件本体路线+设备+材料全存在→逐层试算（S3 公式，费率卡=latest_published）→建 factory_quotes 行（id=`Q-<租户号>-<4位序>`；status=draft；layers 五行入 factory_quote_layers；rate_card_version=latest_published；total_cents；created_by）+审计 1 行 cpq_event(event="quote_created")；**匹配失败=422 E_VALIDATION reason="process_match_failed" 拒答不编造**（应拒单路径，FR-A05 工艺匹配前置）。
- WHEN GET /factory/api/quotes/{id}（dashboard:view）
  THEN 报价单全量（五层明细逐行金额+inputs+refs+审批记录 issued_by/issued_at+status+rate_card_version）；跨租户/不存在=404 逐字节一致（存在性不泄漏）。

## S6 审批签发红线（FR-A05+铁律 7；底座 F-07 验收口径）

- WHEN POST /factory/api/quotes/{id}/issue（require_auth("quote:approve")）
  THEN 双重防线：①权限层=quote:approve 仅 approver 行（RBAC 加行，B 三角色零 diff）；②绑定校验=发起主体（quotes.created_by）≠审批主体（principal_id），相等或发起不可证=ApprovalError→403 E_FORBIDDEN+denied 1 行（**自批自签在权限层禁止**，approval.py 模式同构独立实现）。
- WHEN 审批通过
  THEN 状态机 reducer：draft→issued（穷举：issued→任何事件=IllegalTransition；draft→draft/未知事件=IllegalTransition；reducer 纯函数+时钟注入）；写 issued_by/issued_at=注入 now；签名=sha256(canonical JSON(id, rate_card_version, total_cents, layers 逐层金额))（Demo 口径防篡改指纹，诚实矩阵标注生产=非对称签名留生产设计）；落库+审计 2 行：cpq_event(event="quote_issued", from="draft", to="issued")→metered(detail={"event_type":"quote_issued"})（状态先行计量随后，B 侧 judged→metered 同序）；**计量事件=record_event(db, request_id, None, "quote_issued", now)**（session_id=null：报价操作无会话，retested/denied 先例）。
- WHEN 未审批报价请求签发相关读操作
  THEN GET verify（dashboard:view）返回 {"valid":false,"reason":"not_issued"}——**未经审批不可签发**（红线）。
- WHEN 签发后重复 issue
  THEN 状态机拒绝（IllegalTransition→422）；零计量零状态变更（幂等保护，防刷口径）。

## S7 签名失效与费率卡 bump（FR-A05"费率卡变更令已签发报价签名失效"+回流验收题）

- WHEN GET /factory/api/quotes/{id}/verify（dashboard:view）
  THEN 验签三态：status=issued ∧ 签名重算一致 ∧ rate_card_version==latest_published → {"valid":true}；签名重算不一致→{"valid":false,"reason":"signature_mismatch"}；rate_card_version≠latest_published→{"valid":false,"reason":"rate_card_superseded"}（**旧口径不得继续对外承诺**）；status=draft→not_issued（S6）。
- WHEN POST /factory/api/quotes/{id}/outcome（quote:write）
  THEN 回流 factory_quote_outcomes 行（quote_id 唯一；won bool/reason/actual_minutes/actual_yield/recorded_by/recorded_at=注入钟）+审计 1 行 cpq_event(event="outcome_recorded")——**回流不自动改费率卡**（费率卡变更加人工治理动作）；同 quote 重复回流=覆盖更新（一次回访一次事实修正，行数不涨）。
- WHEN 回流验收题（机器判据）
  THEN 「回流一次实际工时→费率卡版本 bump→旧报价签名失效可复现」：对 v1.0 签发的报价回流 actual_minutes→publish v1.1（人工治理动作，knowledge:manage）→旧报价 verify=rate_card_superseded——accept 检查⑥端到端亲测（FR-A05 验收列候选升级机器判据）。

## S8 解释页（FR-A05 解释链一等公民；展示口径=本 spec 细化落点）

- WHEN GET /factory/api/quotes/{id}/explanation（dashboard:view）
  THEN JSON：逐层数组每层含 {layer,name,amount_cents,公式回放（输入值逐项）,refs:{rate_card_version,hours_source,process_card}}+历史报价引用（同零件 issued 报价 id 列表）+费率卡版本+总价——**逐层下钻可达**（费率卡版本→rate-cards 行可查；工时定额来源→工序/设备行可查；工艺卡引用→knowledge KB 可查或 null 留空不猜）。
- WHEN GET /factory/api/quotes/{id}/explanation/page（dashboard:view）
  THEN HTML 页（widget 内联 HTML 先例形态）：同数据渲染+页首"合成演示数据"标注（铁律 1 界面全覆盖）+"可发客户的解释页"形态；draft 报价可看解释页但页首明示"草稿未签发"。
- WHEN 数字出现
  THEN 全部来自成本引擎存储层（PRD §9 输出校验语义：报价数字必须来自成本引擎而非模型生成；本片零模型调用=结构性满足）。

## S9 F-08 计量接线（D-A2 解除=方案 B 双事件；底座 F-08 验收口径）

- WHEN A chat 判定 resolved（pack intent 命中 或 RAG 答出）
  THEN 审计 received→judged→(retrieved)→**metered**（detail={"event_type":"resolution"}，B 同款形状）恰 3/4 行；record_event(db, request_id, session_id, "resolution", now)；响应 body billable=true；trace 主 span 投影==审计步序（metered 主 span 收尾，B 同款）。
- WHEN A chat 判定 escalated（含 block）/unresolved（RAG 拒答）/denied
  THEN 行为逐位不变：received→judged→(retrieved)→responded / denied 单行——**恒无 metered 行**（F-08 判定联动：只有 resolved 进计量；escalated 计量行数算术零改动）。
- WHEN 报价签发成功（S6）
  THEN metered 行 detail={"event_type":"quote_issued"}（metered 形状零改动、事件类型值域加值=加法演进）；快估/询盘/草稿/publish/outcome 操作**不产生计量行**（可计费事件=判定+签发两类，方案 B 口径）。
- WHEN meter.py（base/billing/meter.py）
  THEN 事件类型白名单 `BILLABLE_EVENT_TYPES=("resolution","quote_issued")` 加法演进（**BILLABLE_EVENT_TYPE 单值常量保留不动**，B 消费面零 diff）；非白名单事件类型照旧静默忽略；B 侧 recompute/statement/closure 零改动（A 租户库独立，quote_issued 行不入 B 对账单——分库隔离结构性保证）。
- WHEN A 侧重算器 apps/factory/recompute.py
  THEN 同构独立实现（**零宿主产品域 import**，环禁令）：从 audit.jsonl 数本租户 metered 行按 event_type 分组计数；对拍测试=与 apps.service.recompute 同一 A 形态 audit fixture（每 judged resolved 恰 1 行 metered）上 resolution 计数全等（judge_lite 同构先例；B 侧 24h 认账窗=FR-B09 语义不在对拍域）；对账验收=审计 metered 行数（按 event_type）==billable_events 表行数（按 event_type）**误差 0**（F-08 验收"可计费事件数=判定/签发记录重算数"）。
- WHEN 影子模式
  THEN A 侧不接线（tenant_config.shadow_mode=B 侧消费列）——A chat 计量无影子分支，诚实矩阵登记。
- WHEN cpq_event 审计行（新 step，契约 §6 第 11 例随变更单登记）
  THEN detail={"event":"quote_created|quote_issued|rate_card_published|outcome_recorded","quote_id":<Q-…|null>,"rate_card_version":<v…|null>,"from":<…|null>,"to":<…|null>}；session_id=null（报价操作无会话，retested 先例）；每状态变更操作恰 1 行；**不写 trace**（retested 先例口径；verify_traces 取证纪律=runner 清场后执行，0013 课三）。

## S10 通用

- pytest 全量（B 侧零回归+A 新测试族全绿）+gate **28 项**（27→28，accept_a4_cpq 入列）+run_eval_factory 60/60 ×2（步序分支后三指标不变，#19 分母纪律）+run_eval（B）60/60 ×2+十一验收 11/11。
- grep 守恒判据：judge_lite.py 对 a-m3-signoff 零 diff+machining pack 零 diff+B 三角色矩阵行零 diff（test_factory_rbac 字面断言不变）+apps/factory 零 datetime.now（时钟注入走 base/clock）+零宿主产品域 import（recompute/quotes 同构独立实现）。
- base __version__=1.2.0（RBAC 加行+meter 白名单加值，加法演进，变更单③授权+两侧消费者契约测试 PASS+test_base_version 同步）；**零新增第三方依赖**（stdlib+Decimal/fastapi 既有）；零网络出站（check_network 零改动，新脚本白名单登记随变更单）。
- 合成标注：本体/报价/费率卡/询盘全表 synthetic=1+解释页 HTML+manifest+诚实矩阵 ≥5 行（必含桩话术行）；check_doc_numbers 真值⑤=28（白名单 gate 总数行同步）。
