# AUDIT — B M1 切片 2（租户隔离真实化）审计记录

> 审计 agent 只读产出。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14
> 审计口径：handoffs/审计指令-b-m2-tenant-isolation.md（派生件=唯一来源）
> 审计日期：2026-11-15 ｜ 方式：亲跑命令 + 读源码，不采信 RETURN 与任何既有报告
>
> **重审说明**：本目录原有一份同名 AUDIT.md（2026-11-15 05:52）为早前一轮记录。本轮为独立会话重新取证：前轮结论（Critical=0 / Important=0）经本轮独立复跑**确认成立**；本轮补记 3 项前轮未登记的 **Minor**（M-1–M-3，均不阻塞、不要求修），并复核了前轮建议区两项结论。凡与本轮证据不一致处，以本轮亲跑输出为准。

---

## ① S1–S10 逐条 PASS/FAIL + 证据

取证均在 `demo/` 仓库根执行，输出为实跑结果（2026-11-15）。

| 条款 | 判定 | 证据（命令 + 输出 / 代码位置） |
|---|---|---|
| **S1 登录与令牌** | **PASS** | 亲测：admin_1 登录 200，token 24 位 hex、`principal_type/tenant_id/role/request_id` 齐全；错误密码 401 `E_AUTH`；不存在用户与错误密码响应归一 request_id 后逐字节一致（message 同为"认证失败"）；登出后复用 token → 401。代码：`base/tenants/auth.py:78/105` `secrets.token_hex(12)`（24 hex）；`auth.py:122-128` 登出删行；`apps/service/main.py:174-190` 统一 401（不区分不存在/密码错/停用）；service 登录响应含 `actions`（`auth.py:112-119`、`main.py:164-168`） |
| **S2 鉴权中间件** | **PASS** | 亲测：无 token 请求 `/dashboard` → 401 `E_AUTH` + 包络三键 + denied 恰 1 行（`tenant_id/session_id=null`，detail 仅 `error_code/reason` 两键）；三个受保护端点无 token 各 401、各 1 行 denied；`/api/health`、`/api/auth/login`、`/widget`、`/static/widget.js` 不鉴权且不写审计。代码：`apps/service/main.py:109-134` `require_auth`；白名单 `main.py:137/142/305/311` |
| **S3 RBAC 矩阵** | **PASS** | 亲跑完整 4 主体×3 动作 12 组合，全部与 specs.md S3 表一致：admin 全过；agent chat/dashboard 过、users 403；viewer 仅 dashboard 过（chat/users 403）；service 仅 chat 过（dashboard/users 403）；每条 403 均 1 行 denied。代码：`base/tenants/rbac.py:8-22` 矩阵与 design §3 逐字；`apps/service/main.py:129-134` |
| **S4 数据访问层租户作用域** | **PASS** | 亲测：agent_1 访问 tenant2 真实 session 与"不存在 session"均为 404 `E_CROSS_TENANT`，归一 request_id 后响应逐字节一致；路径穿越 4 例（`../platform`、`retail_demo_1/../platform`、`..`、`retail_demo_2/../platform`）在 `open_tenant_db` 全部 `ScopeError`；agent_1 发含 SO-2-001 文本，answer 仅含租户 1 数据 SO-1-001、无任何 T2 独有串；admin_2 用户查询/看板只见 retail_demo_2。代码：`base/tenants/db.py:14/32-56`（正则先于文件系统+platform.db 注册表校验）；`apps/service/main.py:237` 租户=token、`main.py:257-263` 会话归属校验 | 
| **S5 service account 白名单（F-01）** | **PASS** | 亲测：svc_after_sales_1 白名单内 chat 200（与人类同审计链路，3 行）；svc×dashboard、svc×users 均 403 `E_FORBIDDEN`；svc_after_sales_2 token 访问 tenant1 session → 404 `E_CROSS_TENANT`；越权全部 1 行 denied，无一条放行。代码：`main.py:129-134` + `rbac.py:15-24`（service 只认 actions 白名单，fail-closed） |
| **S6 统一错误包络** | **PASS** | 亲测业务端点错误体均恰 `{"error":{code,message,request_id}}` 三键：401/403/404/422/500 码表符合契约 §2；message 为固定中文常量（无堆栈/SQL/密钥）。代码：`main.py:40-57` 码表与 message、`main.py:64-70` `_error_response`、`main.py:92-96` 未分类→E_INTERNAL 且带 request_id。（框架级 404/405 例外见 M-3，不属业务端点） |
| **S7 denied 审计（契约 §6 C02）** | **PASS** | 亲测：401/403/E_CROSS_TENANT 各恰 1 行 denied，detail 恰 `{error_code,reason}` 两键，顶层字段恰 6 个（ts/request_id/tenant_id/session_id/step/detail）；成功路径该 request_id 恰 3 行 `received→judged→metered`；E_VALIDATION(422) 0 行审计。代码：`main.py:73-76` `_log_denied`、`main.py:266-284` 三行链路、`main.py:239-241` 422 不写审计；`base/audit/log.py:15-35` |
| **S8 席位薄层** | **PASS** | 亲测：tenant2 limit=2，agent_2+admin_2 登录后第 3 个登录 403 `E_FORBIDDEN`（message=`seat_limit_exceeded`）+1 行 denied；登出 admin_2 后同账号登录 200；连续 5 个 service token 不占人类席位（agent_2 仍可登录）；tenant1 limit=5/3 用户可以 1 次登录不触发。代码：`base/tenants/auth.py:39-57` `check_seats` 只数 `principal_type='user'`；种子 `seed.py:115-119`（5/2） |
| **S9 既有检查迁移（只增不减）** | **PASS** | `git diff 5b0fabf HEAD -- tests/test_judge.py tests/test_meter.py tests/test_audit.py` **为空**（逻辑断言原样保留，亲测仍全绿）；`accept_skeleton.py` 迁移 diff：新增登录步骤+Bearer、检查 5 由 `">1</td>"` 泛匹配改为单行六计数逐项精确断言、检查 8 由"页面含租户 2 零值"改为"absence + DB 零计数"（均为**增强**），检查 2/3/4/7/9 语义未改，EXPECTED_CHECKS 仍 11；`accept_skeleton` 亲跑 11/11 ×2；gate 用例 2 无 skip、用例 12 防削弱 PASS。无删断言/无降阈值/无 skip |
| **S10 诚实矩阵与标注** | **PASS** | `IMPLEMENTATION_STATUS.md` 共 31 个 F-/FR- 行（≥5）；F-01 行（`:11`）"已实现（Demo 薄层）"且边界逐字：token 明文存库/无 HTTPS/无 CSRF/固定合成密码/审批分离未做；另抽查 F-02 桩、F-06 桩、F-08 仅 resolved 计量、FR-B01 widget 鉴权化、FR-B08 单租户看板、FR-B09 席位薄层，均与代码实况一致；A 产品段仍全"未做"；README.md:3 与 IMPLEMENTATION_STATUS.md:3 首部均含"合成演示数据"+"非模型判定"（C01）。代码抽查：`base/gateway/stub.py`、`base/billing/meter.py`、`base/audit/log.py`、`apps/service/main.py:317-368` |

