# Specs — B M2 切片 6 行为规格（WHEN-THEN）

## S1 安全层铁律（模型零参与）

- WHEN 任一请求进入判定
  THEN escalation/block 关键词层**先于**三段式路由执行，实现为规则匹配——模型零参与（结构断言：安全层模块不 import 网关/litellm）。
- WHEN mode=model 下命中安全层
  THEN 行为与 stand_in 逐字一致（escalated+对应话术，不调模型）。
  验证：tests/test_dialogue_safety.py + accept_dialogue 检查 3。

## S2 三段式路由（FR-B03）

- WHEN 路由器处理请求（安全层未命中后）
  THEN 输出 `{segment: faq|rag|task, confidence}`：
  - 段1 faq：FTS 检索 FAQ chunk 命中且 score 达置信阈值 → **FAQ 直答**（chunk 内容引用渲染，数字经核验/溯源）；
  - 段2 rag：知识检索命中非 FAQ（政策/通用）→ **RAG 回答**（mode=model 时模型基于检索片段生成带依据回答；**答案中的数字必须来自检索片段/系统核验**——validate 溯源失败→降级不静默）；
  - 段3 task：任务型/售后流程 → 既有四级判定链路（订单/商品核验回答，本切片语义不变）。
- WHEN 路由置信 < 低置信阈值
  THEN **兜底**：fallback 文案（拒答+已记录，转人工提示），不硬答、不计费。
- WHEN mode=rule_stand_in（离线模式保留）
  THEN 路由退化规则版（关键词匹配三段式），行为标"非模型判定"（铁律 9）；既有全部测试/验收零回归。
  验证：tests/test_dialogue_router.py + accept_dialogue 检查 1/2。

## S3 合成订单服务（FR-B04 数字核验）

- WHEN 段2/段3 答案含数字类内容（价格/库存/订单状态/金额）
  THEN 数值唯一来源=`base/orders/service.py` 核验服务（verify_order/verify_product 查租户库，纯函数）——模型生成数值**禁止出现在答案**：validate_numbers 的 sources 扩展为核验服务返回值集合，失败→降级 fallback。
- WHEN 评测集数字类回答比对源系统
  THEN **一致率 100%**（评测集口径，Demo=合成回放替代，PRD-B 验收分级标注）。
- WHEN 订单不存在/核验失败
  THEN 不编造：回答"未查到该订单"+转人工提示，不输出猜测数值。
  验证：tests/test_orders_service.py + accept_dialogue 检查 4/5。

## S4 路由评测（阈值 #9 出口实测）

- WHEN 路由评测集（data/eval 60 条，期望三态/意图已有）跑三段式路由
  THEN 准确率 ≥90%（分母=评测集条数，口径=FR-B03 行）；实测值入 RETURN，C04 登记阈值 #9（provisional→B-S9 复冻）。
- WHEN mode=rule_stand_in 路由
  THEN 同集实测并报（对照值，标注非模型判定）。
  验证：scripts/accept_dialogue 内嵌路由评测 + 报告。

## S5 网关与降级（复用 B-S4）

- WHEN mode=model 且模型调用失败/超时
  THEN 降级链（fast→quality→rule_stand_in）+ degraded=true 留痕（复用既有机制零改动）；降级后的答案仍走数字核验/PII 脱敏管线。
- WHEN 强档时延贴近超时（key 轨遗留观察项）
  THEN 实测记录进 ADR-006 附录（不调超时常量——变更需另议）。
  验证：tests/test_dialogue_router.py 降级用例。

## S6 gate 用例 20 与诚实矩阵

- gate.sh 用例 20=accept_dialogue（授权任务）；诚实矩阵 FR-B03/04 行"已实现（Demo 口径）"+边界（**生产每周抽检 ≥5%=设计目标未经验证**——PRD-B 验收分级如实标注；多轮上下文/流式未做）。
  验证：gate 20 项 ALL PASS；抽查 ≥5 行。
