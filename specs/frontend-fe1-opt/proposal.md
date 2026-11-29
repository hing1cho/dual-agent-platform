# Proposal — FE1-OPT 批次（前端回归防线与口径对齐）

> 日期：2026-11-29 ｜ 状态：spec 四件起草完成，待新会话执行（用户已全选八条并授权派发）
> 授权链：`CHANGE-PLAN-FE1-OPT-v1`（用户 2026-11-29「都做了吧，出执行指令，我开新会话」）
> 前置事实：FE1 已签收（tag `fe1-signoff`，demo HEAD `585bcaa`，工作树净态；AUDIT Critical=0/Important=0，Minor×4 + 证据链观察 2 只登记）；Node v22.23.4 实测 `node:test` 可用；Python 3.13.12。

## 为什么做

FE1 已把演示从终端搬到浏览器，但执行留痕暴露三类可复现风险：手测抓出三起真缺陷（指标现值三分支、快估 cents 键、资产引用路径 404）而 JS 侧零自动化；可见性真值存在导航 `data-need` 与 `route().zneed` 双源；两侧 1373 行同构 JS 仅矩阵有一致性断言。本批不新增功能面，只补**回归防线**与**口径对齐**，并把已登记的 Minor 兑现。

## 范围

O1 双源消除 / O2 可见性完整性断言 / O3 纯函数抽取 + Node 零依赖测试 / O4 公共基座逐字一致断言 / O5 innerHTML 收敛 / O6 错误提示常驻 / O7 演示账号生产前移除标记 / O8 FE1 四条 Minor 活文档对齐。逐条判据见 specs.md。

## 范围外

新增功能按钮或页面；后端逻辑与接线改动；manifest 行数变化；gate 扩项；引入 npm/构建/CDN；跨侧共享运行时；移动端/i18n；改写 FE1 的 AUDIT.md/SIGNOFF.md 历史件；重跑真模型轨或改阈值表。

## 决策点

无新增——八条均经用户全选；实现细节（pure.js 导出形状、断言块清单、对齐文本）按 design.md 与源码真值拟定，偏差以源为准并登记 EXECUTION-NOTES。

## 断言影响面盘点

- **新文件**：`apps/{service,factory}/static/console/pure.js`（2 静态资产，不入 manifest）、`tests/web/pure.test.js`（node --test）、`tests/web/test_console_structure.py`、`tests/web/test_console_parity.py`（命中 protected `tests/**/*.py`，T02/T03 授权登记）。
- **改动文件**：双侧 `app.js`/`index.html`（pure.js script 引用）、双侧 `style.css`（如 O6 需要），活文档 `specs/frontend-fe1/{specs,tasks,RETURN}.md`。
- **不改动**：`main.py`、两个 console 路由器、`scripts/control_plane_manifest.txt`（预期零 diff，与 FE1 相反）、gate 31、protected 既有行、AUDIT/SIGNOFF 历史件。
- **check_doc_numbers**：specs 目录由 23 → 24（新增 frontend-fe1-opt），脚本从文件系统推真值，T08 复核 PASS。

## 真实性边界

本批优化不扩大能力宣称：`/tour` 非 UI 幕仍口播指引；ROI 知识命中率仍挂起；model 轨 401 挂起状态不变。O6 只改提示留存时长，不新增权限判定；O5 只收敛转义，不改变响应字段消费口径。
