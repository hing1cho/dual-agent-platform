# Design — B M1 切片 4 技术设计

> 执行者按本文件落地，不得自行变更契约；发现设计问题→停下报告（tasks.md 停止条件）。
> 依赖白名单（本切片唯一新增）：`litellm`（MIT 核心，开源复用清单 F-02 行）及其 pip 传递依赖；其余全标准库 + 既有 fastapi/uvicorn/pytest。litellm 装不上或与 Python 3.15 不兼容 → 停止条件①，不得自换 One-API（那属 ADR 裁决权，交回计划会话）。

## 1. 租户网关配置（platform.db 增表）

```sql
tenant_config(tenant_id TEXT PK, gateway_mode TEXT,        -- "rule_stand_in" | "model"
              fast_base_url TEXT, quality_base_url TEXT,    -- mock= http://127.0.0.1:8001/v1
              api_key_ref TEXT,                             -- 环境变量名（如 MODEL_API_KEY），永不存值
              rate_limit_rps INTEGER, updated_at TEXT)
```

- 种子默认（逐字）：两租户均 `rule_stand_in` / fast=quality=mock 端点 / `MODEL_API_KEY` / rps=5。
- 优先级（契约 §5）：环境变量 > 租户配置 > 场景包默认 > 代码默认；本切片落地范围=租户配置层与环境变量 key 值读取，其余层级沿用现状。
- **无配置管理端点/UI**：测试与验收直改 platform.db（UPDATE tenant_config），诚实矩阵标注"Demo 直改库"。
- model 模式前置条件：`api_key_ref` 指向的环境变量**必须存在**（mock 场景值任意非空，如 `MOCK-NO-KEY`——非真实凭据；check_secrets 允许该固定演示值，必要时更新 `scripts/secrets_scan_allowlist.txt` 并说明，仅限授权任务 T12）。未设置 → 该租户 model 模式按 S5 降级路径处理（reason=`key_ref_unset`），不得崩溃。

## 2. 网关模块（base/gateway/gateway.py，新增；stub.py 保留）

```python
def reply(request_id, tenant_id, config, text, pack, db, trace=None)
    -> {status, answer, intent, mode, degraded, model, degrade_reason}
```

- 判定仍调 `apps.service.judge.judge`（规则，零改动）；**仅 resolved 意图答案**在 model 模式下经模型生成：
  - prompt=意图 answer_template 原文+订单/商品字段值（数据仍查库，禁止硬编码）；LiteLLM `completion(model="openai/<tier>", api_base=<tenant 配置>, api_key=<env 值>, metadata={"tenant_id","function":"chat","request_id"})`。
  - 降级链：fast → quality → rule_stand_in（design §3 拓扑）；最终答案恒可交付。
- mode=rule_stand_in：完全委托 `base/gateway/stub.py`（零行为差异，S1 回归保护）。
- 限流：模块内每租户滑动窗口计数（内存字典，进程生命周期）；超限抛 `RateLimitError` → main.py 转 429 包络。计数在**判定之前**（省算力）；限流触发不写审计/trace（S6 口径）。
- LiteLLM import 放函数体内懒加载（stand_in 模式零加载，对齐 stub.py 先例；也让既有测试在 litellm 缺席时仍可跑——但 litellm 已进 requirements，此为防御性设计，非 skip 通道）。

## 3. mock 模型端点与调用日志

- `scripts/mock_model_server.py`（标准库 http.server，无第三方）：
  - `POST /v1/chat/completions`：回复 `"MOCK-REPLY: <用户消息前 40 字符>（合成演示数据，mock 端点，非真实模型）"`；usage 确定性：`prompt_tokens=len(prompt 字符)`、`completion_tokens=17`；响应含 `"synthetic": true`。
  - 单价表（合成演示值，写死在本文件头部常量并注明）：fast=`1 分/1000 prompt token + 2 分/1000 completion token`；quality=4 倍。`cost_cents` 整数分向上取整（整数分纪律，契约 §4）。
- 调用日志 `logs/calls.jsonl`（specs.md S7 形状，逐字）：每成功 model 调用恰 1 行；append-only；logs/ 已 gitignore。
- `scripts/cost_report.py`：仅标准库；按租户/功能聚合（调用数/token/成本分）；表头打印"合成演示数据"；输出与重算误差应为 0%，判据 ≤5%（F-02）。

## 4. main.py 接入（装配层，业务逻辑不动）

- chat 端点：读 tenant_config → 调 `gateway.reply`；RateLimitError → 429；响应体 `mode` 字段取网关实际模式（stand_in 时仍恒 "rule_stand_in"）。
- trace gateway span 填实：B-S3 骨架值的 null 字段按实际调用填（usage/cost_cents/model/degraded/degrade_reason）；stand_in 请求保持 null。spans 顺序与主 span 投影不变式**零改动**（契约 §6）。
- 审计 3 行不变式零改动；judge 调用与 hits 映射零改动。
- `answer_source`：行级随网关模式（"rule_stand_in"/"model"）。

