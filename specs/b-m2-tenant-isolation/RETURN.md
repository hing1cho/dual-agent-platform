# RETURN — B M1 切片 2（租户隔离 F-01 真实化）执行返回报告

> 合成演示数据 · 规则替身（非模型判定）· 凭据为合成演示值，生产禁用
> 执行 agent 独立会话产出 ｜ 2026-11-15 ｜ 审计按《handoffs/审计指令-b-m2-tenant-isolation.md》两段评审，本报告一律不采信须亲自取证。

## 一段话总结

完成 T00–T14（每任务一 commit，T02/T03/T05/T06 红绿双 commit）；`python3 scripts/accept_tenant.py` 8/8 全 PASS 连跑两次一致（exit 0）；`python3 scripts/accept_skeleton.py` 11/11 全 PASS 连跑两次一致（迁移后，检查语义只增不减）；pytest 全量 **100 passed**（默认收集已含渗透套件 15 例，`tests/pen_test_tenant.py` 单独运行 15 passed）；`bash scripts/gate.sh` 13 项 ALL PASS（基线经 T13 授权更新后）连跑两次一致；越权用例 100% 拦截、跨租户 0 泄漏（渗透套件+accept_tenant 双证据）。偏差 10 条见 §六，无停止条件触发。

## 一、逐任务记录

