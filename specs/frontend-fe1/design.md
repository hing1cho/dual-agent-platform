# Design — FE1 技术设计

> 依赖白名单：零新增（无 npm/node/构建工具/CDN；纯标准库后端+原生前端）。断网口径与 deploy/install.sh 离线四步完全兼容。

## 1. 托管与接线（唯一后端改动面）

- 新增 `apps/service/routers/console.py`：APIRouter 挂 `/console`（index.html）与 `/console/{fname}`（app.js/style.css 等静态资产，白名单扩展名 + 路径穿越防护——只允许 `[a-z0-9_.-]` 单层文件名，FileResponse 固定根目录拼接，拒绝 `..`）。**FileResponse 路径=相对 cwd 的 `os.path.join("apps",…)` 写法，逐字沿用 observability.py:/widget 先例**——隐含约束"从仓库根启动 uvicorn"（install.sh WorkingDirectory=$REPO_ROOT 已保证）。
- 新增 `apps/factory/routers/console.py`：同构实现 `/factory/console`（factory 子应用内）。
- `apps/service/main.py` / `apps/factory/main.py`：各 +2 行（import + include_router）。**控制面 manifest 随批更新**（2 main.py 重算 + 2 新 router 登记；**顺手去重既有 2 行重复登记**[routers/roi.py 与 roi.py 各重复一次，2026-11-28 核对发现，93 行计数含重复]），授权=T01/T03 任务行明示（check_control_plane 头注释先例：清单仅限对应切片 tasks 明确授权的任务更新）。
- 静态资产目录：`apps/service/static/console/`、`apps/service/static/tour/`、`apps/factory/static/console/`——**不入 manifest**（widget.html/js 未登记先例；check_control_plane 仅校验已登记行，无未登记覆盖校验，T00 探针复核确认）。
- 保护范围核查：routers 新文件不受 protected_patterns 覆盖（该模式只覆盖 tests/**、scripts/check_*/accept_* 等）；tests/web/ 新测试命中 `tests/**/*.py` → T07 登记 protected_baseline.txt（commit 含任务号）。

## 2. 前端架构（双侧同构、零共享运行时）

- 每侧=单页应用：`index.html`（壳+导航+标注条+登录视图+各功能区 DOM 容器）+ `app.js`（状态与路由：hash 路由 `#/chat`、`#/knowledge`…，无框架手写）+ `style.css`（系统字体栈，无外链）。
- **按侧分目录、代码不共享**（铁律 5 目录级落实）：B/A 两侧 app.js 各自独立实现；允许同构复制但不跨侧 import（静态路径不同，复制比抽象更贴零构建纪律）。
- API 客户端（每侧 app.js 内 ~60 行）：fetch 封装带 Bearer；统一错误包络 `{error:{code,message,request_id}}` 渲染；401→登录视图，403→页面内提示。
- 状态：token/username/actions 只存 JS 模块变量（widget 先例）；session_id 存内存；刷新即回登录（演示可接受，不发明持久化）。
- RBAC 可见性：**user 登录响应无 actions 字段（仅 role）**——前端内置 role→action 矩阵表副本（与 base/tenants/rbac.py ROLE_MATRIX 逐字一致，测试断言一致性，S9⑤）；service 主体按登录响应 actions[] 渲染；仅可见性，不重复判定。既有 A 侧 HTML 视图（/api/roi/view、explanation/page、/api/poc/view、/factory/api/widget）=链接共存零触碰（roi.py/cpq.py/poc.py 在 manifest，改即触发哈希检查）。
- trace 查看器（每侧内嵌组件）：GET /api/trace/{request_id} → spans 按 step 顺序渲染竖直时间线（received→judged→retrieved→responded / metered），denied 单 span 红标。

## 3. 页面与端点映射（消费面全部为既有端点，零新 API）

