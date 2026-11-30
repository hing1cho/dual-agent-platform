# RETURN — FE1-OPT 批次执行回报

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费
> 执行会话 2026-11-29；spec 权威源=specs/frontend-fe1-opt/ 四件；本件只回执，不改口径。

## 交付清单（O1–O8 全部落地）

- **O1** 可见性单源：双侧 `route()` 删 `var zneed` 硬编码，改从导航 `data-need` 读取；viewer 回落/svc 售后可见/admin 控制面兜底语义不变。
- **O2** 完整性断言：`tests/web/test_console_structure.py` 三断言（导航全覆盖 / `ZONES`↔`data-nav` 全等 / `data-zone`+`data-action` 关键集合只增不减）+ 反向红①（删 B 侧 shadow `data-need` → FAIL → 还原 checksum 一致）。
- **O3** pure.js：双侧同构 UMD 纯函数族（sha256 `ee91cd5c5c3b3e10cd2a3ff16ea40ebf01cad3ee7e57ebc096b31dd272c293d1`），`node --test` 5/5 零新增依赖；双侧 index.html pure.js 先于 app.js 加载；五路由实点 200。
- **O4** parity：`tests/web/test_console_parity.py` 10 公共块 + FE1_PURE 绑定块逐字对拍，3 passed，豁免块显式登记。
- **O5** 转义收敛：`r.row` 两处补 esc、status class 走 `statusClass()` 白名单、裸插值扫描器（修假阴性）+ 反向红②（注入 service:385 裸插值 → FAIL → 还原 checksum 一致）。
- **O6** 错误常驻：`showMsg` 的自动隐藏仅在非 error 分支；403/429 的 `request_id` 不因 8 秒超时消失。
- **O7** 演示账号警示升格：「合成演示值 · 生产前必须移除 · 禁止用于真实登录」双侧在场，账号/密码字面值零改。
- **O8** FE1 四条 Minor 活文档对齐：specs.md S2/S4、tasks.md T05、RETURN.md 两处 + 手测清单 B15，两仓双写；AUDIT/SIGNOFF 历史件哈希逐位相等零 diff。

## 改动面

- 新增：`tests/web/test_console_structure.py`、`test_console_pure_parity.py`、`test_no_bare_interp.py`、`test_error_persistence.py`、`test_demo_account_warning.py`、`test_console_parity.py`、`pure.test.js`、双侧 `pure.js`。
- 修改：双侧 `app.js`/`index.html`；FE1 活文档五处（两仓）；`protected_baseline.txt` 154→160 行；两仓 AGENTS/handoffs 索引。
- **零改动**：`main.py`、两个 console 路由器、`scripts/control_plane_manifest.txt`（93 行零 diff）、gate 31、judge/gateway/rbac/种子/库 schema/既有端点、FE1 的 AUDIT.md/SIGNOFF.md。

## 终态证据（如实记录，不宣称未达成的全绿）

| 项 | 结果 |
|---|---|
| pytest 全量 ×2（批准流程） | **1087 passed**（2306.85s）/ **1087 passed**（2395.06s），均 rc=0，双跑一致；日志 `/tmp/fe1opt_pytest_pass{1b,2}.log` |
| pytest 首跑（未批准） | 60 failed/509 passed/518 errors——根因 `SAFE_DELETE_BULK_CONFIRM_REQUIRED` count=126>50，环境伪影，日志 `/tmp/fe1opt_pytest_pass1.log` |
| `node --test tests/web/pure.test.js` ×2 | 5/5 全绿（两次） |
| `check_doc_numbers` / `check_control_plane` / `check_protected` | PASS（specs 24 / manifest 93 / protected 160） |
| 断网口径 | 8 静态资产零 http(s)/data: 命中；token 仅注释声明；pure.js 双侧 sha256 相等 |
| gate 31 第一跑 | **前 30 项全 PASS**，第 31 项 `accept_final` 因 `Broker record capacity exhausted (8192/8192)` 会话级沙箱限制 rc=1，日志 `/tmp/fe1opt_gate_pass1.log` |
| gate 31 ×2 / accept_final ×2 | **未完成**：会话 broker 容量耗尽后直接运行被沙箱拒绝，不在本会话冒称通过 |

