# Proposal — B M1 切片 3：可观测真实化（F-06 真实化，B-S3）

> 日期：2026-11-15 ｜ 状态：已批准（切片 2 与 G1–G3 已签收；CHANGE-PLAN-B3B4-ADJ-v1）
> 角色：本 spec 由计划会话产出，执行交独立 agent，审计交另一新上下文（PLAYBOOK §5）。
> **派发前置**：切片 2 已签收（specs/b-m2-tenant-isolation/SIGNOFF.md）+ G1–G3 已签收 + CHANGE-PLAN-B3B4-ADJ-v1 已批准。均已满足。

## 为什么先做这个

路线图 B-S3：F-06 可观测真实化——请求号全链路串联、审计日志 append-only + 对账重算、审计包导出、成本归因骨架。**G3 已交付审计包导出与离线复算**（scripts/export_audit.py / verify_export.py），本切片补齐"请求号全链路串联"的真实化：自研薄层 trace（CHANGE-PLAN-B3B4-ADJ-v1 C01/C02，Langfuse 改判生产参考）——任一输出可回溯到判定依据（四级判定命中明细、场景包版本）；"检索片段+模型调用"回溯分别待 F-03（B M2）与 B-S4（真模型）落地，诚实矩阵如实标注。

## 范围内

- 自研薄层 trace：`base/audit/trace.py` + `logs/trace.jsonl`（契约 §6 C02 登记形状，逐字执行）
- chat 成功路径与 denied 拒绝路径的 span 埋点（judge 子 span 含四级命中明细：hit 词/意图/场景包）
- 成本归因骨架字段：gateway span（mode/usage/cost_cents，B-S3 阶段 usage/cost 恒 null）+ `answer_source` 标注
- trace ↔ 审计对账校验脚本 `scripts/verify_traces.py`（含篡改反向红）
- trace 查询端点 `GET /api/trace/{request_id}`（dashboard:view 鉴权、本租户限定、跨租户不泄漏存在性）
- 一条命令验收 `scripts/accept_observability.py` + gate.sh 用例 16（授权扩展，C03）
- 既有检查迁移（export/verify_export 兼容；审计不变式零改动）

## 范围外（禁止顺手做）

- Langfuse 任何形式的引入（C01 改判：仅生产设计参考）
- 哈希链（Demo 口径=append-only+对账，底座 F-06 行已裁决）、告警（F-06 内容列，Demo 不实现，诚实矩阵标注）
- 检索片段回溯（F-03 未落地）、真模型调用回溯（B-S4）
- trace 可视化 UI / dashboard 改版（看板真实化=FR-B08/B M4；本切片看板不动）
- 配置管理端点/UI；F-02 网关本体（B-S4）；A 产品任何代码
- 任何"顺手优化"；既有检查语义不得削弱

## 出口判据

1. `python3 scripts/accept_observability.py` 全绿（退出码 0）：trace 不变式 + 判定依据回溯 + 对账 + 篡改反向红。
2. `python3 scripts/accept_tenant.py` 8/8、`python3 scripts/accept_skeleton.py` 11/11 仍全绿（本切片不改其语义）。
3. `bash scripts/gate.sh` 16 项全 PASS（用例 16 经授权任务新增）。
4. IMPLEMENTATION_STATUS.md：F-06 行"已实现（Demo 薄层）"+ 边界如实（无 Langfuse/无哈希链/无告警/检索与真模型回溯待后续切片）。
5. 每任务一 commit，RETURN.md 全证据。

## 口径引用

- F-06 定义与验收：共享底座规格 F-06 行（唯一来源）；Demo 口径=append-only+对账（同行内裁决）
- trace 机制形状：横切契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02（本切片起生效）
- 切片判据细化：切片路线图 B-S3 行
- Langfuse 改判：CHANGE-PLAN-B3B4-ADJ-v1 C01
- 审计 detail 形状不变：契约 §6 + 切片 1 design §3；判定顺序铁律不变：escalation→block→intent→fallback（本切片不触碰 judge 逻辑）
