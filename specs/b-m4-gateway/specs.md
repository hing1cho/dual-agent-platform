# Specs — B M1 切片 4 行为规格（WHEN-THEN）

> 审计第一段（规格符合性）逐条核验本文件。每条附验证方式。
> 本切片**判定逻辑零改动**：四级判定铁律 escalation→block→intent→fallback 仍由规则 judge 承担，任何用例不得出现"模型参与判定"。

## S1 网关统一入口与替身回归

- WHEN `gateway_mode="rule_stand_in"`（种子默认）
  THEN /api/chat 行为与 B-S3 签收态**逐字一致**：响应形状（mode="rule_stand_in"）、审计 3 行不变式、trace gateway span（usage/cost null）、既有三验收脚本与 run_eval 全绿。
- WHEN 应用代码调用网关
  THEN 唯一入口=`base/gateway/gateway.py`；apps 层不直接 import LiteLLM（模型切换不改业务代码，F-02）。
  验证：全量 pytest + 三验收脚本 + accept_gateway 检查 1。

## S2 mock 模型端点（零 key、零真实出站）

- WHEN `scripts/mock_model_server.py` 启动（默认 127.0.0.1:8001）
  THEN 提供 OpenAI 兼容 `POST /v1/chat/completions`：确定性回复（含"合成演示数据"字样）+ 确定性 usage（prompt/completion tokens 由输入长度派生）；仅监听 127.0.0.1；**无 key 校验之外不接收任何真实凭据，代码中无真实云端点 URL**。
- WHEN 测试/验收脚本需要 mock 端点
  THEN 由脚本 subprocess 自起自停（端口占用报错不换端口，try/finally 杀进程，同 accept_skeleton 规则）。
  验证：tests/test_gateway.py + accept_gateway 全程。

## S3 租户级两档配置

- WHEN platform.db 含 `tenant_config` 表（design §1 DDL）且种子默认两租户 `gateway_mode="rule_stand_in"`、两档 base_url=mock 端点、`api_key_ref="MODEL_API_KEY"`（**环境变量名引用，非值**）、rate_limit_rps=5
  THEN 网关按登录租户读取其配置；配置优先级：环境变量 > 租户配置 > 场景包默认 > 代码默认（契约 §5）。
- WHEN 任一配置读取
  THEN key 的值只从 `MODEL_API_KEY` 环境变量读取（未设置=不可用 model 模式，降级路径而非报错崩溃）；任何 key 值不落库/落文件/落日志（check_secrets 绿）。
  验证：tests/test_gateway.py + accept_gateway 检查 3/8。

## S4 model 模式答案生成

- WHEN 租户 `gateway_mode="model"` 且 mock 端点可达
  THEN /api/chat 走网关：判定仍由规则 judge 完成（status/intent 与 stand_in 模式一致）；resolved 意图答案经 fast 档端点生成（LiteLLM 调用），响应 `mode="model"`、`answer_source`（trace 行级）="model"；answer 含"合成演示数据"标注（mock 回复模板自带）。
- WHEN model 模式下命中 escalation/block/fallback（非 resolved）
  THEN 行为与 stand_in 模式逐字一致（不调模型——非 resolved 不经答案生成）；trace gateway span 记 `mode="model"` 但未发起调用的情形如实标注（`model:null`、`degraded:false`）。
- WHEN model 调用成功
  THEN trace gateway span 填实：`usage:{prompt_tokens:N1, completion_tokens:N2}`、`cost_cents:<整数分>`、`model:<档位名>`；`logs/calls.jsonl` 恰增 1 行（design §3 形状）。
  验证：tests/test_gateway.py + accept_gateway 检查 2。

## S5 降级链（不静默）

- WHEN model 模式且 fast 档调用失败（端点不可达/超时/错误响应）
  THEN 依次降级：fast → quality 档 → rule_stand_in；最终答案可交付（quality 成功=mode="model" degraded=true degrade_reason 记 fast 档失败码；全败=mode="rule_stand_in"、degraded=true、degrade_reason="E_UPSTREAM_MODEL"、answer=规则替身答案）。