## 执行侧自省三条（总汇 §8 候选）

1. **先读源码再写基线**：O2 初稿基线表凭手测清单猜了 A 侧 `kb-refresh`/`kb-retest`，源码实测不存在；按「字段以源为准」修正后才得到干净的单点红测。测试基线也是契约，不能凭记忆写。
2. **扫描器假阴性比缺失更危险**：O5 初版裸插值扫描因同行 `esc(r.error)` 掩盖了 `r.row` 真违例、又把 `r.map(` 方法调用当字段插值；修为「按具体字段名精确判定 + 排除方法调用」后才抓到全部违例。守卫的假阴性会制造「测试全绿」的假象。
3. **环境限制与交付缺陷必须分离取证**：pytest 首跑 60F/518E 与 gate 第 31 项 rc=1 都是沙箱会话级限制（SAFE_DELETE 阈值 / broker 8192 容量），不是代码回归；如实留档失败日志、不把它们写进 PASS 证据，也不因此否定已通过的双跑结论。

## 绝对路径清单（0008/0014 课一；执行中读写的仓库外路径）

- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo（demo 仓库根，唯一写入根）
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/specs/frontend-fe1-opt/（工作区权威源，T00 只读复制来源）
- /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/handoffs/{交接指令,审计指令}-frontend-fe1-opt.md（T00 只读复制来源）
- /tmp/fe1opt_pytest_pass1.log、pass1b.log、pass2.log、gate_pass1.log、accept_direct.log（终态证据与环境限制取证）
- /tmp/fe1opt_new_gate_pass1.log、/tmp/fe1opt_gate_pass2.log、/tmp/fe1opt_gate_pass2.meta（gate 双遍取证；pass2 末尾 meta 写入被沙箱拒绝，仅有 START 锚）
- /tmp/accept_final/（既有 accept_final 家族日志，非本批完整双跑产物，不冒称）

## 停止

执行至 T08 终态回归遇会话级沙箱限制，**停机交审计**（用户派发 `handoffs/审计指令-frontend-fe1-opt.md`）。审计会话需在新环境复核 gate 31 ×2 与 accept_final ×2 双跑；本批不签收、不打 tag。

## 交审计复核会话补记（2026-11-30）

| 项 | 结果 |
|---|---|
| 文档补提交 | `d2fe887`（RETURN.md + EXECUTION-NOTES.md），工作树净态；`.last_regression_state.json` 仅时间戳副产物，已还原 |
| gate 31 第一遍（新会话重跑） | 前 30 项全 PASS（零 FAIL）；第 31 项 `accept_final` 的 **pass1 完整跑完 3449s**、pass2 在 `_log_write` 处因 `Broker record capacity exhausted (8192/8192)` 中断 → `FAIL 31 rc=1`、gate 汇总 exit 1。日志 `/tmp/fe1opt_new_gate_pass1.log`。**环境伪影，非代码失败**（较上一会话 pass1 即中断有实质进展） |
| gate 31 第二遍 / accept_final ×2 独立双跑 | **未完成**：broker 容量耗尽后按纪律不在同会话重试，留在后续独立新会话各跑一遍 |

**终态口径（诚实）**：已达成证据为 pytest 全量 ×2 1087 passed、三检查 PASS、Node 5/5、断网静态全绿、gate 前 30 项 PASS；gate 31 ×2 与 accept_final ×2 独立双跑未全绿，**不宣称 FE1-OPT 终态验收完成**。**不签收、不打 tag**，停机交审计。

### gate 第二遍补记（2026-11-30，审计复核会话）