| 任务 | 改动文件 | 验证命令 | 输出摘要 | commit |
|---|---|---|---|---|
| T00 | AGENTS.md（阶段段+命令段两处）、docs/ 整份覆盖（总汇 §8 状态行、solutions/0005 等）、specs/b-m2-tenant-isolation/ 四件、specs/gates-g1-g3/{proposal,specs,design,tasks}.md、handoffs/ 本切片一对指令 | `bash scripts/gate.sh` | 13 项 ALL PASS（基线自检）；覆盖后与论证目录 diff=0（用例清单遗留项见 §六#1） | `1000a09` |
| T01 | data/synthetic/seed.py（platform.db 四表 DDL+§2 种子逐字+幂等+打印）、tests/test_seed.py（文件清单含 platform.db+4 新用例） | `.venv/bin/python -m pytest tests/test_seed.py -q`；`.venv/bin/python data/synthetic/seed.py` | 7 passed；打印含"合成演示账号已生成：6 用户 + 2 服务账号（凭据为合成演示值，生产禁用）"；全量回归 30 passed 后 commit | `3ea3c6a` |
| T02a | tests/test_auth.py（6 用例） | `.venv/bin/python -m pytest tests/test_auth.py -q` | **红**：ModuleNotFoundError: No module named 'base.tenants.auth' | `e675fe0` |
| T02b | base/tenants/auth.py（login_user/login_service/logout+AuthError；pbkdf2 单一来源）、data/synthetic/seed.py（改为导入 base 实现） | 同上 + 全量 pytest | **绿**：13 passed（auth+seed）；全量 36 passed | `2e82ddd` |
| T03a | tests/test_rbac.py（12 组合参数化穷举+命名 4 例+fail-closed+矩阵字面量） | `.venv/bin/python -m pytest tests/test_rbac.py -q` | **红**：ModuleNotFoundError: No module named 'base.tenants.rbac' | `5dbec5f` |
| T03b | base/tenants/rbac.py（ROLE_MATRIX design §3 逐字+authorize 纯函数） | 同上 + 全量 pytest | **绿**：17 passed；全量 53 passed | `c58b21a`（amend 修正用例数笔误，§六#10） |
| T04 | base/tenants/db.py（open_tenant_db 受控入口）、tests/test_scoping.py（12 用例）、apps/service/main.py（chat/dashboard 取数改走本层）、data/synthetic/seed.py（脚本直跑 sys.path 自举） | `.venv/bin/python -m pytest tests/test_scoping.py -q`；全量 pytest；`accept_skeleton.py` | 12 passed；全量 65 passed；accept_skeleton 11/11 ×2 | `9b152f2` |
| T05a | tests/test_seats.py（6 用例） | `.venv/bin/python -m pytest tests/test_seats.py -q` | **红**：ImportError: cannot import name 'SeatError' | `f559f48` |
| T05b | base/tenants/auth.py（check_seats+SeatError 接入 login_user） | 同上 + 全量 pytest | **绿**：seats+auth 12 passed；全量 71 passed | `8d1dd00` |
| T06a | tests/helpers.py、tests/test_middleware.py（8 用例）、tests/test_service_accounts.py（6 用例，§六#4） | `.venv/bin/python -m pytest tests/test_middleware.py tests/test_service_accounts.py -q` | **红**：13 failed, 1 passed（唯一 passed=既有白名单 /api/health） | `d180f55` |
| T06b | apps/service/main.py（request_id 中间件/require_auth/统一包络/denied/login+logout+users 端点/chat 去 tenant_id）、base/tenants/auth.py（resolve_token）、base/audit/log.py（仅文档串 C02） | 同上 + 全量 pytest | **绿**：14 passed；全量 85 passed；accept_skeleton 旧契约检查 2 FAIL（T10 迁移红证据） | `544ea81` |
| T07 | apps/service/static/widget.html、widget.js | 真实浏览器（IAB）DOM 快照逐步操作 | 登录表单渲染→agent_1 登录"已登录：agent_1"→"我要退款"得 resolved+SO-1-001+非模型判定角标→登出回登录表单（已登出） | `fddc76c` |
| T08 | apps/service/main.py（dashboard:view 鉴权+单租户渲染+已登录横幅）、apps/service/templates/dashboard.html | curl 双租户交叉 | admin_1 HTML 只含 retail_demo_1/不含 retail_demo_2；admin_2 反之；无 token 401；viewer 200；全量 85 passed | `7e64737` |
| T09 | tests/pen_test_tenant.py（15 例）、pytest.ini（收集模式只增不减，§六#6） | `.venv/bin/python -m pytest tests/pen_test_tenant.py -q`；全量 pytest | 15 passed；修正后全量 100 passed | `08000a7`（amend 修正收集范围与 commit 信息，§六#6） |
| T10 | scripts/accept_skeleton.py（登录步骤+Bearer+check5 结构化 A-2①+check8 强化；其余语义不变，EXPECTED_CHECKS 仍 11） | `.venv/bin/python scripts/accept_skeleton.py` ×2；grep 确认 4 个既有测试文件无 API 契约耦合 | 11/11 全 PASS ×2；全量 100 passed；红证据=T06b 后检查 2 FAIL（§四） | `2827145` |
| T11 | scripts/accept_tenant.py（design §10 八检查项） | `.venv/bin/python scripts/accept_tenant.py` ×2 | 8/8 全 PASS ×2，exit 0，两次一致（完整输出 §五） | `15e992e` |
| T12 | IMPLEMENTATION_STATUS.md（F-01 已实现 Demo 薄层+边界；FR-B01/B08/B09/F-06 据实；生产加固边界声明） | 人工逐行对照代码（每行可指文件） | A 产品段仍全"未做"；合成标注首部保留 | `84ab9ff` |
| T13 | scripts/control_plane_manifest.txt（19→22 项重算）、scripts/protected_baseline.txt（31 项重算）、scripts/check_network.py（白名单登记，§六#7）、docs/process/G1-gate用例清单.md（权威源同步，§六#1） | `bash scripts/gate.sh` | 13 项 ALL PASS（用例 10：22 文件哈希一致；用例 12：31 文件基线一致） | `a33d7f5` |
| T14 | specs/b-m2-tenant-isolation/RETURN.md（本件） | gate.sh ×2 / accept_skeleton ×2 / accept_tenant ×2 / pytest / 渗透套件 | 全绿，各两次一致 | 见本 commit |

## 二、TDD 红绿证据（T02/T03/T05/T06）

