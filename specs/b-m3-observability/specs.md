# Specs — B M1 切片 3 行为规格（WHEN-THEN）

> 审计第一段（规格符合性）逐条核验本文件。每条附验证方式。
> trace 行/span 形状以横切契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02 为唯一口径，本文件不重复定义字段清单。

## S1 trace 记录生成（成功判定路径）

- WHEN 一次 /api/chat 成功完成判定（received→judged→metered/responded）
  THEN `logs/trace.jsonl` 恰新增 **1 行**：行级 `{ts, request_id, tenant_id, session_id, answer_source:"rule_stand_in", spans:[…]}`；
  **主 span 投影**（过滤 `name` 含 `:` 的子 span）的 step 序列与该 request_id 的审计 step 序列**逐元素相等**（received → judged → metered/responded）。
- WHEN status=resolved
  THEN spans 末端为 metered；WHEN escalated/unresolved THEN 末端为 responded。
- WHEN 请求为 422（空 text）或 404(E_TENANT_UNKNOWN)
  THEN 不写 trace 也不写审计（与 C02 口径一致，两侧集合仍相等）。
  验证：tests/test_trace.py + tests/test_trace_api.py + accept_observability 检查 1/3。

## S2 判定依据回溯（judge 子 span）

- WHEN judge 执行
  THEN trace 包含 judge 子 spans（`name ∈ judge:escalation|judge:block|judge:intent|judge:fallback`），每个子 span detail=`{"hit": <bool>, "keyword": <命中词或null>, "intent": <意图名或null>}`。
- WHEN 文本命中包级 block_keywords（如"我要退这个已拆封的商品"）
  THEN trace 可见 `judge:block` span 且 `detail.hit=true`、`detail.keyword` 为命中词；`judged` span detail.intent=null；**判定结果与既有行为逐字一致（本切片不触碰 judge 逻辑）**。
- WHEN 文本命中 escalation 词
  THEN `judge:escalation` span `hit=true`，且不再出现 `judge:block/judge:intent` 的命中 span（四级顺序在 trace 中可见：后续层 span 标 `hit=false` 或不产生——以 design 实现为准，但**不得显示为命中**）。
- WHEN 场景包版本参与判定
  THEN judged span detail 含 `pack_version` 字段（取场景包 `scenario`+文件 hash 前 8 位，design 定义）。
  验证：tests/test_trace.py 对抗用例（block/escalation/intent/fallback 各一）+ accept_observability 检查 2。

## S3 成本归因骨架（gateway span，B-S4 填实）

- WHEN 任一成功判定请求
  THEN spans 含恰 1 个 gateway span（`name="gateway:stand_in"`），detail 按 C02 形状：`mode:"rule_stand_in"`、`model:null`、`degraded:false`、`degrade_reason:null`、`usage:{prompt_tokens:null, completion_tokens:null}`、`cost_cents:null`。
- 行级 `answer_source` 恒为 `"rule_stand_in"`（B-S3 阶段；B-S4 起 model 可取）。
  验证：tests/test_trace.py + accept_observability 检查 8。

## S4 denied 拒绝路径 trace

- WHEN 请求被 401 / 403 / E_CROSS_TENANT 拒绝
  THEN 写 1 行 denied 审计 **且** 写 1 行 trace（单 span：`{step:"denied", name:"denied", status:"denied", detail: 同审计 denied detail}`）；两侧 request_id 集合仍相等。
- WHEN 请求成功
  THEN trace 无 denied span（审计 3 行不变式与 trace 对应关系均不变）。
  验证：tests/test_trace_api.py + accept_observability 检查 4。

## S5 trace ↔ 审计对账（verify_traces.py）

- WHEN `python3 scripts/verify_traces.py`（默认 logs/ 下两文件，参数可指定路径）
  THEN 逐 request_id 校验：①两侧集合相等；②spans step 序列 == 审计 step 序列；③行级字段齐全（C02 形状）。全过 exit 0，任一违例 exit 1 并输出违例 request_id 与原因。
- WHEN trace 文件被篡改（删 span / 改 step 序列 / 改 request_id / 删行）
  THEN verify_traces 红（退出码非 0），定位到被篡改 request_id。
- 脚本仅用标准库，可脱离服务进程独立运行（对账口径与 G3 verify_export 同精神，不依赖仓库模块 import 业务代码）。
  验证：accept_observability 检查 6/7（绿 + 篡改反向红）。

## S6 trace 查询端点

- WHEN 携带 `dashboard:view` 权限的有效 token 调用 `GET /api/trace/{request_id}`，且该 trace 属本租户
  THEN 200 返回完整 trace 行 JSON（含 spans）。
- WHEN 该 request_id 属他租户或不存在
  THEN 404 `E_CROSS_TENANT`，两响应体逐字节一致（存在性不泄漏，同切片 2 S4 模式）+ 1 行 denied 审计。
- WHEN 无 token / 无 dashboard:view 权限（viewer×本端点=viewer 有 dashboard:view？——**viewer 有 dashboard:view（切片 2 矩阵），故 viewer 可查本租户 trace；service account 无权限**）
  THEN 401/403 按矩阵 + denied 审计。
  验证：tests/test_trace_api.py + accept_observability 检查 5。

## S7 既有检查迁移（不削弱）

- WHEN 本切片改动 export_audit.py / verify_export.py 的输入兼容面
  THEN 断言强度只增不减；审计 3 行不变式、denied 1 行规则、3 行不变式相关的 recompute 逻辑**零改动**。
- WHEN accept_skeleton.py / accept_tenant.py / run_eval.py 运行
  THEN 全部保持既有项数与语义全绿（11/8/60）；若 trace 埋点导致任何既有断言失败 → 修复实现，不迁就（停止条件④）。
- `logs/trace.jsonl` 属运行时产物：gitignore 覆盖（logs/ 已忽略）；retention-policy.md 增补 trace 留存条目（同审计 ≥6 个月口径，Demo=策略文档承诺）。
  验证：全量 pytest + 两验收脚本连跑两次一致 + gate.sh 16 项。

## S8 诚实矩阵与标注

- WHEN 切片完成
  THEN IMPLEMENTATION_STATUS.md：F-06 行改"已实现（Demo 薄层）"+ 边界标注（无 Langfuse（C01 改判，仅生产参考）/无哈希链（Demo 口径=append-only+对账）/无告警/**"检索片段+模型调用"回溯：检索待 F-03、模型调用待 B-S4，本切片回溯到规则步骤与判定依据**）；其余行据实；A 产品段仍全"未做"。
  验证：抽查 ≥5 行与代码实况一致（必含 F-06 行与边界标注行）。
