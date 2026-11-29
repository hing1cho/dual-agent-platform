# Tasks — FE1-OPT 批次

> 前置=FE1 签收 tag `fe1-signoff` + demo 工作树净态 + Node ≥18（基期 v22.23.4，`node:test` 可用）。授权=`CHANGE-PLAN-FE1-OPT-v1`（用户 2026-11-29 八条全选）。TDD a/b；每任务一 commit；任务号入 commit 信息。
> **protected 更新授权点=T02/T03；manifest 本批预期零 diff（如因任何原因需改即停机申报）**。

## T00 同步+前置+探针

demo 工作树净态复核；spec 四件+指令对迁入 demo/specs/frontend-fe1-opt/ 与 demo/handoffs/；两仓 handoffs/README 索引登记（待派发→流转中）；探针：①`node --test` 最小样例 rc=0 且版本记录 ②新增 `tests/web/*.py` 命中 protected 覆盖校验 ③静态资产 `pure.js` 不入 manifest（读 check_control_plane 脚本确认仅校验已登记行）④两侧 app.js 公共块逐字 diff 基线取证（确认 O4 对拍可行）⑤FE1 AUDIT/SIGNOFF 当前哈希留档（O8 结束复核零 diff）。commit `T00`。

## T01 O1 可见性单源化（TDD）

先写 `tests/web/test_console_structure.py` 的 `test_no_hardcoded_zneed` 双侧断言（app.js 零 `var zneed`、含 `data-need` 读取）→红；双侧 `route()` 改为从导航读 `navNeed`→绿；手测 viewer 直达 `/#/shadow` 回落与 svc 售后区可见与 FE1 一致。commit `T01a/b`。

## T02 O2 完整性断言（TDD + 反向红①）

扩 `test_console_structure.py`：导航项 `data-need` 全覆盖、`ZONES`↔`data-nav` 全等、`data-zone`/`data-action` 关键集合只增不减→红（若已有违例则修）→绿；反向红演练=删一处导航 `data-need`→FAIL→还原→checksum 一致；**protected 登记 tests/web 新文件（授权点=本行），commit 含 T02**。commit `T02a/b`。

## T03 O3 pure.js 抽取 + Node 测试（TDD）

先写 `tests/web/pure.test.js`（esc/CSV/fmtCents/roiMetricValue/statusClass 五组）与 Python 桥接 parity 测试→红；新建双侧同构 `pure.js`+两侧 index.html script 引用+app.js 改用 `FE1_PURE`→绿；`node --test tests/web/pure.test.js` 全绿、pytest 桥接全绿、`test_asset_self_references_match_routes` 仍绿；**protected 登记新测试文件（授权点=本行），commit 含 T03**。commit `T03a/b`。

## T04 O4 公共基座一致性断言（TDD）

新增 `tests/web/test_console_parity.py`，对拍块清单=`ROLE_MATRIX`/`hasAction`/`api`/`errText`/`showMsg`/`showLogin`/`clearSession`/`enterApp`/`applyVisibility`/`route`；先确认当前双侧逐字相等（T01/T03 后仍需成立）→绿；若发现漂移以 B 侧为基修复 A 侧并登记 EXECUTION-NOTES（禁 silently 扩豁免）。commit `T04a/b`。

## T05 O5 转义收敛 + 裸插值守卫（TDD + 反向红②）

新增 `test_no_bare_interp.py`（或并入 structure）：裸插值正则+白名单→红（基期 `r.row` 与 status class 两处违例）；修 `r.row` 走 esc、新增 `statusClass()` 白名单（pure.js 同步双侧）→绿；反向红演练=注入裸插值→FAIL→还原→checksum 一致。commit `T05a/b`。

## T06 O6 错误提示常驻（TDD）

静态断言 `showMsg` 的 `setTimeout` 仅在非 error 分支→红；双侧同构改 `if (cls !== "error")`→绿；实点 B4（viewer 403）与 429 提示不超时消失；O4 parity 仍绿。commit `T06a/b`。

## T07 O7 + O8 标记与文档对齐

双侧 `DEMO_ACCOUNTS` 注释升格+静态断言在场；按 design §5 清单改活文档五处（工作区权威源→demo 副本双写逐字一致），**AUDIT/SIGNOFF 哈希零 diff 复核**；两仓 handoffs/README 索引 FE1-OPT 两件移「流转中」；check_doc_numbers PASS（specs 目录 24）。commit `T07a/b`。

## T08 终态回归 + RETURN + 停止交审计

终态：pytest 全量 ×2（零回归+新族全绿）+ `node --test` ×2+gate 31 ×2+accept_final ×2 双跑一致（如实记录 rc）；check_control_plane（预期 93 零 diff）/check_protected（含新登记）/check_doc_numbers 全 PASS；断网口径冒烟（零外链+127.0.0.1）；手测清单抽查≥3 行；RETURN.md（自省三条+绝对路径清单节+反向红两处证据）；**停止，交审计**（用户亲自派发）。commit `T08`。

## 停止条件

- 任一既有 gate/pytest 因本批变红 → 停机申报（预期纯增量）。
- 静态资产引用 404 或断网口径破坏 → 停机。
- 需要改后端逻辑/manifest/gate 才能支撑 → 停机申报（本批禁改）。
- 反向红不红 → 守卫假绿，修复断言后继续。
