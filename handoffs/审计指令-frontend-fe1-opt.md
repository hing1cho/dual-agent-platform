# 审计指令 — FE1-OPT 批次（前端优化）

> 用法：执行会话 T08 停机后，新开会话（审计会话）整段粘贴。权威源=`specs/frontend-fe1-opt/specs.md`；本件为检查单。

## 审计范围

`specs/frontend-fe1-opt/` O1–O8 全部 WHEN-THEN 条款 + tasks 停止条件 + FE1 既有能力零回归（S1–S9 语义不倒退）+ 铁律 1/5/6/7/9。

## 检查单（逐条取证）

- **O1 单源**：双侧 `app.js` grep `var zneed` 零命中 + 导航 `data-need` 读取在场；实点 viewer 直达 `/#/shadow` 回落、svc 售后区可见、三硬拒动作隐藏，与 FE1 审计结论逐项一致（语义不回归=PASS 前提）。
- **O2 完整性**：`test_console_structure.py` 三断言（导航全覆盖 / `ZONES`↔`data-nav` 全等 / `data-zone`+`data-action` 关键集合只增不减）在场；独立反向红一处（删 `data-need`→红→还原→checksum 一致）。
- **O3 pure.js**：两侧 pure.js sha256 相等且零 DOM/fetch/token；`window.FE1_PURE` 与 `module.exports` 双通道在场；app.js 无同名函数定义；`node --test tests/web/pure.test.js` 独立复跑全绿（记录 Node 版本）；两侧 `/console/pure.js`、`/factory/console/pure.js` curl 实点 200，`test_asset_self_references_match_routes` 仍绿；零外链断言覆盖新资产。
- **O4 parity**：`test_console_parity.py` 对拍块清单与 design §3 一致，逐块独立重算相等；豁免块仅账号表/登录路径/ZONES/功能区渲染/头部注释，tacit 扩豁免=Important。
- **O5 转义**：`r.row` 走 esc、status class 由 `statusClass()` 白名单产出；裸插值断言在场且独立反向红一处（注入→红→还原→checksum）。
- **O6 错误常驻**：`showMsg` 的 `setTimeout` 仅在非 error 分支；实点 403（viewer 发消息）与 429 提示不超时消失；O4 parity 仍绿。
- **O7 标记**：双侧 DEMO_ACCOUNTS 生产前移除警示在场；账号/密码字面值与 FE1 基期逐字相等（git diff 只命中注释行）。
- **O8 对齐**：design §5 五处活文档逐一对账（两仓双写 sha256 相等）；`specs/frontend-fe1/{AUDIT,SIGNOFF}.md` git diff 零（历史件被改=Critical）；check_doc_numbers PASS（specs 目录 24）。
- **零回归**：后端 diff 面（git diff --name-status 对 base/golden/judge/gateway/rbac/种子/库 schema/main.py/console 路由器/manifest）=空；gate 31 ×2、accept_final 6/6 ×2、pytest 全量零回归、check_control_plane/protected 全 PASS，双跑日志结论层一致（假绿/瞒报=Critical）。
- **断网与空态**：零 http(s)/data: 外链（含新 pure.js）；token 禁落 localStorage；FE1 五项演示空态抽查零假数，ROI 挂起指标不填估计值。
- **铁律 6 反向红**：审计侧任选一处本批新增断言独立削弱演练（与 O2/O5 执行侧演练不重复更好）。

## 分级与产出

Critical=后端逻辑被改动 / FE1 历史件被改 / 双跑假绿；Important=双源未消除 / 守卫假绿 / 跨侧共享运行时 / 断网口径破坏；Minor=措辞或登记口径差。
产出 `AUDIT.md`（specs/frontend-fe1-opt/）逐条 PASS/FAIL + 证据路径（可按本文命令复算）+ 结尾「可签收/需修复」结论。