| 任务 | 红（先提交） | 绿（后提交） |
|---|---|---|
| T02 | `pytest tests/test_auth.py -q` → `ModuleNotFoundError: No module named 'base.tenants.auth'`（e675fe0 只含测试文件） | `pytest tests/test_auth.py tests/test_seed.py -q` → `13 passed`；全量 36 passed（2e82ddd） |
| T03 | `pytest tests/test_rbac.py -q` → `ModuleNotFoundError: No module named 'base.tenants.rbac'`（5dbec5f 只含测试文件） | `pytest tests/test_rbac.py -q` → `17 passed`；全量 53 passed（c58b21a） |
| T05 | `pytest tests/test_seats.py -q` → `ImportError: cannot import name 'SeatError'`（f559f48 只含测试文件） | `pytest tests/test_seats.py tests/test_auth.py -q` → `12 passed`；全量 71 passed（8d1dd00） |
| T06 | `pytest tests/test_middleware.py tests/test_service_accounts.py -q` → `13 failed, 1 passed`（唯一 passed=既有白名单 /api/health）（d180f55 只含 tests 三件） | 同命令 → `14 passed`；全量 85 passed（544ea81） |
| T10 迁移红 | T06b 后 `accept_skeleton.py` → `FAIL 检查2 退款 resolved/...（request_id=None）`（无 token 401 致旧契约断言失败；设计内中间态，specs.md S9 授权迁移） | 迁移后 11/11 ×2（2827145） |

## 三、门禁与渗透证据

- `bash scripts/gate.sh` 连跑两次：`ALL PASS（13 项用例）`（T13 后基线：用例 10=22 文件、用例 12=31 文件）。
- `pytest` 全量：`100 passed`（含渗透套件 15 例）；`pytest tests/pen_test_tenant.py -q` 单独：`15 passed`。
- 渗透套件覆盖（design §8 清单逐条）：ID 枚举逐字节一致、会话越权、看板串租（admin_1 HTML 不含 retail_demo_2 且单行六计数逐项相等）、Agent 越权全组合（svc×dashboard/admin:users、svc 跨租户、viewer×chat、agent×admin:users + admin 合法对照）、伪造 token×3、revoked token、路径穿越 4 例（数据层直测+API 层 body tenant_id 不被采信）、SO-2-001 文本不泄漏；每例断言 denied 审计恰 1 行（E_VALIDATION 类与合法路径除外）。**越权用例 100% 拦截（F-01 验收）**。

## 四、accept_tenant.py 完整输出（两次）

```text
【运行 1】exit=0
合成演示数据已生成：2 租户 × 3 商品 × 3 订单
合成演示账号已生成：6 用户 + 2 服务账号（凭据为合成演示值，生产禁用）
PASS 检查1 登录 24hex/错误密码 401 E_AUTH/登出立即失效/包络形状
PASS 检查2 无 token 401 E_AUTH+包络+denied 恰 1 行（tenant/session=null）
PASS 检查3 矩阵 6 组合（viewer×chat/agent×admin/svc×dashboard/svc×admin 拒；admin×chat/admin×users 过）
PASS 检查4 会话越权 404 E_CROSS_TENANT+存在/不存在响应逐字节一致
PASS 检查5 含 SO-2-001 的文本判定仅命中租户 1 库（answer 无租户 2 数据）
PASS 检查6 svc 白名单内通过/白名单外 403/跨租户 404（越权全拦截）
PASS 检查7 席位 2/2 满后第 3 登录 403 seat_limit_exceeded/登出释放后可登录
PASS 检查8 成功路径该请求恰 3 行审计 received→judged→metered

共 8 项检查，8 项 PASS（期望 8）
验收结论：全部 PASS

【运行 2】exit=0（逐行与运行 1 一致，仅 token/request_id 不同——design §10 允许不比）
（同上 8 项 PASS；共 8 项检查，8 项 PASS（期望 8）；验收结论：全部 PASS）
```

## 五、accept_skeleton.py 完整输出（两次，迁移后）

```text
【运行 1】exit=0
合成演示数据已生成：2 租户 × 3 商品 × 3 订单
合成演示账号已生成：6 用户 + 2 服务账号（凭据为合成演示值，生产禁用）
PASS 检查1 健康检查 {ok:true}
PASS 检查2 退款 resolved/billable/桩标注/订单号来自库（request_id=req-e1ccffdc0256）
PASS 检查2b 同 session 两条消息不新建会话
PASS 检查3 投诉 escalated/billable=false
PASS 检查3b 拆封退款：包级 block 拦截/不渲染模板/不计费/judged.intent=null
PASS 检查4 未命中 unresolved + fallback_answer
PASS 检查5 看板标注齐全 + 租户 1 行六计数结构化逐项=预期值
PASS 检查6 widget 源码字面含 合成演示数据/非模型判定
PASS 检查7 三类判定各 3 行审计（resolved→metered，其余→responded）
PASS 检查8 租户 2 零对话零计量（跨租户不泄漏）
PASS 检查9 重算数 == billable_events 行数（recompute=2 events=2）

共 11 项检查，11 项 PASS（期望 11）
验收结论：全部 PASS

【运行 2】exit=0
（同上 11 项 PASS；request_id=req-42fefce7efd1 等；共 11 项检查，11 项 PASS（期望 11）；验收结论：全部 PASS）
```

