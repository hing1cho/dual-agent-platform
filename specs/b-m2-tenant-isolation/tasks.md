# Tasks — B M1 切片 2 任务清单（初级工程师标准）

> 执行纪律：按序执行，每任务一 commit（信息格式 `T0x: 标题`）。T02/T03/T05/T08 强制 TDD（先红后绿，红绿证据入 RETURN.md）。
> **派发前置**：G1 已落地（specs/gates-g1-g3/RETURN-g1.md 存在且 gate.sh 13 项 PASS）。不满足→停止条件⑥（交回计划会话，不得开工）。
> **停止条件（任一触发即停，写报告交回，不许即兴发挥）**：① Python<3.10 或依赖装不上；② spec/design 歧义或矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入清单外依赖；⑥ G1 未落地。
> **范围纪律**：只做本清单。不做审批流/用户管理 UI/生产加固/A 产品/任何顺手优化。**判定四级顺序与场景包逻辑不触碰**。
> 路径约定：`仓库`=论证目录/demo；任务内相对路径相对仓库根，命令从仓库根执行。

---

## T00 文档同步与基线

1. 从论证目录整份覆盖：`AGENTS.md`、`docs/`（全部，含总汇 §9 裁决版、契约 §6、变更单）、`specs/b-m2-tenant-isolation/` 四件、`specs/gates-g1-g3/` 四件、`handoffs/`（本切片一对指令）。覆盖后与论证目录 diff=0。
2. 仓库 AGENTS.md 仅改两处：①当前阶段段替换为："**已开工。当前切片：B M1 切片 2 租户隔离（specs/b-m2-tenant-isolation/），G1 已落地。执行=独立 agent，审计=新上下文，merge 与验收签字=用户。G2/G3 待本切片签收后执行。**"；②命令段确认含 `bash scripts/gate.sh`（G1 已加，不在则补）。
3. 基线自检：`bash scripts/gate.sh` 13 项全 PASS（基线不绿→停止条件⑥）。
4. commit `T00: 切片2文档同步+基线自检`。

## T01 身份库 schema 与种子扩展

1. 扩展 `data/synthetic/seed.py`：建 `data/tenants/platform.db`（design §1 四表 DDL，逐字）；按 design §2 逐字插入 2 租户/6 用户/2 服务账号；pbkdf2 哈希+每主体独立 salt；幂等（重跑先删 platform.db）。保留既有租户库逻辑不变。
2. 扩展 `tests/test_seed.py`：platform.db 存在且 tenants=2/users=6/service_accounts=2；admin_1 密码 hash 可用同算法+salt 复核；svc_after_sales_1 actions=="[\"chat:send\"]"；幂等重跑计数不变。
3. `.venv/bin/python -m pytest tests/test_seed.py -q` 全绿；运行 seed.py 打印含"合成演示账号已生成"。
4. commit `T01: 身份库schema+合成主体种子`。

## T02 认证核心（TDD）

1. **先写** `tests/test_auth.py`：`login_user(ok)`→token 24 位 hex；错密码→AuthError；`login_service(ok)`→actions 白名单；`logout` 后 token 失效；同用户并发多 token 各自有效。
2. 跑测试看它失败。写 `base/tenants/auth.py`：`login_user(db, username, password)`、`login_service(db, client_id, client_secret)`、`logout(db, token)`（全部经 platform.db；失败统一 AuthError，不区分原因）。
3. 转绿；commit 两个：`T02a: 认证测试（预期红，只提交 tests/test_auth.py）`、`T02b: 认证实现（转绿）`。

## T03 RBAC 纯函数（TDD）

1. **先写** `tests/test_rbac.py`：`authorize(user/admin, "chat:send")` True；viewer×chat:send False；agent×admin:users False；viewer×dashboard:view True；service×白名单内 True；service×白名单外/未知动作 False；**4 主体角色 × 3 动作全组合参数化穷举**（矩阵逐字对齐 specs.md S3 表）。
2. 跑测试看它失败。写 `base/tenants/rbac.py`（design §3 逐字矩阵 + authorize 纯函数）。
3. 转绿；commit `T03a: RBAC测试（预期红）` / `T03b: RBAC实现（转绿）`。

## T04 数据访问层作用域

1. **先写** `tests/test_scoping.py`：`open_tenant_db("retail_demo_1")` 打开正确库；`"retail_demo_1/../platform"`、`".."`、`"platform"`、未注册 id → ScopeError；注册表校验来自 platform.db。
2. 跑测试看它失败。写 `base/tenants/db.py`：`open_tenant_db(tenant_id)`（design §5：正则 `^[A-Za-z0-9_]+$` + 注册表校验 + 只读模式参数）；替换 main.py/dashboard/judge 取数入口全部走本层（judge 函数签名不变）。
3. 转绿；全量 pytest 确认无回归；commit `T04: 数据访问层租户作用域`。

## T05 席位薄层（TDD）

1. **先写** `tests/test_seats.py`：tenant2 有效 token 数<2 时登录成功；=2 时第 3 个登录 SeatError；logout 释放后可登录；tenant1（limit 5）不触发；service token 不占人类席位。
2. 跑测试看它失败。写 `base/tenants/auth.py` 内 `check_seats(db, tenant_id)`（design §2 席位规则）接入 login_user。
3. 转绿；commit `T05a: 席位测试（预期红）` / `T05b: 席位实现（转绿）`。

## T06 中间件 + denied 审计 + 错误包络（TDD）

