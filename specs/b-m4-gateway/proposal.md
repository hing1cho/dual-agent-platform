# Proposal — B M1 切片 4：模型网关真实化（F-02 真实化，B-S4）

> 日期：2026-11-15 ｜ 状态：已批准（B-S3 派发中；CHANGE-PLAN-B3B4-ADJ-v1）
> 角色：本 spec 由计划会话产出，执行交独立 agent，审计交另一新上下文（PLAYBOOK §5）。
> **派发前置**：B-S3 已签收（specs/b-m3-observability/SIGNOFF.md）。未签收不得派发。

## 为什么做这个

路线图 B-S4：F-02 模型网关真实化——LiteLLM 接入（ADR-06 实测裁决）、两档端点租户级配置、降级/限流、成本 tag 归因；**规则替身保留为离线模式**。这是 M1 收尾第二片：网关是 F-02 的底座机制（A+B 共用），租户配置隔离与成本归因是其硬验收；真模型判定/路由阈值校准**不在本切片**（阈值表 #6 仍 ⏸ 待 key，B-S6/M0 承担），本切片用 mock 端点把网关机制、降级留痕、成本归因误差≤5%（阈值表 #12，本切片实测）全部落到可验收。

## 范围内

- ADR-006 实测裁决（LiteLLM vs One-API，M0 方案 §1 ADR-06 裁决规则；环境事实：本机无 Docker，One-API 需常驻独立进程 → 按规则裁决并落档 `demo/docs/adr/ADR-006-模型网关.md`）
- `base/gateway/gateway.py`：统一网关入口；mode=rule_stand_in 时行为与 B-S3 完全一致（回归保护）；mode=model 时经 LiteLLM 调用租户配置端点生成答案
- mock OpenAI 兼容端点 `scripts/mock_model_server.py`（标准库，确定性输出+usage 计数，仅 127.0.0.1，零 key、零出站）
- 租户级两档配置：platform.db 增 `tenant_config` 表（gateway_mode/两档 base_url/api_key_ref 环境变量名引用/rate_limit_rps）；配置优先级照契约 §5
- 降级链：fast → quality → rule_stand_in（degraded=true + 原因码，trace/审计留痕，不静默）
- 租户级限流：超 rps → 429 `E_RATE_LIMIT` 包络（契约 §2 码表已有）；两租户限流独立
- 成本归因：每 model 调用落 `logs/calls.jsonl`（tenant/function/request tag 口径，整数分）；`scripts/cost_report.py` 报表 vs 调用日志误差 ≤5%（F-02 验收，实测值入 RETURN，**不改阈值基线表**，C04）
- 一条命令验收 `scripts/accept_gateway.py` + gate.sh 用例 17（授权扩展，C03）

## 范围外（禁止顺手做）

- **判定逻辑零改动**：四级判定铁律 escalation→block→intent→fallback 仍由规则 judge 承担（本切片 model 模式=答案生成经网关，不是模型判定；真模型判定=FR-B03/04，B-S6/M3）
- 真 LLM 调用、API key 实测、路由阈值/成本-质量曲线（阈值表 #6 ⏸ 待 key，M0/B-S9）；任何真实云端点 URL 或出站代码
- F-08 计费（成本归因≠计费；billable_events 逻辑不动）；A 产品任何代码；配置管理端点/UI（Demo 直改库，诚实矩阵标注）
- 既有检查语义削弱（依赖锁定/网络检查的更新仅限授权任务）

## 出口判据

1. `python3 scripts/accept_gateway.py` 全绿（退出码 0）：两模式回归 + 降级留痕 + 限流独立 + 成本归因 + 租户配置互不影响。
2. `python3 scripts/accept_observability.py` 8/8、accept_tenant 8/8、accept_skeleton 11/11 仍全绿。
3. `bash scripts/gate.sh` 17 项全 PASS（用例 17 经授权任务新增）。
4. `demo/docs/adr/ADR-006-模型网关.md` 落档（M0 方案 §5 模板逐项填写）。
5. IMPLEMENTATION_STATUS.md：F-02 行"已实现（Demo mock 口径）"+ 边界如实（真模型待 key/阈值 #6 未冻结/配置管理直改库）。
6. 每任务一 commit，RETURN.md 全证据（含成本归因实测值）。

## 口径引用

- F-02 定义与验收：共享底座规格 F-02 行（唯一来源）：成本报表 vs 调用日志误差≤5%；模型切换不改业务代码；两档路由阈值两级冻结（本切片不冻结任何阈值）
- 切片判据细化：切片路线图 B-S4 行；ADR-06 规则：M0实验方案 §1
- 降级响应留审计（degraded=true+原因码）：横切契约 §2 规则行；E_RATE_LIMIT/E_UPSTREAM_MODEL：契约 §2 码表
- 密钥纪律：契约 §5（key 只存环境变量名引用）；整数分：契约 §4
- trace gateway span 填实：契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02（B-S3 已落骨架）
- gate 扩展授权：CHANGE-PLAN-B3B4-ADJ-v1 C03；阈值表登记路径：同变更单 C04
