# Proposal — B M1 切片 2：租户隔离真实化（F-01 真实化，B-S2）

> 日期：2026-11-15 ｜ 状态：已批准（切片 1 已签收，specs/b-m1-skeleton/SIGNOFF.md；本 spec 与门禁批次同批产出）
> 角色：本 spec 由计划会话产出，执行交独立 agent，审计交另一新上下文（PLAYBOOK §5）。
> **派发前置**：G1 未落地前本切片不得派发执行（CONSTRAINTS §1）。

## 为什么先做这个

路线图 B-S2：F-01 多租户内核真实化——**自研薄层 RBAC（复用清单 F-01 已拍板：Casdoor/Keycloak 仅生产参考）**：用户/角色/权限表、鉴权中间件、数据访问层强制租户作用域、席位薄层；**Agent 独立 service account + 动作白名单**。这是替换切片 1 的"tenant_id 作用域桩"（design §7 替换点），不是新增层。

本切片同时承接两批已批复口径：①统一错误包络与 E_AUTH/E_FORBIDDEN/E_CROSS_TENANT 自本切片起生效（横切契约 §2，切片 1 design §7 已登记替换点）；②新增审计 step `denied`（CHANGE-PLAN-S2-ADJ-v1 C02，契约 §6 已登记）。

## 范围内

- 平台身份库 `platform.db`：tenants/users/service_accounts/auth_tokens 表 + 合成种子账号
- 登录/登出端点 + 鉴权中间件（Bearer token）+ 统一错误包络（全端点）
- 数据访问层强制租户作用域（含路径穿越防护）
- RBAC 权限矩阵（role×action）+ 席位薄层（并发 token 数上限）
- Agent 独立 service account + 动作白名单 + 越权拦截
- `denied` 审计事件（401/403/跨租户拒绝）
- widget 登录化 + 看板按登录租户渲染
- 跨租户渗透测试套件 + 权限矩阵测试 + 一条命令验收 `accept_tenant.py`
- 既有测试/验收脚本向新契约迁移（红绿留证，不削弱检查——见 specs.md S9）

## 范围外（禁止顺手做）

- F-07 审批流/状态机/自批自签场景（M3/B-S8；本切片仅权限层 deny）
- 会话管理界面/用户管理 UI（仅最小 users 查询端点用于矩阵证明）
- 哈希链、Langfuse、真模型、知识管道、A 产品任何代码
- token 持久化加密/HTTPS/CSRF 等生产加固（Demo 边界，诚实矩阵标注）
- 任何"顺手优化"；切片 1 既有检查语义不得削弱

## 出口判据

1. `python3 scripts/accept_tenant.py` 全绿（退出码 0）：渗透用例 0 泄漏 + 权限矩阵全过 + Agent 越权 100% 拦截。
2. `python3 scripts/accept_skeleton.py` 仍全绿（已迁移到鉴权契约，检查语义不变）。
3. `bash scripts/gate.sh` 13 项全 PASS（控制面/防削弱基线按本切片授权任务更新）。
4. IMPLEMENTATION_STATUS.md：F-01 行"已实现（Demo 薄层）"，边界如实标注。
5. 每任务一 commit，RETURN.md 全证据。

## 口径引用

- F-01 定义与验收：共享底座规格 F-01 行（唯一来源）
- 切片判据细化：切片路线图 B-S2 行
- 错误包络/E 码：横切契约 §2；denied 审计：契约 §6 + CHANGE-PLAN-S2-ADJ-v1 C02
- 判定顺序铁律不变：escalation→block→intent→fallback（本切片不触碰 judge 逻辑）
- 时钟注入/整数分/ID 规则：契约 §1/§3/§4
