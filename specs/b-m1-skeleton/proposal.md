# Proposal — B M1 切片 1：行走骨架（walking skeleton）

> 日期：2026-11-14 ｜ 状态：已批准（用户确认搭建计划 v0.2 并宣布开工）
> 角色：本 spec 由计划会话产出，执行交独立 agent，审计交另一新上下文（PLAYBOOK §5）。

## 为什么先做这个

契约先行 + 行走骨架（PLAYBOOK §2）：第一周用桩把 B 主链路端到端走通——widget→对话→判定→计量→看板，每步可以是假实现，但链路必须真实贯通。之后每个功能**替换桩**而不是新增层。任何时点中断都有完整可演示的 Demo（staged 验收，搭建计划 §4）。

本切片是搭建计划 §3 "B M1" 的第一部分。M1 出口判据"跨租户 0 泄漏"由**切片 2（租户隔离替换，F-01 真实化）**承担，不在本切片范围。

## 范围内

- monorepo 建仓（git init + 流程文件迁入 + 目录骨架）
- B 主链路全桩贯通：原生 JS widget → FastAPI /api/chat → 规则替身判定（三态）→ 办结计量桩 → 看板
- 请求号全链路日志（F-06 桩）
- 2 个合成租户的种子数据（强制标注）
- 诚实矩阵 IMPLEMENTATION_STATUS.md
- 一条命令验收脚本（全绿才算完成）

## 范围外（禁止顺手做）

- 真实租户隔离/RBAC/鉴权（切片 2）
- 知识管道/RAG（M2）、真实模型调用（待 key）、真实状态机（M3）
- Superset/Langfuse/LiteLLM 等组件引入（后续切片，本切片零外部组件）
- A 产品任何代码
- 任何"优化""重构""顺手加的功能"

## 出口判据

1. `python3 scripts/accept_skeleton.py` 全绿（退出码 0）。
2. 浏览器打开 widget 可完成一轮对话，界面含"合成演示数据"与"非模型判定"标注。
3. 看板数字与数据库/审计日志重算一致。
4. IMPLEMENTATION_STATUS.md 与代码实况逐行一致。
5. 每任务一 commit，返回报告含全部验证命令+输出。

## 口径引用

- 三态判定/分母纪律：共享底座规格 F-04（本切片为桩，口径 M3 真实化）
- 可计费事件：F-08 + FR-B09（Demo 只计量不收费；本切片仅 resolved 计数，24h 重开回滚 M3 实现）
- 合成标注：F-09 + CONSTRAINTS E2
- 判定顺序 `escalation → block → intent → fallback`：docs/solutions/0003（全局铁律）。**本切片完整实现四级**，含包级 `block_keywords` 前置层（2026-11-14 用户拍板）；条款见 specs.md S2、实现与场景包见 design §5。escalation 优先于 block/intent、block 优先于渲染 answer，均不得重排
- 与全局契约的全部差异及真实化时点：**唯一登记处 = design.md §7**；判定顺序已对齐全局，不再列为待替换差异