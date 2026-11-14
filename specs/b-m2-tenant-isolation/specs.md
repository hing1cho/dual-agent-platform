# Specs — B M1 切片 2 行为规格（WHEN-THEN）

> 审计第一段（规格符合性）逐条核验本文件。每条附验证方式。

## S1 登录与令牌

- WHEN `POST /api/auth/login` 发送 `{"username":"admin_1","password":"Admin-Demo-2026"}`
  THEN 响应 200：`{"token":"<24位hex>","principal_type":"user","tenant_id":"retail_demo_1","role":"admin","request_id":"req-..."}`；错误路径响应统一包络（S6）。
- WHEN 用户名不存在 / 密码错误 / 账号 active=0
  THEN 401 `E_AUTH`，message 不区分"用户不存在"与"密码错误"（不泄漏存在性）。
- WHEN `POST /api/auth/logout` 携带有效 Bearer token
  THEN 该 token 立即失效；再用 → 401 `E_AUTH`。
- WHEN service account 调用 `POST /api/auth/login` 发送 `{"type":"service","client_id":"svc_after_sales_1","client_secret":"Svc-Demo-2026"}`
  THEN 响应 200，`principal_type:"service"`，响应含 `actions` 白名单。
  验证：tests/test_auth.py + accept_tenant 检查 1。

## S2 鉴权中间件（除白名单端点全覆盖）

- WHEN 请求 `/api/chat`、`/dashboard`、`/api/tenant/users` 且无/无效/已登出 token
  THEN 401 `E_AUTH`，**且写 1 行 denied 审计**。
- WHEN 携带有效 token 请求
  THEN 行为按 S3 权限矩阵。
- 白名单（不鉴权）：`/api/health`、`/api/auth/login`、`/widget`、`/static/*`（widget.html 本身是壳，数据端点全部鉴权）。
  验证：accept_tenant 检查 2 + tests/test_middleware.py。

## S3 RBAC 权限矩阵（全组合穷举）

| action（端点） | admin | agent | viewer | service account |
|---|---|---|---|---|
| `chat:send`（POST /api/chat） | ✓ | ✓ | ✗ | 按白名单（本切片两账号均含 chat:send） |
| `dashboard:view`（GET /dashboard） | ✓ | ✓ | ✓ | ✗ |
| `admin:users`（GET /api/tenant/users） | ✓ | ✗ | ✗ | ✗ |

- WHEN 任一主体×任一动作命中 ✓
  THEN 正常执行（响应 200/正常业务语义）。
- WHEN 命中 ✗
  THEN 403 `E_FORBIDDEN` + 1 行 denied 审计。
- 矩阵为本切片口径（Demo 薄层）；产品级角色扩展属后续切片，不在此自行加行。
  验证：tests/test_rbac.py 参数化穷举（4 主体类型 × 3 动作）+ accept_tenant 检查 3。

## S4 数据访问层租户作用域（硬隔离语义）

- WHEN 任一 DB 访问（chat 判定取数、dashboard 计数、session 定位）
  THEN 一律经 `base/tenants/db.py` 以 **principal 的 tenant_id** 打开 `data/tenants/{tenant_id}.db`；请求体/查询参数**不再携带 tenant_id**（body 仅 {session_id, text}），租户身份唯一来源=token。
- WHEN tenant_id 派生路径含 `/`、`..` 或不在 platform.db 注册表
  THEN 拒绝（E_CROSS_TENANT 404），不触达文件系统。
- WHEN agent_1 的会话查询 tenant 2 的 session_id
  THEN 404 `E_CROSS_TENANT`，且响应与"session 不存在"完全一致（不泄漏存在性）+ 1 行 denied 审计。
- WHEN agent_1 发送含 tenant 2 订单号（SO-2-001）的对话文本
  THEN 判定/取数仅命中租户 1 库，answer 不含租户 2 数据。
  验证：tests/test_scoping.py + accept_tenant 检查 4/5。