1. **先写** `tests/helpers.py`（start_server/login/post/get，subprocess+urllib，**禁用 TestClient**——需 httpx 不在锁文件；执行规则照 accept_skeleton §9）与 `tests/test_middleware.py`（tmp_path 重建种子库）：无 token /api/chat → 401 E_AUTH 包络+denied 1 行；坏 token 同；viewer chat → 403 E_FORBIDDEN+denied 1 行；跨租户 session（agent_1 token + tenant2 session_id）→ 404 E_CROSS_TENANT+denied 1 行且两响应（存在/不存在 session）逐字节一致；成功路径审计 3 行；空 text → 422 E_VALIDATION 且无审计行；错误体形状=契约 §2（code/message/request_id 三键）。
2. 跑测试看它失败。改 `apps/service/main.py`：request_id 中间件入口生成；`require_auth(action)` dependency；全错误路径统一包络；denied 行写 `base/audit/log.py`（复用，step="denied"）；/api/auth/login、/api/auth/logout、/api/tenant/users 端点落地；/api/chat body 去 tenant_id（design §6）。
3. 转绿；commit `T06a: 中间件测试（预期红）` / `T06b: 中间件实现（转绿）`。

## T07 Widget 登录化

1. 改 `apps/service/static/widget.html` + `widget.js`：登录表单（用户名/密码；演示账号下拉提示：admin_1/agent_1/viewer_1/admin_2/agent_2/viewer_2 + "凭据为合成演示值"）；token 存 JS 内存；所有 fetch 带 Authorization；401/403 显示包络 message；租户下拉删除；横幅保留"合成演示数据"，追加"非模型判定"角标不变。
2. 手动验证：起服务，登录 agent_1 发"我要退款"→正常回复；登出后请求→提示登录。截图/DOM 描述入报告。
3. commit `T07: widget登录化`。

## T08 看板按登录租户渲染

1. 改 `apps/service/templates/dashboard.html` + main.py 路由：`dashboard:view` 鉴权；仅渲染登录租户 1 行 6 计数；页首横幅追加"已登录：{username}"；**HTML 不得出现他租户名称或计数**。
2. 手动验证：admin_1 登录看板只见租户 1 行；admin_2 只见租户 2 行。
3. commit `T08: 看板租户渲染`。

## T09 渗透测试套件

1. 写 `tests/pen_test_tenant.py`（tests/helpers.py 起服务 + tmp_path 种子；**禁用 TestClient**）：**必含**（design §8 清单逐条）——ID 枚举一致响应、会话越权、看板串租（admin_1 的 dashboard HTML 不含 "retail_demo_2" 且计数为租户 1 值）、Agent 越权全组合（svc×dashboard/admin:users、svc 跨租户、viewer×chat、agent×admin:users）、伪造 token/revoked token、路径穿越 4 例、SO-2-001 文本不泄漏。每例断言 denied 审计恰好 1 行（E_VALIDATION 类除外）。
2. 全绿；commit `T09: 跨租户渗透测试套件`。

## T10 既有验收脚本迁移（不削弱）

1. 改 `scripts/accept_skeleton.py`：新增登录步骤（admin_1）；全部请求带 Bearer；check 5 改每租户行结构化逐项断言（A-2①，废除 `">1</td>"` 泛匹配）；其余检查语义不变；EXPECTED_CHECKS 仍 11。
2. 迁移既有 4 个测试文件中涉及 API 契约的断言（错误体/租户参数）到新契约——**断言强度只增不减**；test_judge/test_meter 逻辑断言不动。
3. 全量 pytest + accept_skeleton 连跑两次全 PASS；红绿证据入 RETURN。
4. commit `T10: 既有检查迁移到鉴权契约（只增不减）`。

## T11 一条命令验收 accept_tenant.py

1. 写 `scripts/accept_tenant.py`：严格按 design §10 执行规则与 8 检查项落地；EXPECTED_CHECKS=8；逐项 PASS/FAIL；全过 exit 0。
2. 连跑两次：检查项集合/计数/退出码一致（不比 token/request_id/ts）。
3. commit `T11: 一条命令验收（租户隔离）`。

## T12 诚实矩阵

1. 更新 `IMPLEMENTATION_STATUS.md`：F-01 行"已实现（Demo 薄层）"+边界（token 明文/无 HTTPS/无 CSRF/固定密码=合成演示/审批分离未做）；FR-B01 行"渠道可达（widget 鉴权化）"；其余行据实。
2. 自查：每行能在代码指出对应文件；不夸大。
3. commit `T12: 诚实矩阵更新`。

## T13 门禁基线更新（授权任务）

1. 更新 `scripts/control_plane_manifest.txt`：追加 base/tenants/auth.py、rbac.py、db.py 并重算全部条目。
2. 更新 `scripts/protected_baseline.txt`：重算（本切片改动的受保护文件以现状登记）。
3. `bash scripts/gate.sh` → 13 项全 PASS（含更新后的用例 10/12）。
4. commit `T13: 门禁基线授权更新`。

## T14 收尾与返回报告

1. 全量回归：gate.sh 13 项 + accept_skeleton 11/11 + accept_tenant 8/8，各连跑两次一致。
2. 写 `demo/specs/b-m2-tenant-isolation/RETURN.md`：每任务 {改动文件, 验证命令, 输出摘要, commit hash}；T02/T03/T05/T06 红绿证据；accept_tenant/accept_skeleton 完整输出；渗透套件全绿输出；偏差清单（没有写"无"）。
3. commit `T14: 切片2收尾+返回报告`。**停止，交回。不做 G2/G3（其派发另有指令）。**

---

## 返回格式

RETURN.md + 一段话总结：完成 T00–T14 / accept_tenant 8/8 / accept_skeleton 11/11 / pytest N passed（含渗透套件）/ 偏差清单。审计凭 RETURN + 仓库做两段评审。