| 功能区 | 端点（action 已核对，2026-11-28 字段级契约报告） |
|---|---|
| B 对话台 | POST /api/chat（chat:send；响应 request_id/session_id/status/answer/mode/segment/citations/billable/synthetic[+影子态 shadow]；429 E_RATE_LIMIT） |
| B 知识工作台 | POST/PUT /api/knowledge/documents、…/publish、…/deprecate（knowledge:manage）；GET 列表与 /search（**knowledge:search**）；POST /import-csv（content=CSV 文本） |
| B 售后退款 | POST /api/after_sales/{id}/reopen（chat:send）、/api/refunds/{request_id}/approve（admin:approve）、POST /api/labels（labels:write） |
| B 影子 | POST /api/shadow/promote（shadow:promote；report=shadow_report_*.md） |
| B 看板 | /api/dashboard/metrics、/api/billing/statement（**text/csv**，month 必选）、/api/trace/{rid}（均 dashboard:view） |
| 控制面 | GET /api/tenant/users（admin:users；**仅 B 侧存在，A 侧无此端点**） |
| A 工厂问答 | POST /factory/api/chat（chat:send；citations/refused/ticket_id=条件字段） |
| A 知识管道 | /factory/api/knowledge/documents（JSON 直存/content_b64 双形态）、publish[可带 published_processes]、deprecate、/search、/import-batch（rows+dry_run）；/api/replenish+retest、/api/rate-cards（dashboard:view）+publish（knowledge:manage）（均 knowledge:manage） |
| A CPQ | /factory/api/inquiries+quick-estimate、/api/quotes（创建/issue[quote:approve]/verify/explanation+explanation/page[HTML]/outcome；详情=dashboard:view）；/api/team/quote-run（quote:write）——**无报价列表端点** |
| A 工单 | /factory/api/workorders 列表+创建、suggest、confirm-fix（fix_summary 必填）、close-visit、backfill（全部 workorder:manage；MW- 前缀；backfill 产 draft 走知识端点发布） |
| A ROI | /factory/api/roi（JSON，dashboard:view）；既有 /api/roi/view HTML 链接共存 |

请求/响应字段以 routers 实现为准（执行任务 T02/T04 第一步=逐端点读源抄字段，不凭本表猜字段名；发现本表与源不符→以源为准并在 EXECUTION-NOTES 登记）。**已知形状要点**：B/A login 响应均无 actions（user 分支仅 role，service 分支有 actions）；A 侧无 kb 列表/tenant/users/报价列表端点；A publish 可带 published_processes；explanation 页面路径=`explanation/page`。

## 4. 演示动线页

`apps/service/static/tour/index.html`+`tour.js`：幕序数据内联 JS 常量（来源=验收剧本-v0.2，逐幕：账号/话术/深链/期望）；纯静态零 API；localStorage 记勾选进度可接受（纯 UI 进度，非凭据）。

## 5. 测试策略与验收

- 演示空态与前置（2026-11-28 审计清单）：空态文案+操作指引组件（公共）；动线页首幕嵌入"演示前置检查"（B 看板有数=先发对话/回放提示；A RAG 答出=先 publish 或 POC 一键装载 machining 模板提示；retail_demo_2 席位=2 提醒演示勿开第 3 个并发 tab；限流 5 rps 正常人工操作不触发）；影子 promote 直接用 exports/ 现成 9 份报告。
- tests/web/（**目录带 __init__.py，tests/factory 先例**）test_console_routes.py（双侧路由 200/标注条文本/资产可达/404 防穿越）+ test_no_external_refs.py（资产零 http(s) 外链 grep 断言 + app.js/tour.js 禁 localStorage 存 token 的静态扫描——纯 UI 进度豁免）+ test_console_auth_flow.py（TestClient 走 login→带 token 调 API→401 回流的 API 层验证；**含前端 role→矩阵表副本与 rbac.py ROLE_MATRIX 一致性断言**；JS 交互逻辑不自动化，手测清单补位）。
- 终态：pytest 全量零回归（1026+新族）+ gate 31 ×2 + accept_final ×2 双跑一致 + 手测清单全过。
- 文本同步：诚实矩阵/路线图/handoffs/README 索引/check_doc_numbers 真值联动（specs 目录计数新增）。

## 6. 任务序列

T00 前置同步+探针复核 → T01 B 侧路由接线+骨架（TDD）→ T02 B 侧五区+控制面页（TDD 路由层+手测清单起草）→ T03 A 侧路由接线+骨架（TDD）→ T04 A 侧五区+动线页（TDD+清单）→ T05 断网/外链/静态扫描测试族收口 → T06 手测清单执行+文本同步 → T07 manifest/protected 登记+终态回归 ×2+RETURN+停止交审计。详见 tasks.md。
