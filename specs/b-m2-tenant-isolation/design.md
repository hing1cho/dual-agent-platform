# Design — B M1 切片 2 技术设计

> 执行者按本文件落地，不得自行变更契约；发现设计问题→停下报告（tasks.md 停止条件）。
> 依赖白名单：**零新增第三方依赖**（hashlib/secrets/hmac/sqlite3/json 全标准库 + 既有 fastapi/uvicorn/pytest）。

## 1. 身份库 data/tenants/platform.db（gitignored，运行时生成）

```sql
tenants(id TEXT PK, name TEXT, seat_limit INTEGER, created_at TEXT)
users(id TEXT PK, username TEXT UNIQUE, password_hash TEXT, password_salt TEXT,
      display_name TEXT, tenant_id TEXT, role TEXT, active INTEGER, created_at TEXT)
service_accounts(id TEXT PK, name TEXT UNIQUE, tenant_id TEXT,
      client_secret_hash TEXT, client_secret_salt TEXT, actions TEXT,  -- actions=JSON 数组
      active INTEGER, created_at TEXT)
auth_tokens(token TEXT PK, principal_type TEXT, principal_id TEXT, tenant_id TEXT,
      role TEXT, actions TEXT, created_at TEXT)   -- 登出=删行；Demo 不过期（诚实矩阵标注）
```

- password/client_secret 哈希：`hashlib.pbkdf2_hmac('sha256', pwd, salt, 100_000)`，salt=`secrets.token_hex(8)`（种子时生成；Demo 数据合成，生产必须换 Keycloak/OIDC——引用复用清单 F-01 口径）。
- auth_tokens 存明文 token（Demo 边界，诚实矩阵如实标注"生产必须哈希存储"）。
- 角色枚举：`admin / agent / viewer`；主体类型：`user / service`。

## 2. 合成主体种子（逐字，不得改名/改值/加行；全部标注合成演示）

tenants：

| id | name | seat_limit |
|---|---|---|
| retail_demo_1 | 零售演示租户 1 | 5 |
| retail_demo_2 | 零售演示租户 2 | 2 |

users（role/密码逐字；密码为合成演示值，生产禁用）：

| id | username | password | tenant_id | role |
|---|---|---|---|---|
| U-1-001 | admin_1 | Admin-Demo-2026 | retail_demo_1 | admin |
| U-1-002 | agent_1 | Agent-Demo-2026 | retail_demo_1 | agent |
| U-1-003 | viewer_1 | Viewer-Demo-2026 | retail_demo_1 | viewer |
| U-2-001 | admin_2 | Admin-Demo-2026 | retail_demo_2 | admin |
| U-2-002 | agent_2 | Agent-Demo-2026 | retail_demo_2 | agent |
| U-2-003 | viewer_2 | Viewer-Demo-2026 | retail_demo_2 | viewer |

service_accounts（client_secret 为合成演示值；"每个 Agent 独立 service account"——当前每租户 1 个 Agent）：

| id | name | client_secret | tenant_id | actions |
|---|---|---|---|---|
| SA-1-001 | svc_after_sales_1 | Svc-Demo-2026 | retail_demo_1 | ["chat:send"] |
| SA-2-001 | svc_after_sales_2 | Svc-Demo-2026 | retail_demo_2 | ["chat:send"] |

种子脚本 `data/synthetic/seed.py` 扩展：幂等（重跑先删 platform.db 与租户库）；运行结束打印追加"合成演示账号已生成：6 用户 + 2 服务账号（凭据为合成演示值，生产禁用）"。

## 3. 权限矩阵实现（base/tenants/rbac.py）

```python
ROLE_MATRIX = {  # role → set(actions)
    "admin":  {"chat:send", "dashboard:view", "admin:users"},
    "agent":  {"chat:send", "dashboard:view"},
    "viewer": {"dashboard:view"},
}
SERVICE_ACTIONS = 从 auth_tokens.actions 读  # service 主体只认白名单，不进 ROLE_MATRIX
```

- `authorize(principal, action) -> bool` 纯函数；user→ROLE_MATRIX[role]，service→actions 白名单交集。
- 端点动作映射：POST /api/chat=`chat:send`；GET /dashboard=`dashboard:view`；GET /api/tenant/users=`admin:users`（返回本租户 users 的 id/username/role，不含 hash）。
- **自批自签/审批分离**：本切片无审批流（F-07 属 M3），权限层仅 deny；design 不预埋审批表。

## 4. 鉴权中间件（base/tenants/auth.py + main.py 依赖注入）

- `POST /api/auth/login`：body `{username,password}` 或 `{type:"service",client_id,client_secret}`；成功→`secrets.token_hex(12)` 入 auth_tokens；失败统一 401 E_AUTH（同 message）。
- `POST /api/auth/logout`：Bearer 必填，删 token 行，200 `{"ok":true}`；无效 token 401。
- FastAPI dependency `require_auth(action)`：解析 `Authorization: Bearer <t>` → 查 auth_tokens → authorize → 失败抛统一错误；**request_id 在中间件入口生成**（成功与拒绝路径共用）；401/403/E_CROSS_TENANT → 写 1 行 denied 审计（detail 照契约 §6 C02 形状）→ 返回包络错误。
- tenant 上下文：dependency 返回 principal（含 tenant_id/role/actions），端点不得从 body 读租户。

## 5. 数据访问层（base/tenants/db.py，替换 F-01 桩）