## 六、偏差清单（10 条）

1. **T00 用例清单同步顺延至 T13**：权威源《G1-gate用例清单.md》含 G1 签收后的 D3 批注（受保护文件），T00 若同步将使 gate 用例 12 立即红且基线更新任务在 T13——按 design §9"基线更新仅限 T13"把该文件的同步+重登记并入 T13 授权 commit；T00 的"diff=0"目标对该文件延至 T13 达成，其余文件 T00 即 diff=0。
2. **pbkdf2 单一来源**（T02b）：design 未指明哈希实现归属；为避免 seed.py 与 auth.py 两份 `PBKDF2_ITERATIONS=100_000` 常量漂移，实现定于 `base/tenants/auth.py`，seed.py 导入（数据目录依赖 base 层方向正确），并为此在 seed.py 增加脚本直跑 sys.path 自举。
3. **seed.py sys.path 自举落在 T04 commit**：T02b 的导入使 `accept_skeleton.py` 以 `python data/synthetic/seed.py` 子进程直跑时 `import base` 失败（脚本方式 sys.path[0]=脚本目录），T04 内修复并全量回归。
4. **tests/test_service_accounts.py 在 T06a 创建**：tasks.md T06 未点名，但 design §8 测试文件清单与 specs.md S5 验证行均引用该命名文件；按文件清单落位（svc×dashboard 组合因 dashboard 鉴权 T08 才落地，留 T09 渗透套件覆盖）。
5. **helpers.start_server 无 tmpdir 参数**：design §8 写 `start_server(tmpdir)`；实际服务进程相对路径（data/tenants、logs/）由 cwd 决定，无法逐用例重定向而不改装配层——采用与验收脚本同源的"每用例 reseed+truncate"（design 同段要求"每用例前重置种子库与审计日志"），隔离强度等价。
6. **pen_test_tenant.py 默认收集修正**（T09 amend）：design 命名 pen_test_tenant.py（非 test_ 前缀）不被 pytest 默认模式收集，"pytest 全绿（含渗透套件）"一条命令不可验；pytest.ini 增 `python_files = test_*.py pen_test_*.py`（只增不减）。同时修正 T09 commit 草稿中"全量 100 passed"的错误表述（当时实际两段 85+15）。
7. **check_network.py 白名单登记**（T13）：T13 任务清单未显式列出，但 design §8/§10 强制 accept_tenant.py 与 tests/helpers.py 使用与 accept_skeleton 同源的 urllib 127.0.0.1 自起自停执行规则；白名单类别（"127.0.0.1 自起自停探针/重放"）语义不变，登记≠豁免外部出站，非削弱。审计如认定需用户另行批准，此条为唯一待裁项。
8. **T07 手动验证以 DOM 快照替代截图**：真实浏览器（IAB）逐步操作+DOM 快照取证（任务允许"截图/DOM 描述"二选一）。
9. **users.display_name 种子值**：design §2 未给显示名值；以 username 填充（最小合成值，不编造人名）。
10. **两次 commit message 笔误 amend**：T03b 用例数 18→17、T09 收集范围表述，均未推送、同任务窗口内修正（solutions/0005 规则）。

## 七、边界与不做清单（照任务纪律未触碰）

判定四级顺序与场景包逻辑未改（judge.py 全切片零改动，渗透对照合法路径证明）；无审批流/用户管理 UI/生产加固/真模型/RAG/A 产品代码；零新增第三方依赖（hashlib/secrets/hmac/sqlite3/json/re 全标准库 + 既有 fastapi/uvicorn/pytest）；F-07 审批分离未做（M3）；token 明文存库/无 HTTPS/无 CSRF/固定合成密码已在诚实矩阵标注。