**四基线命令实跑（本轮亲自执行，非 RETURN 采信）**：
```
$ cd demo && .venv/bin/python -m pytest tests/ -q          → 100 passed in 6.16s（含渗透套件 15 例）
$ cd demo && .venv/bin/python scripts/accept_tenant.py     → 共 8 项检查，8 项 PASS（期望 8），exit 0
$ cd demo && .venv/bin/python scripts/accept_skeleton.py   → 共 11 项检查，11 项 PASS（期望 11），exit 0
$ cd demo && bash scripts/gate.sh                          → ALL PASS（13 项用例），exit 0
以上各再跑一遍：输出一致（仅 token/request_id/ts 等动态值不同，design §10 允许不比）。
```

---

## ② Critical 清单

**无。**

未发现任何 S 条款 FAIL、铁律 1–9 违反、或假绿灯（含 S9 迁移中删断言/降强度）。S9 的"检查防削弱"经 git 基线比对与 gate 用例 12 双向确认。

---

## ③ Important 清单

**无。**

未发现"有证据的真实缺陷但不违反 S/铁律"、且严重度达到本切片必修的事项。前轮建议区两项经复核维持非阻塞结论（见 ⑤）。

---

## ④ Minor（一行一条，不展开、不要求修、不进复审）

- **M-1**｜T13 实际改动 `scripts/check_network.py`（白名单追加 `scripts/accept_tenant.py`、`tests/helpers.py`），超出 tasks.md T13 列明的两个文件；虽与 design §8/§10 的"127.0.0.1 自起自停"规则一致、gate 9 仍拦截外部出站（亲测通过）且 RETURN §六#7 已自认，但授权清单存在缺口（证据：`git show --stat a33d7f5` 显示 4 文件；`scripts/check_network.py:14-16`）。
- **M-2**｜S2 白名单外框架端点 `/docs`、`/openapi.json`、`/redoc` 无 token 返回 200 且不写 denied；均为非数据端点、无租户数据泄漏，spec 明示的 4 项白名单与三个数据端点全部符合。
- **M-3**｜框架级错误（未知路由 404、方法不符 405）返回 FastAPI 默认 `{"detail":...}`，不走 S6 统一包络；业务端点错误体全部符合三键（证据：`GET /api/nope` → `{"detail":"Not Found"}`；`GET /api/chat` → `{"detail":"Method Not Allowed"}`）。

