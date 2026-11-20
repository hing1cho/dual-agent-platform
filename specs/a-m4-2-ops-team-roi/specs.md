# Specs — A M4-2 行为规格（WHEN-THEN）

> 审计第一段逐条核验本文件。判定逻辑零改动贯穿全部条目（judge_lite/四级铁律/chat 路径/B 侧零触碰）；新增均为独立链路（工单/团队/看板）。

## S1 maintenance pack（F-13 异构再证）

- WHEN `apps/factory/packs/maintenance.json`@1.0.0 经 base 加载器载入
  THEN schema v1 校验通过、platform=factory、escalation_keywords/block_keywords/intents/fallback_answer 槽位齐全、**无成本模型槽位**（异构=工单域不触 costing）；E6 错装（platform=service）拒载反题亲测。
- WHEN 新增 pack 与种子数据后跑控制面哈希检查
  THEN 控制面代码/manifest 哈希不变（F-13 硬验收：只加包+数据）；machining pack 行为零回归。

## S2 设备工单状态机（FR-A12；apps/factory/workorder.py）

- WHEN 工单创建（POST /factory/api/workorders，workorder:manage）
  THEN MW-<租户号>-<序号> ID（契约 §1 精神，与 A M3 WO- 补录单不撞）；status=reported；必填 equipment_id/fault_desc；检索驱动处置建议（search_factory 单语句谓词复用，带引用 doc_id/version/seq/process）——**无依据=拒答+自动建补录工单**（A M3 replenish 机制复用，不编造处置）。
- WHEN 处置确认（POST .../{id}/confirm-fix）
  THEN reported/diagnosed→fix_confirmed；处置摘要必填（后续回填素材）。
- WHEN 回访办结（POST .../{id}/close-visit）
  THEN fix_confirmed→closed **两步门**：未 fix_confirmed 的工单直接 close=422 IllegalTransition（缺处置确认不闭合）；closed 工单携带 closed_at（时钟注入）。
- WHEN 状态机任意迁移
  THEN 纯函数 reducer 穷举测试（合法迁移表+全部非法迁移 422）+时钟注入零系统取时（apps/factory 零 datetime.now 判据延续）；跨租户/不存在=404 逐字节；越权=403+denied 1 行。
- WHEN 预测性维护语义
  THEN 不做（IoT/寿命预测显式排除，诚实矩阵登记）。

## S3 办结回填走治理（#4 结构化进本体）

- WHEN 工单 closed
  THEN 回填素材=处置记录结构化 dict（equipment_id/故障模式/处置摘要/工单引用）；POST .../{id}/backfill（workorder:manage）→ 经 knowledge 版本链创建新文档版本（**draft 态**，metadata 携带 equipment/fault_mode）→publish 后同故障检索命中该记录（飞轮闭环：回填前检索不命中→回填发布后命中，accept 亲测双态）。
- WHEN 回填未 publish
  THEN draft 零召回（base 机制）；治理链外直接写知识=禁止（无旁路端点）。

## S4 报价小组编排（FR-A18；apps/factory/team.py）

- WHEN POST /factory/api/team/quote-run（quote:write 发起；body=询盘/图纸输入）
  THEN 顺序编排四站：解析员（parse.py→零件特征 dict）→成本核算员（costing.py 五层+费率卡版本；**难档 refused=编排终止**，响应如实 refused 原因，不给假数）→合规审查员（规则校验：价格承诺字段非空/权限边界=快估不进签发/费率卡版本在位）→**人类审批人（编排终点=draft 报价+待审提示，不调用 issue_quote）**。
- WHEN 每站交接
  THEN 审计恰 1 行 step=`team_handover`（session_id=null，detail={run_id,from_role,to_role,stage,quote_id|null}）+trace 子 span `team:<role>` 全留痕；**主 span 投影==审计 team_handover 序列**（可回放）；TR- 前缀 run_id（契约 §1）。
- WHEN 人类签发
  THEN 仍走既有 POST 报价审批（quote:approve=approver token）——**编排 service 身份不含 quote:approve=结构性不可绕过**（铁律 7）；编排产出 draft 未审批不可签发（S6 签发红线复用）。
- WHEN 团队产出核对
  THEN 五层金额与独立 costing 调用（同输入直调）**逐层全等误差 0**（accept 对拍）；rule 轨=主验收轨（恒可用，gate 29 无 key 全绿）。