- `open_tenant_db(tenant_id)`：校验 tenant_id 在 platform.db 注册表且匹配 `^[A-Za-z0-9_]+$`（防路径穿越），否则 E_CROSS_TENANT；返回 sqlite 连接（只读场景用 `mode=ro`）。
- judge/meter/dashboard/recompute 的所有取数改走本层（judge 纯函数签名不变，仍接 db 句柄——句柄来源变为受控）。
- E_TENANT_UNKNOWN（404）仅在注册表无此租户时出现（演示租户切换器移除后理论上不可达，保留码位）。

## 6. API 契约变化（对照切片 1）

| 项 | 切片 1 | 切片 2 |
|---|---|---|
| POST /api/chat body | `{tenant_id, session_id, text}` | `{session_id, text}`（租户=token） |
| 错误体 | `{"error":"unknown_tenant"}` 简化形 | `{"error":{code,message,request_id}}`（契约 §2 全码表生效） |
| 空 text | 422 简化体 | 422 E_VALIDATION 包络 |
| widget | 租户下拉切换器 | 登录表单（演示账号下拉提示）+ token 内存保持；401 → 重登录提示 |
| dashboard | 全租户 6 计数表 | 仅登录租户 1 行 6 计数 + 横幅（保留"合成演示数据 · 规则替身（非模型判定）· 只计量不收费"，追加"已登录：{username}"） |

- `/api/health` 保持 `{"ok":true}`；audit.jsonl 行数不变式：成功=3 行，denied=1 行，其余错误=0 行。
- **accept_skeleton.py 迁移**：步骤 0 不变；新增"以 admin_1 登录取 token"步骤；所有请求带 Bearer；check 5 改结构化断言（每租户行六计数逐项=预期值，A-2①）；其余 10 项检查语义不变，EXPECTED_CHECKS 仍 11。

## 7. 桩替换路线（诚实矩阵用）

| 桩 | 本切片 | 真实化于 |
|---|---|---|
| tenant_id 作用域 → **RBAC+鉴权+硬作用域（本切片交付）** | ✓ | 生产加固（HTTPS/CSRF/token 哈希）留生产设计 |
| 席位管理 → 并发 token 上限薄层（本切片） | ✓ | 订阅/席位产品化=FR-B09（B-S10） |
| Agent 身份 → service account+白名单（本切片） | ✓ | 多 Agent 角色化编排=FR-A18/F-07（M4） |
| 审批分离/自批自签 | 未做（无审批流） | B-S8（M3，F-07） |
| 用户管理 UI | 未做（仅最小查询端点） | 后续切片按需 |

## 8. 测试策略

- 口径层 TDD（PLAYBOOK §6）：auth（登录/登出/席位）、rbac（authorize 纯函数）、scoping（open_tenant_db 穿越防护）**先写失败测试再实现**。
- 新测试文件：`tests/test_auth.py`、`tests/test_rbac.py`、`tests/test_scoping.py`、`tests/test_service_accounts.py`、`tests/test_seats.py`、`tests/test_middleware.py`、`tests/pen_test_tenant.py`（渗透套件，accept_tenant 的 pytest 版）。
- **API 级测试一律禁用 starlette TestClient**（其依赖 httpx，不在锁文件=清单外依赖）。统一用 `tests/helpers.py`：`start_server(tmpdir)`（subprocess 起 uvicorn，参照 accept_skeleton 执行规则：health 轮询 10s、端口占用报错、try/finally 杀进程）+ `login(base, username, password)` + `post/get(base, path, token, body)`（urllib，带 Bearer）。test_auth/rbac/scoping/seats 为纯函数测试不起服务；test_middleware/service_accounts/pen_test 起服务（模块级 fixture 一次起停，全部用例复用，每用例前重置种子库与审计日志）。
- 渗透套件必含：ID 枚举（tenant2 存在/不存在 session 响应逐字节一致）、会话越权、看板串租（dashboard HTML 不含他租户名/计数）、Agent 越权全组合、伪造/ revoked token、路径穿越（`../platform`、`retail_demo_1/../platform`）。
- pen_test_tenant.py 是 G3 第 15 检查项的挂载点（specs/gates-g1-g3/ tasks T-G3-4）——命名与位置不得自改。
- test_seed.py 扩展：platform.db 表计数=2/6/2、密码 hash 可验证、幂等。

## 9. 基线与清单更新（授权任务，E8 合规路径）

- 控制面新增文件（base/tenants/auth.py、rbac.py、db.py）→ T13 更新 `scripts/control_plane_manifest.txt`；
- 本切片修改受保护文件（既有 tests、accept_skeleton、gate.sh 无改动则不动）→ T13 更新 `scripts/protected_baseline.txt`；
- 两处更新**仅限 T13 一个任务内**并 commit（G1 design §4 规则：授权更新≠削弱检查）。

## 10. 验收脚本执行规则（scripts/accept_tenant.py）

- 复用 accept_skeleton.py §9 执行规则（步骤 0 重建种子+清空审计；自起自停；端口占用报错；try/finally；仅标准库）。
- 检查项（EXPECTED_CHECKS=8）：1 登录/登出/错误密码；2 无 token 401+denied 1 行；3 权限矩阵抽样全组合（viewer chat→403 等，pytest 已穷举，此处现场复验关键 6 组合）；4 会话越权 404 + 存在性不泄漏（两响应逐字节一致）；5 租户 2 订单号文本不泄漏租户 2 数据；6 service account 白名单内通过/外 403；7 席位耗尽与释放；8 成功路径审计 3 行不变式。逐项 PASS/FAIL；全过 exit 0。
- 连跑两次结果一致（不比 request_id/session_id/ts/token）。