---

## ⑤ 建议区（不阻塞、本切片不修）

- **A-1｜`display_name=username`**：`seed.py:121-129` 以 username 填充展示名（design §2 未给显示名值），属最小合成值、已登记（RETURN §六#9），不阻塞。
- **A-2｜`pytest.ini` 未纳入防削弱基线**：`python_files = test_*.py pen_test_*.py` 为 T09 收集修正（只增不减、已登记 RETURN §六#6），但 `pytest.ini` 不在 `scripts/check_protected.py` 的保护模式内，建议下一批把测试收集配置纳入 E8 基线，防止后续静默改收集。
- **A-3｜C01 措辞与扫描范围对齐**：CHANGE-PLAN-S2-ADJ-v1 C01 写"全部 .md 交付物"，`check_labels.py` 实际 MD_TARGETS 仅 README/IMPLEMENTATION_STATUS（流程文档按注释排除）；本轮按审计指令"README/IMPLEMENTATION_STATUS 首部=C01"判定 PASS，建议下一变更单把措辞与实现统一，避免口径漂移。

---

## ⑥ 结论

**`Critical=0 且 Important=0，可提交用户签字`。**

- 四基线全部亲跑通过（并各复跑一次一致）：pytest 100 passed / accept_tenant 8-8 / accept_skeleton 11-11 / gate.sh 13 项 ALL PASS。
- S1–S10 逐条 PASS，证据含本轮命令输出与代码位置（file:line）；关键安全语义（跨租户 0 泄漏、越权 100% 拦截、存在性不泄漏、审计行数不变式）均独立复测。
- 铁律 1–9 逐项核验：合成标注全覆盖（README/IMPLEMENTATION_STATUS 首部）、无 key 落盘、黄金集 deny、场景包不混装、检查未削弱（S9 只增不减，gate 12 PASS）、规则替身标注齐全。
- T00–T14 出口定义达成（每任务一 commit，T02/T03/T05/T06 红绿双 commit 齐备；`git diff 5b0fabf HEAD` 37 文件全部落在本切片授权范围，无 range 外越界改动）。
- 本轮新增登记 3 项 Minor（M-1–M-3）均为非阻塞、不要求修、不进复审；前轮建议区 A-1/A-2 经复核维持。

**签字门槛已满足**（Critical=0 且 Important=0）。交用户 merge 与签署 SIGNOFF。复审仅在修复/变更后触发，本轮无需复审。
