# Specs — FE1-OPT 批次（O1–O8 WHEN-THEN 判据）

> 权威源；检查单=`handoffs/审计指令-frontend-fe1-opt.md`。所有条款以「零后端逻辑改动、零新运行时依赖、不跨侧共享、gate 31 不扩」为前提。

## O1 可见性单源化

- WHEN 执行会话打开任一侧 `app.js` 的 `route()`；THEN 不得存在 `var zneed` 或等价硬编码 zone→action 表，兜底动作必须来自 `#main-nav a[data-nav][data-need]` 的读取结果。
- WHEN service 账号（actions 仅 `chat:send`）访问 `/#/aftersales`；THEN 「售后与退款」仍可见（其 `data-need="chat:send"` 与后端 reopen 真值一致，O8 对齐措辞），admin:approve/shadow:promote/quote:approve 三卡仍隐藏。
- WHEN viewer 访问 `/#/shadow`；THEN 回落到 `#/chat`，行为与 FE1 一致（语义不回归）。

## O2 可见性完整性断言

- WHEN 运行 `tests/web/test_console_structure.py`；THEN 对两侧分别断言：所有 `#main-nav a` 均带 `data-need`，`ZONES` 集合与导航 `data-nav` 集合全等，每个功能区容器存在且 `data-action` 按钮的关键集合与基期（FE1 手测清单）相等（只增不减）。
- WHEN 审计做反向红演练（删去任一导航项 `data-need`）；THEN 该测试 FAIL，还原后 PASS，checksum 复算一致。

## O3 纯函数抽取与 Node 测试

- WHEN 打开 `apps/{service,factory}/static/console/pure.js`；THEN 两侧文件逐字相等（Python 桥接断言 `sha256` 相等），导出同一组纯函数到 `window.FE1_PURE` 且兼容 `module.exports`（node 可 require），不含 DOM/fetch/token 引用，不引入外链。
- WHEN 两侧 `app.js` 使用 `esc`/`fmtCents`/`parseStatementCsv`/`roiMetricValue`/`statusClass`；THEN 从 `FE1_PURE` 取值，本地不再重复定义同名函数（静态断言）。
- WHEN 运行 `node --test tests/web/pure.test.js`；THEN 全绿，覆盖：`esc` 的 `&<>"` 与 null/undefined、CSV 三段按空行切分 + month 正则、`fmtCents` cents→¥ 格式、`roiMetricValue` 的纯数/dict/null 三分支、`statusClass` 仅输出白名单 class。Node 版本实测记录（基期 v22.23.4）。
- WHEN 新增 `pure.js` script 引用；THEN 两侧 `index.html` 的资产引用与路由匹配（`test_asset_self_references_match_routes` 仍绿，无 404）。

## O4 公共基座一致性断言

- WHEN 运行 `tests/web/test_console_parity.py`；THEN 两侧 app.js 的公共块逐文本相等：`ROLE_MATRIX`、`hasAction`、`api`、`errText`、`showMsg`、`showLogin`、`clearSession`、`enterApp`、`applyVisibility`、`route`。
- WHEN 比对基线差异；THEN 允许且不纳入对拍的块仅：`DEMO_ACCOUNTS`（账号不同）、`doLogin`/`doLogout`（登录路径不同）、`ZONES`（功能区不同）、各功能区渲染实现、头部注释。对拍块清单在测试内显式登记，不得 tacit 扩大豁免。

## O5 innerHTML 转义收敛

- WHEN 渲染 `kb-csv-report`；THEN 行号 `r.row` 经 `esc()` 输出（不再裸插值）。
- WHEN 渲染任意 status 徽标；THEN class 由 `statusClass(status)` 白名单映射产生，不再把 `esc(status)` 直接拼入 `class=`。
- WHEN 运行裸插值静态断言；THEN `html +=`/`innerHTML =` 拼接行中禁止出现未包 `esc(` 的动态字段插值（`d.` / `r.` / `t.` / `sp.` / `u.` / `m.`），白名单例外须逐条登记在测试注释（基期例外：纯数字索引 `i + 1`、字面量 HTML）。反向红演练=注入一处裸插值→测试红→还原→checksum 一致。

## O6 错误提示常驻

- WHEN `showMsg(text, "error")` 被调用（403 E_FORBIDDEN / 429 E_RATE_LIMIT / 一般错误）；THEN 提示区保持可见，不进入 8 秒自动隐藏分支；`ok`/普通提示仍按 8 秒隐藏。
- WHEN 手测抽查 B4（viewer 403）与限流提示；THEN `request_id` 在提示中可见且不因超时消失。

## O7 演示账号标记

- WHEN 打开双侧 `DEMO_ACCOUNTS` 定义；THEN 注释含显著警示「合成演示值 · 生产前必须移除 · 禁止用于真实登录」，静态断言在场；账号/密码字面值与 FE1 基期一致（不增删账号、不改密码）。

## O8 FE1 Minor 活文档对齐

- WHEN 打开 `specs/frontend-fe1/specs.md`；THEN S2 的 `answer_source` 改为 `mode`（B 侧响应无 `answer_source`），S4 的「服务账号仅见对话台」改为「仅见对话台与售后与退款（reopen 真值 `chat:send`），三硬拒动作机制级不可见」。
- WHEN 打开 `specs/frontend-fe1/tasks.md`；THEN T05 措辞 `answer_source/mode 驱动` 对齐为 `mode 驱动`。
- WHEN 打开 `specs/frontend-fe1/RETURN.md`；THEN protected 登记由「3 新文件」改为「4 个文件（含空 `__init__.py`）」；main.py「各 2 行接线」补口径注记「另 3 行为注释/空行，接线恰 2 行」。
- WHEN 审计核对历史件；THEN `specs/frontend-fe1/AUDIT.md` 与 `SIGNOFF.md` git diff 为零（历史件只读，Minor 只在活文档与本批 SIGNOFF 登记兑现）。两仓双写逐字一致（0014 课一）。

## 停止条件

- 任一既有 gate/pytest 用例因本批改动变红 → 停机申报（预期零回归）。
- 若 pure.js 抽取导致前端资产引用 404 或断网口径破坏 → 停机。
- 若需改后端逻辑或 manifest 才能支撑优化 → 停机申报（本批禁改）。
- 反向红演练任一处不红 → 判定为假绿守卫，停机修复断言后再继续。