## 5. 降级与可测性

- 降级决策写成**纯函数** `decide_chain(config, key_available) -> [tier, ...]`（TDD，PLAYBOOK §6）：fast→quality→stand_in；key 未设 → 首项即 stand_in（reason=key_ref_unset）。
- 测试注入故障：测试内将 tenant base_url 指向不存在端口（127.0.0.1:9）或测试中杀 mock 子进程——不引入故障注入框架。
- 超时：LiteLLM 调用设显式短超时（如 5s，常量注明）；降级链总时长有界。

## 6. ADR-006（demo/docs/adr/ADR-006-模型网关.md）

- 按 M0 方案 §5 模板逐项填写：候选 LiteLLM（pip 实测）vs One-API（文档+架构评估：Go 常驻进程+自带 SQL/管理面，与每租户 SQLite/进程内库模式冲突；本机无 Docker 不影响 Go 二进制本身，但独立进程=部署面扩大）。
- 实测表：mock 端点下 路由/降级/限流/成本归因误差/租户配置隔离 各指标带 n（用例数）；裁决规则命中记录（M0 方案 §1 ADR-06 行：归因误差≤5% 且降级留痕完整者胜；提案倾向 LiteLLM）。
- 状态=已冻结（Demo 口径，mock；真端点校准待 key 显式挂起）；后果=依赖 litellm 锁版本、B-S6/M0 复用本网关。

## 7. accept_gateway.py（scripts/，EXPECTED_CHECKS=8）

- 执行规则沿用 accept_skeleton §9 + mock 端点子进程管理（自起自停/端口占用报错/try/finally）；步骤 0 重建种子+清空 logs/（audit/trace/calls）。
- 检查项：
  1. 默认 stand_in 回归：/api/chat 行为与 B-S3 一致（mode="rule_stand_in"，审计 3 行，trace 骨架 null）；
  2. tenant_config 改 model（直改库）+ mock 端点起 → mode="model"、answer 含"合成演示数据"、calls.jsonl 1 行、trace usage/cost 填实；
  3. 判定铁律不变：model 模式下 block 命中请求仍 escalated+block_answer（不调模型，calls 0 行）；
  4. 降级链：base_url 指不存在端口 → degraded=true、answer=规则替身、degrade_reason="E_UPSTREAM_MODEL"、响应可交付；
  5. 限流：超 rps → 429 E_RATE_LIMIT 包络；另一租户不受影响；429 不写审计/trace；
  6. 成本报表：cost_report 总额 == calls.jsonl 重算（误差 0% ≤5% 判据）；报表含"合成演示数据"；
  7. 租户互不影响：tenant1=model + tenant2=stand_in 并存，互不串；
  8. key 纪律：api_key_ref 存环境变量名；全库/全日志 grep 无 key 值（环境变量未设时降级路径可用）。
- 连跑两次一致（不比 request_id/ts）。

## 8. gate.sh 扩展与基线（授权任务，C03）

- 用例 17：`run "17" "gateway acceptance" python3 scripts/accept_gateway.py`；既有用例 1–16 语义零改动。
- T12 授权更新（仅限此任务）：`requirements*.txt`/`requirements.lock.txt`（pip freeze）；`scripts/control_plane_manifest.txt` 追加 `base/gateway/gateway.py` 重算；`scripts/protected_baseline.txt` 重算；`scripts/check_network.py` 白名单仅追加 design §2/§3 两文件（127.0.0.1 限定）；`scripts/secrets_scan_allowlist.txt` 如需加 MOCK-NO-KEY 说明行。

## 9. 测试策略

- 口径层 TDD：`tests/test_gateway.py`——decide_chain 纯函数穷举（key 有/无×端点可达/不可达）、stand_in 委托零差异、model 模式 resolved 答案经 mock、非 resolved 不调模型、降级留痕、限流独立、成本行形状、租户隔离。**先红后绿**。
- server 级（helpers 起主服务+mock 子进程）：accept_gateway 的 pytest 版关键用例（S4/S5/S6 各一）。
- 既有测试零变更（只增不减）；test_judge/test_meter/test_trace/test_trace_api 断言原样。
- ADR-006 实测数据来自 test_gateway + accept_gateway 运行结果（带 n），不另起实验工程。

## 10. 桩替换路线（诚实矩阵用）

| 桩 | 本切片 | 真实化于 |
|---|---|---|
| 规则替身答案生成 → 网关答案生成（mock） | ✓ 本切片 | 真模型=待 key（配置槽位就绪） |
| 判定=规则 | 不变（铁律） | 真模型判定=FR-B03/04（B-S6/M3） |
| 路由阈值两档 | 配置槽位就绪，**不冻结数值** | M0 曲线（待 key）→ B-S9 复冻 |
| 成本归因 | ✓（mock 单价，误差实测入 RETURN） | 阈值表 #12 由计划会话登记（C04） |
| 配置管理 UI/端点 | 未做（直改库） | 后续切片按需 |
| 断网演示 | stand_in 模式即离线（保留） | — |
