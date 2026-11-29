# Design — FE1-OPT 技术设计

> 依赖白名单：零新增运行时依赖（无 npm/node 构建链进入前端；`node:test` 仅开发期验证工具）。离线四步兼容，断网口径不变。

## 1. O1 单源化（双侧同构）

`route()` 删除 `var zneed = {...}`，改为从已渲染导航读取：

```js
var navNeed = {};
document.querySelectorAll("#main-nav a[data-nav][data-need]").forEach(function (a) {
  navNeed[a.getAttribute("data-nav")] = a.getAttribute("data-need");
});
if (navNeed[name] && !hasAction(navNeed[name])) name = "chat";
```

`controlplane` 原有的 admin:users 兜底自然由 `data-need` 覆盖，不再单独硬编码。A 侧 `ZONES` 与 B 侧不同，但 `route()` 函数体两侧逐字一致（O4 对拍成立）。

## 2. O3 pure.js 形状（两侧同构复制，非跨侧 import）

新建 `apps/service/static/console/pure.js` 与 `apps/factory/static/console/pure.js`（逐字相等）。UMD 风格同时满足浏览器与 Node：

```js
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.FE1_PURE = api;
})(typeof window !== "undefined" ? window : null, function () {
  "use strict";
  // esc / fmtCents / parseStatementCsv / roiMetricValue / statusClass 纯函数
  return { esc: esc, fmtCents: fmtCents, parseStatementCsv: parseStatementCsv,
           roiMetricValue: roiMetricValue, statusClass: statusClass };
});
```

两侧 `index.html` 在 `app.js` **之前**加 `<script src="/console/pure.js">` / `<script src="/factory/console/pure.js">`；`app.js` 顶部用 `var P = window.FE1_PURE;` 取值，删除同名本地定义。`tests/web/test_console_routes.py::test_asset_self_references_match_routes` 仍绿，路由白名单扩展名已含 `.js`。

`tests/web/pure.test.js` 用 `node:test` + `node:assert/strict`，`require("../apps/service/static/console/pure.js")` 单侧取样（两侧逐字由 Python 桥接测试保证）；Python 桥接 `tests/web/test_console_pure_parity.py` 断言两侧 sha256 相等、app.js 无同名函数定义、子进程 `node --test tests/web/pure.test.js` rc=0 并记录版本。

## 3. O2/O4/O5 静态断言实现

均在 `tests/web/` 新增 Python 文件，读静态资产文本做正则/片段断言，不启动浏览器（FE1 既有风格）：

- `test_console_structure.py`：解析 `<nav id="main-nav">` 段提取 `data-nav`/`data-need`，与 app.js 的 `ZONES` 数组比对；功能区 `data-zone` 集合与 `data-action` 关键集合用显式期望表（来自 FE1 手测清单，只增不减）。
- `test_console_parity.py`：按函数签名边界（如 `^function NAME\(` 到下一个顶层 `^function ` 或文件尾）切片比对；豁免块清单显式写在测试内常量。
- `test_no_bare_interp.py`（并入 structure 文件亦可）：正则匹配 `html \+=`/`innerHTML =` 行中的 `+ <ident>.` 模式，要求紧跟 `esc(`；纯数字索引与字面量白名单逐条注释。

反向红演练：执行会话分别注入一处违例 → 对应测试 FAIL → `git checkout` 还原 → checksum 复算一致，结果落 EXECUTION-NOTES；审计会话抽检至少一处独立重做。

## 4. O6/O7 minimal 改动

- `showMsg(text, cls)`：把 `setTimeout(...8000)` 包在 `if (cls !== "error")` 内；`error` 分支保持显示。两侧同构（O4 对拍块含 showMsg，改动后仍须逐字一致）。
- `DEMO_ACCOUNTS` 头部注释加「合成演示值 · 生产前必须移除 · 禁止用于真实登录」；账号密码字面值零改动，静态断言在场。

## 5. O8 对齐文本清单（两仓双写）

| 文件 | 原文 | 对齐后 |
|---|---|---|
| `specs/frontend-fe1/specs.md` S2 | `按 answer_source 动态切换` | `按端点返回 mode 动态切换（B 侧响应无 answer_source 字段）` |
| 同上 S4 | `服务账号（actions=["chat:send"]）仅见对话台` | `仅见对话台与售后与退款（reopen 真值 chat:send），三硬拒动作机制级不可见` |
| `specs/frontend-fe1/tasks.md` T05 | `answer_source/mode 驱动` | `mode 驱动` |
| `specs/frontend-fe1/RETURN.md` | `tests/web/ 3 新文件登记` | `4 个文件（含空 __init__.py）` |
| 同上 | `2 个 main.py 各 2 行接线` | 加注 `另 3 行为注释/空行，接线恰 2 行` |

工作区权威源先改，T07 随批同步 demo 副本；`AUDIT.md`/`SIGNOFF.md` 零 diff。

## 6. 任务序列摘要

T00 前置+同步+探针 → T01 O1 单源 → T02 O2 完整性断言（反向红①）→ T03 O3 pure.js+Node 测试 → T04 O4 一致性断言 → T05 O5 转义收敛（反向红②）→ T06 O6 错误常驻 → T07 O7+O8 标记与文档对齐 → T08 终态回归+RETURN+停止交审计。详见 tasks.md。