| 项 | 结果 |
|---|---|
| 本会话派发 | 仅 gate pass2（同一工具调用内 `approve --scope turn` rc=0 后后台 `bash scripts/gate.sh`）；日志 `/tmp/fe1opt_gate_pass2.log`，起锚 `/tmp/fe1opt_gate_pass2.meta` = `START 2026-11-30T02:47:40+0800` |
| 前 30 项 | 全 PASS（30 条 `PASS <n> <name>`，零 FAIL）；日志 `PASS` 起始行 **248**、`FAIL` 起始行 **1** |
| 门禁内 pytest | 第三遍全量 **1087 passed in 2643.95s（0:44:03）**，rc=0；与前两遍结论层一致 |
| 第 31 项 | `accept_final @ 03:45:26` 起 pass1 阶段即触发 `Broker record capacity exhausted (8192/8192)` → `FAIL 31 final acceptance rc=1` → gate 汇总 `存在 FAIL → exit 1`，即 **gate 第二遍 rc=1**。较第一遍（pass1 完整 3449s 后 pass2 受阻）更早中断，同一会话级环境上限，非代码回归 |
| accept pass1 / pass2 | **本会话未跑**：broker 耗尽即按纪律止损，不重试；两项仍未完成 |
| 工作树 | 仅 `data/eval/.last_regression_state.json` 的 `generated_at` 变化（`result=PASS`/`cases=66`/各哈希不变），已还原净态 |

**终态口径（诚实，不变）**：已达成证据仍为 pytest 全量 ×2 1087 passed（本次 gate 内第三遍亦 1087 passed）、三检查 PASS、Node 5/5、断网静态全绿、gate 前 30 项 PASS；gate 31 两遍均因 broker 会话级上限受阻，**gate 31 ×2 全绿与 accept_final ×2 独立双跑均未达成**。**不签收、不打 tag**；accept pass1 / pass2 留后续独立新会话各跑一遍。


### accept pass1 独立一遍补记（2026-11-30，审计复核会话）

| 项 | 结果 |
|---|---|
| 本会话派发 | 只跑 accept pass1 一遍：同一工具调用内 `approve --scope turn` rc=0 后后台 `accept_final.py`；日志 `/tmp/fe1opt_accept_pass1.log`，stdout 锚 START 06:45:09+0800 / END 08:42:36+0800（1h57m27s），**RC=1**；未写 meta 文件 |
| 主日志 | 13 行（3 进度 + 10 traceback），`PASS` 起始行 **0**、`FAIL` 起始行 **0**；6 项 check()/finish() 未执行，无验收汇总行 |
| pass1（用时 3234s） | 内层 gate `TIMEOUT after 2400s`；16 家族 + runner×4 + verify + seed 日志齐全；子日志 **382 PASS / 1 FAIL**（billing 检查1：`17 passed, 1 error in 27.28s`） |
| pass2（未完成） | 内层 gate 同样 `TIMEOUT after 2400s`；家族仅 5 个落盘，第 6 个写日志时 broker 拒绝；子日志 **42 PASS / 1 FAIL**（billing 检查1：`17 passed, 1 error in 32.25s`）；runner/verify/seed 的 pass2 段未运行 |
| broker 原文 | `sitecustomize._BrokerProtocolError: Broker record capacity exhausted for session 2919d654-9c6b-4beb-8bda-e952d3b1436e (8192/8192); request was not dispatched`（主日志第 13 行） |
| 止损 | broker 耗尽即停，未重试、未补 accept pass2、未重跑 gate；billing error 详情未取证，不写成结论 |
| 工作树 | `.last_regression_state.json` 仅 `generated_at` 变化，已还原净态 |

**终态口径（诚实，不变）**：accept_final 独立一遍 rc=1、6 项 check 未产出；内层 gate 两遍 2400s 超时（gate 含 pytest 全量 2306–2644s + 前 30 项，超过默认超时），pass2 家族写日志时 broker 8192 耗尽。**gate 31 ×2 全绿与 accept_final ×2 独立双跑均未达成**；已达成证据仍为 pytest 全量 ×2 1087 passed（gate 内第三遍亦 1087 passed）、三检查 PASS、Node 5/5、断网静态全绿、gate 前 30 项 PASS。**不签收、不打 tag**。