- WHEN 发生任何降级
  THEN trace gateway span `degraded=true` + `degrade_reason=<码>`；**degraded 请求的降级事实必须留痕，不许静默回退**（契约 §2 规则行）。
- WHEN 降级后请求仍为 resolved（规则判定不受影响）
  THEN 计量语义与 stand_in 模式一致（degraded 不影响 billable——计费口径属 F-08，本切片不改）。
  验证：tests/test_gateway.py（端点指不存在端口/中途杀 mock 进程）+ accept_gateway 检查 4。

## S6 租户级限流

- WHEN 同租户请求速率超过 rate_limit_rps
  THEN 429 `E_RATE_LIMIT` 统一包络；429 不写审计、不写 trace（与 422 同口径：非安全事件且未完成判定）。
- WHEN 两租户配置不同 rps
  THEN 限流计数相互独立（tenant1 触发限流不影响 tenant2）。
  验证：tests/test_gateway.py + accept_gateway 检查 5。

## S7 成本归因与报表（F-02 ≤5%）

- WHEN 任一 model 调用完成
  THEN `logs/calls.jsonl` 记录 `{ts, request_id, tenant_id, function, tier, model, prompt_tokens, completion_tokens, cost_cents}`；function=当前调用场景标签（本切片恒 "chat"）；cost_cents=整数分（契约 §4；单价表为合成演示值，design §3）。
- WHEN `python3 scripts/cost_report.py`（参数：--tenant 可选）
  THEN 按 租户/功能 聚合输出调用数、token 数、成本分；**报表总额 vs calls.jsonl 重算总额误差 ≤5%**（确定性实现下应为 0%；实测值入 RETURN，不改阈值基线表——C04）；报表头含"合成演示数据"标注。
- WHEN stand_in 模式请求
  THEN 不产生 calls 行（无调用无成本）；成本归因骨架字段在 trace 中保持 null。
  验证：tests/test_gateway.py + accept_gateway 检查 6。

## S8 租户配置互不影响

- WHEN tenant1=model 模式、tenant2=rule_stand_in（种子直改库模拟）
  THEN 两租户请求各自按自己配置执行；tenant1 改 base_url 不影响 tenant2 的响应与审计/trace/calls 行为。
- WHEN 限流触发
  THEN 仅触发租户被限（S6 独立性）。
  验证：tests/test_gateway.py + accept_gateway 检查 7。

## S9 既有检查迁移与诚实矩阵（不削弱）

- WHEN 本切片改动依赖（新增 litellm 及传递依赖）
  THEN `requirements.txt`/`requirements-dev.txt`/`requirements.lock.txt` 经 pip freeze 更新（仅限授权任务 T12）；许可证=MIT 核心（开源复用清单 F-02 行），不碰 enterprise 目录；check_deps 绿。
- WHEN 本切片改动 check_network 白名单
  THEN 仅允许追加：`base/gateway/gateway.py`（经 LiteLLM 出站至租户配置的 127.0.0.1 mock 端点）与 `scripts/mock_model_server.py`（本机监听）；**不得出现任何真实云端点 URL 或非 127.0.0.1 出站**；白名单更新仅限授权任务 T12。
- WHEN 切片完成
  THEN IMPLEMENTATION_STATUS.md：F-02 行改"已实现（Demo mock 口径）"+ 边界（真模型待 key/路由阈值 #6 未冻结/配置管理直改库无端点/One-API 裁决记录见 ADR-006）；FR-B04 行"桩（网关通道已通，答案生成经 mock，判定仍规则）"据实；其余行据实。
  验证：抽查 ≥5 行与代码实况一致（必含 F-02 行与边界行）；gate.sh 17 项全 PASS。
