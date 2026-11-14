# Proposal — 门禁批次 G1–G3（非切片，不占切片编号）

> 日期：2026-11-15 ｜ 状态：已批准（CONSTRAINTS §1「待落地门禁清单」+ 用户四项裁决 D1–D4，CHANGE-PLAN-S2-ADJ-v1）
> 角色：本 spec 由计划会话产出，执行交独立 agent，审计交另一新上下文（PLAYBOOK §5）。

## 为什么现在做

CONSTRAINTS §1：E1–E8 目前仍是 prose 层约定，"能进 hook 的规则还没进 hook，就不叫强制层"。切片 1 仅带 C08 最小门禁例外（pytest+check_labels+check_secrets）。切片 1 已签收（2026-11-15），按 CONSTRAINTS §1 触发条款，本批次与切片 2 spec **同批派发**；**G1 未落地前切片 2 不得派发执行**。

## 范围内

- **G1 强制层接 hook/CI**：统一 `scripts/gate.sh` 按《G1-gate用例清单》13 条用例落地（含 2026-11-15 新批的用例 13 消费者契约最小形态）；每条用例必须"故意喂坏样本能红"；CI workflow 与本地同一脚本；pre-commit secret 扫描；黄金集 deny 规则；控制面哈希清单；检查文件防削弱基线。
- **G2 上线前仿真回归库（F-04 最小版）**：≥50 条合成会话 eval 库 + 边缘场景；重放 runner；期望输出快照；失败定位到 case 与 request_id；纳入 gate.sh（每次门禁全量重跑=变更触发全量回归的 Demo 形态）；数据分层规则登记。
- **G3 审计包导出与 Agent 最小权限闸（F-01/F-06 闸视图）**：审计包导出（输入/输出/工具调用/判定依据/口径版本/人工覆写）+ 离线复算脚本 + append-only/对账校验 + 留存策略文档；Agent service account 越权用例套件接进门禁（依赖切片 2 的身份模型）。

## 范围外（禁止顺手做）

- 切片 2 的 RBAC/鉴权/身份模型本体（specs/b-m2-tenant-isolation/ 承担）——G3 只消费其越权测试套件。
- F-06 哈希链（Demo 口径=append-only+对账重算，底座 F-06 行已裁决；哈希链留生产设计，不假装已做）。
- Langfuse/Superset/LiteLLM 等组件引入、真模型、A 产品任何产品代码（用例 13 的假消费者 fixture 是契约测试脚手架，不是 A 产品代码）。
- 远端 CI 实际运行（仓库暂无远端；CI 文件落地+结构取证即可，推送后自动生效）。

## 执行顺序（计划会话裁决，2026-11-15）

**G1 → 切片 2 → G2 → G3**。理由：

1. G1 是唯一阻塞项（CONSTRAINTS §1），且只加检查不改业务代码，与切片 2 无冲突，先行。
2. G2 的 eval 重放走 `/api/chat`；切片 2 引入鉴权会改 API 契约——先建 G2 再改契约必返工，故 G2 排切片 2 之后。
3. G3 的"Agent service account 越权用例"消费切片 2 的身份/白名单模型与 denied 审计事件，必须在切片 2 落地后执行。
4. G2/G3 的 spec 与任务现在全部产出（本文件），派发即登记；向用户报备的排期变化=记账（CONSTRAINTS §1 逾期处置），不是默默顺延。

## 出口判据

1. G1：13 条用例全 PASS 且每条反向验证做过一次留证；gate.sh 在"本地"与 CI workflow 调用同一脚本（grep 取证）。
2. G2：`scripts/run_eval.py` 重放 ≥50 条全过；注入坏期望能红；失败输出 case_id+request_id。
3. G3：导出包可脱离平台复算（verify 脚本独立跑通）；越权用例 100% 拦截进 gate。
4. RETURN.md 逐任务证据 + 每任务一 commit。

## 口径引用

- 强制层 E1–E8 与 G1–G3 验收标准：CONSTRAINTS §1（唯一来源）
- G1 用例逐条：《G1-gate用例清单》（含用例 13，2026-11-15 D3）
- 门禁纳入 F-04/F-06 Demo 口径：底座规格 F-04/F-06 行、契约 §8
- 数据分层（远端只跑公开子集）：CONSTRAINTS G2 行（2026-11-14 裁决）