## S5 Agent service account 与动作白名单（F-01）

- WHEN svc_after_sales_1 以白名单内动作（chat:send）调用
  THEN 正常执行，与人类用户同审计链路。
- WHEN service account 尝试白名单外任何动作（dashboard:view / admin:users / 未知动作）
  THEN 403 `E_FORBIDDEN` + denied 审计——**越权用例 100% 拦截（F-01 验收）**。
- WHEN 两个 service account 互换租户身份（svc_after_sales_2 的 token 访问 tenant 1 数据路径）
  THEN 404 `E_CROSS_TENANT` + denied 审计。
  验证：tests/test_service_accounts.py + accept_tenant 检查 6。

## S6 统一错误包络（契约 §2，本切片起全端点生效）

- WHEN 任一端点返回错误
  THEN 响应体=`{"error": {"code": <E_*>, "message": <人类可读>, "request_id": <req-…>}}`，HTTP 状态按契约 §2 码表；message 不含堆栈/SQL/密钥。
- 错误码落点：401=E_AUTH、403=E_FORBIDDEN（含席位耗尽，message 注明 seat_limit）、跨租户/不存在资源=E_CROSS_TENANT（404，不泄漏存在性）、入参校验=E_VALIDATION（422）、未分类=E_INTERNAL。
  验证：tests/test_middleware.py + 各验收脚本对错误体形状断言。

## S7 denied 审计事件（契约 §6，C02）

- WHEN 请求被 401/403/E_CROSS_TENANT 拒绝
  THEN logs/audit.jsonl 恰新增 **1 行** `{ts, request_id, tenant_id(已知则记,401 时为 null), session_id(null), step:"denied", detail:{"error_code":..., "reason":...}}`；reason 不含堆栈/密钥。
- WHEN 请求成功完成判定
  THEN 审计行数仍=恰好 3 行（不变式不变）；E_TENANT_UNKNOWN/E_VALIDATION 不写审计（C02 口径）。
  验证：tests/test_audit.py 扩展用例 + accept_tenant 检查 7。

## S8 席位薄层

- WHEN 同租户并发有效（未登出）人类 token 数达到 seat_limit
  THEN 该租户下一次人类登录 → 403 `E_FORBIDDEN`（message 含 seat_limit_exceeded）+ denied 审计；登出释放席位后可再登录。
- 种子席位：retail_demo_1 seat_limit=5（3 用户+1 svc 永不触发）；retail_demo_2 seat_limit=2（触发路径可测）；service account token 不占人类席位。
  验证：tests/test_seats.py + accept_tenant 检查 8。

## S9 既有检查迁移（不削弱）

- WHEN 切片 2 改变 API 契约（鉴权必填、body 去 tenant_id、错误包络）
  THEN `tests/test_judge.py / test_meter.py / test_seed.py / test_audit.py / accept_skeleton.py` 同步迁移到新契约：**检查项语义与断言强度一律只增不减**（check 5 同步落实 A-2①：看板计数按每租户行结构化逐项比对，废除 `">1</td>"` 泛匹配）；迁移属本切片 tasks 明确授权，红绿留证。
- WHEN accept_skeleton.py 运行
  THEN 仍 11 项全 PASS（先登录取 token 再执行既有检查）。
  验证：RETURN 红绿证据 + 两次运行一致。

## S10 诚实矩阵与标注

- WHEN 切片完成
  THEN IMPLEMENTATION_STATUS.md：F-01 行改"已实现（Demo 薄层）"+ 边界标注（token 明文存库/无 HTTPS/无 CSRF/密码固定值=合成演示，生产禁用）；其余行据实更新；A 产品段仍全"未做"。README/IMPLEMENTATION_STATUS 保留"合成演示数据"首部标注（G1 已落，不回退）。
  验证：抽查 ≥5 行与代码实况一致。