- WHEN model 轨启用（决策点 2 双轨；解析员特征抽取草稿/合规审查说明两站）
  THEN 经 base gateway（F-02 全套复用：两档/降级留痕 degraded=true+原因/成本归因 calls.jsonl）；**role prompt 进版本库**（apps/factory/roles/*.md，不进代码字符串——12-factor 拥有提示词）；model 输出经规则校验器（枚举/格式/非空）才入库，**不触碰金额/签发判定**（核算员恒确定性=F-05：五层金额/签名只用 costing 输出）；双口径并记（rule/model 结果同 run 内并列+口径标注，铁律 9"非模型判定"标注在 rule 轨延续）。
- WHEN 余额预检（model 轨验收前置）
  THEN 执行侧 1 次轻量调用探活：200=双轨出数（实测带 n，阈值 #21 provisional）；402/网络不可达=**挂起登记降级 rule 轨**（M4F1 D-env 先例：机制就绪+留痕，不阻塞主批验收）；无 key（MODEL_API_KEY 未设）=降级 rule（reason=key_ref_unset，既有语义）。
- WHEN model 轨降级发生
  THEN degraded=true+原因码 trace/审计留痕不静默（B-S6 先例）；不得以 model 输出冒充 rule 轨验收结果（两口径分列）。

## S5 ROI 看板（FR-A08；apps/factory/roi.py+routers/roi.py）

- WHEN GET /factory/api/roi（dashboard:view，本租户谓词）
  THEN 四指标+口径文档同源返回：①报价端到端时效中位（INQ created→quote issued；**未签发按观察窗上限截尾**）+**签发率同屏**（防放弃难单刷时效）；②报价采纳率=未修改直接签发÷草稿总数（"未修改"=金额与工艺路线字段零改动，措辞不计）；③拒答率=refused chat÷chat 总请求（**runtime 口径，文档注明与评测口径 #19 两口径并记不互算**，0011 课一）；④知识命中率=**挂起输出**（分母=剔除应拒答题，依赖 G-A60 标注——"挂起待标注，不填估计值"，#8 先例）。
- WHEN 看板数与底层日志对账
  THEN 全指标由重算推导（billable_events/quotes/inquiries/audit 行重算），accept 检查对账误差 0 亲测；每指标带 n/分母定义/时间窗/来源（口径文档端点同源，B-S11 先例）。
- WHEN HTML 渲染
  THEN string.Template 薄层（ADR-007）+页首"合成演示数据"+draft/截尾口径在页内明示。

## S6 base v1.3.0（决策点 1；RBAC 加行）

- WHEN `from base import __version__`
  THEN =="1.3.0"；RBAC 加行 **workorder:manage**（knowledge_engineer+admin；approver/svc 不持）——加法演进（A M4-1 先例）；两侧消费者契约测试全绿（tests/contract 9+ 测）+B 三角色行零 diff+底座冻结记录追加 v1.3 条目（变更内容/日期/变更单号）。
- WHEN B 侧全量 pytest
  THEN 零回归（B workorder 无消费=零影响）。

## S7 gate 29 与通用

- WHEN `scripts/accept_a4_2.py`（EXPECTED_CHECKS=9）
  THEN ①maintenance pack 加载+错装拒载+控制面哈希不变 ②工单状态机穷举+双步办结反题 ③回填治理链+回填前/后检索双态 ④检索处置带引用+无依据拒答转补录 ⑤团队交接留痕投影对账 ⑥不可绕过人类签发（draft 终点+issue 需 approver）⑦团队产出 vs 独立 costing 对拍误差 0+难档终止 ⑧ROI 四指标对账误差 0+截尾+挂起如实 ⑨RBAC 越权矩阵+judge_lite 零 diff。
- WHEN 全量回归
  THEN pytest 全量（B 零回归+A 新族）+gate 29 ALL PASS ×2+run_eval_factory 60/60 ×2+run_eval 60/60 ×2+十一验收+grep 三条（apps/factory 零 datetime.now/零宿主域 import/base 零 apps import）+judge_lite/pack 零 diff+check_deps 零新增（零新第三方依赖）+check_network（零出站）+合成标注（种子/看板/解释页全覆盖）+check_doc_numbers 真值=29。