- 绝对路径增补：`/tmp/fe1opt_accept_pass1.log`（accept pass1 主日志）、`/tmp/accept_final/*_pass{1,2}.log`（本遍内部子日志，pass1 23 件、pass2 6 件）。


### billing 检查1 单独取证（2026-11-30，短会话）

| 项 | 结果 |
|---|---|
| 动机 | 管线内 billing 检查1 两遍 `17 passed, 1 error`；`run_pytest` 只留 stdout 末行，traceback 被截断 |
| 单独跑 `accept_billing.py` | **rc=0，9/9 全 PASS**，检查1=`18 passed in 23.73s`；日志 `/tmp/fe1opt_billing_forensics.log` |
| 单独跑检查1 pytest | **rc=0，18 passed in 20.97s**；日志 `/tmp/fe1opt_billing_pytest_full.log` |
| 累积复现 | 同一会话连续 8 次 pytest：**8/8 rc=0、18 passed**，未复现 |
| 结论 | 单独/短会话稳定全绿，**管线内 `1 error` 未复现、未定位**；排除固定测试缺陷，**不臆断为环境伪影**（traceback 已截断，管线上下文不同） |
| 工作树 | 取证前后均净态；未改代码、未重跑 accept_final/gate |


### run_pytest traceback 留档改动（2026-11-30）

| 项 | 结果 |
|---|---|
| 改动 | `scripts/_accept_lib.py::run_pytest` 旁路落盘完整 pytest stdout+stderr 到 `ACCEPT_PYTEST_FULL_LOG_DIR`（默认 `/tmp/accept_final`），返回 `(ok, tail)` 与单行 tail 格式**零变化**；对 accept_final normalize 比对零影响 |
| 验证 | `py_compile` OK；`accept_billing.py` rc=0 9/9；`tests/test_accept_final.py` 9 passed（两次全量 diff 契约保持）；桩失败测试 tail 单行不变且落盘日志含完整 `FAILURES`/断言/行号；三检查全 PASS（protected 160 不变） |
| 工作树 | 仅 `scripts/_accept_lib.py` +27/-1 与两份文档补记，无副产物 |


### FE1-OPT T08 终态复核 — 分次续跑修复与重跑（2026-11-30）

| 项 | 结果 |
|---|---|
| 代码改动 | `accept_final.py`（gate-timeout 3600、`--only-pass {1,2}` 默认 None、`check_all` 抽出、单遍只采集）；`_accept_lib.py`（留档 PID + OSError 显式告警）；新增 `compare_accept_passes.py`；基线 160→**162** 行 |
| 基线 162 口径 | §2.5 字面=161，按 §7"protected 162 项哈希一致"补登 compare 脚本；`check_protected` 实跑 162 项全一致、无漏登 |
| 本地验证 | py_compile rc=0；9 项 hermetic **9 passed**；三检查全 PASS；stub 端到端预演比对 6 项全 PASS、rc=0 |
| pass1 真重跑 | 独立子会话 85m20s；**PASS1_RC=1**；gate `TIMEOUT after 3600s`（仍超时，检查① rc 判据不成立）；家族 13 个日志 `^PASS`=106 / `^FAIL`=0；billing 9/9 PASS、检查1 `18 passed in 24.20s`（本次未复现 1 error，不等于已证明无关）；capture 未生成 |
| 8192 停止 | `sitecustomize._BrokerProtocolError: Broker record capacity exhausted ... (8192/8192); request was not dispatched`，写第 14 个家族日志时触发；按 §4 立即停止，不重试/不补跑 pass2/不重跑 gate；pass2 与 compare 未执行 |
| 副产物 | `.last_regression_state.json` 仅 generated_at 变化，已 git checkout 还原，git diff 为空 |
| 终态 | gate 31×2 与 accept_final ×2 独立双跑**仍未达成**；不签收、不打 tag |
