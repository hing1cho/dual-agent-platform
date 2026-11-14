# CHANGE-PLAN-B3B4-ADJ-v1 — B-S3/B-S4 批次规划前裁决（2026-11-15）

> 日期：2026-11-15 ｜ 状态：**approved**（用户 2026-11-15 拍板：批次范围=B-S3+B-S4 收尾 M1；Langfuse 采用薄层自研 trace 方案）
> 依据模板：docs/process/变更单模板.md ｜ 登记于 CHANGE-INDEX.md

## 背景

切片 2（B-S2）与门禁批次 G1–G3 均已签收（2026-11-15）。计划会话按《切片路线图》排下一批次=B-S3 可观测真实化（F-06）+ B-S4 模型网关真实化（F-02），收尾 M1 窗口。规划中发现 F-06 的 Langfuse 接入方式存在复用清单判定与环境事实的冲突，需拍板；trace 机制需在横切契约 §6 登记。

## 变更内容

### C01 — 复用清单 F-06 行改判（用户拍板 2026-11-15）

- 原判定：F-06 可观测审计=**直接复用** Langfuse（MIT 核心）。
- 新判定：**Demo 自研薄层 trace**（`logs/trace.jsonl` span 串联 + 审计对账，B-S3 落地）；**Langfuse 仅生产设计参考、不引入 Demo**。
- 理由（与 B01/B06 Chatwoot、F-03 RAGFlow 同构裁决逻辑）：Langfuse 自托管 server 需 Docker + ClickHouse + Postgres + MinIO/Redis 全家桶，与"每租户 SQLite、断网轻量整包"约束冲突；且本机无 Docker（2026-11-15 实测，`which docker` 无结果），连实测部署都无法进行。SDK-only 接入（无 server）在 Demo 内不产生实际效果，双轨复杂度不值。
- 落点：①`docs/research/开源复用清单.md` F-06 行改判 + §1 总账计数修订 + §6 组件级引入清单同步；②`docs/plan/搭建计划-v0.2.md` §1 引入组件表 Langfuse 行注记；③PLAYBOOK §8 第 8 条加改判注记。
- 总账影响：直接复用 3→2（余 F-02 LiteLLM、B13 GrowthBook）、自研 24→25、修改复用 21 不变。

### C02 — 横切技术契约 §6 登记 trace 机制

契约 §6 增补"trace 与请求链路串联"小节（**随本变更单批准即生效，B-S3 起执行**）：

- 文件：`logs/trace.jsonl`，append-only，每行一个 JSON 对象，与审计同路径规则：成功完成判定与 401/403/E_CROSS_TENANT 拒绝路径各恰 1 行；422/404(E_TENANT_UNKNOWN) 不写 trace（与审计口径一致）。
- 行形状 v1（只允许加字段）：
  `{ts, request_id, tenant_id, session_id, answer_source, spans:[…]}`；
  `answer_source ∈ {"rule_stand_in","model"}`（B-S3 阶段恒为 rule_stand_in）。
- span 形状：`{step, name, ts, detail, status}`；**主 span** 的 `name` 与审计 step 同名（received/judged/metered/responded/denied）；**子 span** 的 `name` 含 `:`（`judge:escalation|judge:block|judge:intent|judge:fallback|gateway:stand_in|gateway:model`），其 `step` 字段=宿主主 span 的 step（judge:*/gateway:* 的宿主均为 judged）。`status ∈ ok|denied|degraded`。
- spans 顺序（成功判定路径）：`received` → judge 子 spans（按四级评估顺序，只记实际被评估的层；命中层 `hit=true`，被评估未命中 `hit=false`，未评估层不产生 span）→ gateway 子 span → `judged` 主 span → 末端主 span（metered/responded 恰其一）。denied 路径仅 1 个主 span。
- **对账不变式（主 span 投影）**：任一 request_id 的 spans 过滤掉子 span（`name` 含 `:`）后，剩余主 span 的 step 序列 == 审计中该 request_id 的 step 序列（received 开头、judged 第二、末端 metered/responded/denied 恰其一）；request_id 集合两侧相等。
- span detail 形状（新增登记）：judge 子 span → `{"hit": <bool>, "keyword": "<命中词或null>", "intent": "<意图名或null>"}`；gateway span → `{"mode": "<rule_stand_in|model>", "model": "<端点名或null>", "degraded": <bool>, "degrade_reason": "<码或null>", "usage": {"prompt_tokens": null, "completion_tokens": null}, "cost_cents": null}`（B-S3 骨架阶段 usage/cost_cents 恒 null，B-S4 填实）；其余 span detail 同审计对应 step 形状，不自创第二套。

### C03 — gate.sh 扩展授权（只增不减）

- B-S3：新增用例 16 = `scripts/accept_observability.py`（含 trace↔审计对账与篡改反向验证）。
- B-S4：新增用例 17 = `scripts/accept_gateway.py`。
- 授权方式沿用 G1 design §4：扩展仅限各切片 tasks 明确列出的授权任务（T13/T12），扩展后重算 `protected_baseline.txt`；既有用例 1–15 语义零改动。

### C04 — 阈值基线表登记路径

- B-S4 实测的"成本归因误差"（F-02 ≤5% 判据，阈值表 #12）由执行 agent 报告实测值入 RETURN.md，**不得直接改阈值基线表**；由计划会话在 B-S4 审计后走本登记簿追加变更单（或并入复审记录）登记实测值。
- 路由阈值（阈值表 #6）仍 ⏸ 待 key，**不在 B-S4 冻结任何数值**；B-S4 只落两档端点配置槽位，不产出阈值。

## stop_conditions

- 本变更单所列落点未同步完成前，B-S3 不得派发（执行 agent T00 会发现文档不一致）。
- trace/gateway 实现如需偏离 C02 登记形状 → 停止条件②（spec 歧义），交回计划会话，不得即兴。

## 关联

- specs/b-m3-observability/（B-S3 四件）｜ specs/b-m4-gateway/（B-S4 四件）
- 派发顺序：B-S3 →（签收后）→ B-S4（其 trace span 依赖 B-S3 trace 模块）
