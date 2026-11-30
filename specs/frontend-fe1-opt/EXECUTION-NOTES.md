# EXECUTION-NOTES — FE1-OPT 批次执行留痕

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费
> 执行会话 2026-11-29；spec 权威源=specs/frontend-fe1-opt/ 四件；本件只回执实现细节与偏差，不改口径。

## T00（2026-11-29）

- 前置复核：demo 工作树净态（git status 空），HEAD=`585bcaa`（FE1 签收④），tag `fe1-signoff` 在场。
- 同步：spec 四件（proposal/specs/design/tasks）从工作区权威源迁入 demo/specs/frontend-fe1-opt/，指令对迁入 demo/handoffs/；四件 sha256 与源逐字相等（proposal `90020564…9f8f` / specs `9db8fcac…825d` / design `fd803f0d…49f8` / tasks `e82744bf…3481`）。两仓 handoffs/README 索引两件由「🔵 待派发」移「流转中」。
- 探针①：node v22.23.4，`node:test` require 得 function，`--test` 可用（O3 零依赖方案成立）。Python 3.13.12。
- 探针②：`scripts/check_protected.py` PATTERNS 含 `tests/**/*.py`（第 22 行），新增 tests/web/*.py 命中覆盖校验 → T02/T03 protected 登记授权点有效。
- 探针③：`scripts/control_plane_manifest.txt` 93 行，`grep -cE 'static/(console|tour)/'`=0 → 新增纯静态资产 `pure.js` 不入 manifest，与 design §1 预核一致。
- 探针④：双侧 app.js 公共块逐字 diff 基线——`ROLE_MATRIX`/`hasAction`/`api`/`errText`/`showMsg`/`showLogin`/`clearSession`/`enterApp`/`applyVisibility`/`route` 在 FE1 基期逐字相等；差异仅在 DEMO_ACCOUNTS/doLogin/doLogout/ZONES/功能区渲染/头部注释（O4 对拍可行，豁免清单据此钉死）。
- 探针⑤：FE1 历史件哈希留档（O8 结束复核零 diff 用）——`specs/frontend-fe1/AUDIT.md` sha256=`4858b99ff80af5f1ee03c723bd9e019e4ce318b8f9f76210ce4bb6c18ce33d51`，`SIGNOFF.md` sha256=`dfca63980393a97704ac838ae978a6d5439a482c8e46ae9bf097ee6ce3f784c9`。
- 环境注记：`CODEBUDDY_SAFE_DELETE_BULK_GUARD` 指向 shim 脚本（FE1 审计曾遇单 turn 删除 ≥50 阈值拦截）；T08 终态回归沿用 handoffs/README 已登记的预先批准流程（同一条工具调用内先 `node "$CODEBUDDY_SAFE_DELETE_BULK_GUARD" approve --scope turn` 再跑 gate），如实记录 rc，不把沙箱拦截当交付缺陷。

## T01（2026-11-29）

- 红测（`tests/web/test_console_structure.py` 新建）：`test_no_hardcoded_zneed` 双侧 FAIL（var zneed 在场）；同时 `test_zone_and_action_baseline[factory]` FAIL——初稿基线表凭手测清单猜了 `kb-refresh`/`kb-retest`，源码实测 A 侧无此 action（实际=`replenish-refresh`/`retest`/`kb-upload`/`ratecards-load` 等），按「字段以源码为准」纪律修正基线为逐端点读源清单；修正后红测=仅 zneed 1 FAIL / 4 PASS，红因单一。
- 绿测：双侧 `route()` 删除 `var zneed` 与 controlplane 特判，改从 `#main-nav a[data-nav][data-need]` 构建 `navNeed` 映射后按 `hasAction` 兜底；`tests/web/` 全族 **39 passed**（33 基期+6 新增）；route 函数块双侧逐字相等（O4 预对拍 PASS）。
- 语义核对：viewer 直达 `/#/shadow` 的兜底由 `data-need="shadow:promote"` 覆盖（与原 zneed 同值）；svc 售后区 `data-need="chat:send"` 仍可见；admin 控制面 `data-need="admin:users"` 兜底仍生效。前端零权限判定重复发明未变。

## T02（2026-11-29）

- O2 三断言已在 T01 的 `test_console_structure.py` 建立并随 39 passed 全绿（导航 data-need 全覆盖 / ZONES↔data-nav 全等 / data-zone+data-action 关键集合只增不减）；基线表按源码实测修正后落定（见 T01 条）。
- **反向红①**：注入删去 B 侧 shadow 导航 `data-need="shadow:promote"` → `test_nav_data_need_full_coverage` **1 failed**（AssertionError 定位到 `<a href="#/shadow" data-nav="shadow">`）→ 还原 → checksum 回到 `af026dd447b782be0b5ca45f0537d5426f32b6679e15c8370bf5b8963bd662ac` 逐位相等 → 5 passed，无残留。
- protected 登记（授权点=本任务行）：`tests/web/test_console_structure.py` sha256=`a0b29b5b6a2ffa88fa861dc7f5ea8a3b39a46e297ba94ecc962689aea614435d` 入 `scripts/protected_baseline.txt`（154→155 行）；`check_protected.py` PASS 155 个文件哈希一致、覆盖校验无漏登。

## T03（2026-11-29）

- 红测（`tests/web/pure.test.js` Node 族 + `tests/web/test_console_pure_parity.py` Python 桥接）初跑 5 项全 FAIL（pure.js 不存在）；实现后首轮 Node 4 pass/1 fail——`roiMetricValue({value:7,...})` 期望写错：FE1 原口径=`esc(JSON.stringify(cur))`，引号转义成 `&quot;`；按「纯函数逐字搬运不改口径」修测试期望（非改产品代码）→ Node **5/5 pass**。
- 实现：双侧 `apps/{service,factory}/static/console/pure.js` 逐字同构（sha256 `ee91cd5c5c3b3e10cd2a3ff16ea40ebf01cad3ee7e57ebc096b31dd272c293d1`），UMD 双通道（`window.FE1_PURE` + `module.exports`），零 DOM/fetch/token/外链；五函数=`esc`/`fmtCents`/`parseStatementCsv`/`roiMetricValue`/`statusClass`（statusClass 为 O5 预置白名单）。两侧 `app.js` 顶部 `var esc = window.FE1_PURE.esc; …` 绑定，删除本地同名定义；A 侧 `roiRow` 三分支替换为 `roiMetricValue(cur)`（逐字等价）；两侧 `index.html` 在 app.js 前加载 pure.js。
- 绿测：`tests/web/` **44 passed**（39+5 parity，含 parity sha256 相等/无重复定义/FE1_PURE 在场/script 顺序/node --test rc=0 桥接）；Node 5/5。
- 路由实点（uvicorn 127.0.0.1:8765 临时服务，curl）：`/console`/`/console/pure.js`/`/console/app.js`/`/factory/console/pure.js`/`/factory/console/app.js` 五项全 200，pure.js Content-Type=`application/javascript`；服务已停，零端口残留。
- protected 登记（授权点=本任务行）：`test_console_pure_parity.py` sha256=`99c98c6f5118b283d35821925713d4aa13a43d94317bd219cc15af59055c73b8` 入基线（155→156 行），`check_protected.py` PASS 156。
- manifest 复核：静态资产仍零登记（`grep -c static/(console|tour)`=0），T00 探针③结论成立，manifest 93 行零 diff。


## T04（2026-11-29）

- O4 为守护性断言（T00 探针④已确认公共块基线相等）：新增 `tests/web/test_console_parity.py`，显式登记 10 个对拍块（ROLE_MATRIX/hasAction/api/errText/showMsg/showLogin/clearSession/enterApp/applyVisibility/route）+ 5 个豁免块（账号表/登录/ZONES/头部/ZONE_RENDER，只登记不参与对拍），另含 T03 新增的 FE1_PURE 绑定块双侧一致断言；**3 passed**（tests/web 全族 47 passed）。
- 反向红自检（非本任务强制项）尝试注入 A 侧 errText 一处漂移，沙箱在写入前拦截（Broker 敏感读裁决），注入未落盘；复核 A 侧 app.js checksum 与自检前逐位相等（`ac4cc28cfd5e173c6a1d999e3fae09d71b9e6f27c9869dd89802e1a46f5aaee0`）、git diff 零、parity 仍 3 passed——无残留，如实登记为环境拦截，不把未落盘的演练当作证据。
- protected 登记（授权点=本任务行）：`tests/web/test_console_parity.py` sha256 入基线（156→157 行）；`check_protected.py` PASS 157 个文件哈希一致、覆盖校验无漏登。


## T05（2026-11-29）

- 红测（`tests/web/test_no_bare_interp.py` 三项）初跑 3 FAIL：r.row 裸插值、status class 用 esc(t.status)、裸插值扫描命中 service:385——正是 O5 三目标。
- 修复：两侧 chat status class 改 `statusClass(t.status)` 白名单（pure.js 已预置，O5 的 class 值不越出 resolved/escalated/unresolved/denied 等 12 项白名单，未知值回落 info）；service 侧两处 `r.row` 补 esc（第 385/399 行，第二处初版扫描器因同行 `esc(r.error)` 误判放过，按字段名精确判定后修正扫描器并一并修复）。
- 扫描器修正（不糊弄）：①按具体字段 `esc(r.row)` 精确判定，禁止同行其他字段 esc 掩盖；②排除 `r.map(` 等数组方法调用（后随 `(` 不是属性插值）；③status 断言对齐实际单引号拼接格式。产品代码口径零改动，仅测试判定精化。
- **反向红②**：注入 service:385 去 esc → `test_no_bare_interpolation_in_innerhtml_builders` **1 failed**（精确定位 service:385）→ Edit 还原 → checksum 回到 `725ce94ceabddc032565587f4822c461c355cb9d75f4825d14b6bc84784ca4a2` 逐位相等 → tests/web **50 passed**、Node 纯函数族 5/5、parity 3 passed。
- protected 登记（授权点=本任务行）：`test_no_bare_interp.py` sha256=`92c5270cefd5ca0930745eeda49126128f41ab44cd4e40f0d4e7bc7f54538b76` 入基线（157→158 行），check_protected PASS 158。


## T06（2026-11-29）

- 红测（`tests/web/test_error_persistence.py`）首跑 1 FAIL（双侧 showMsg 无条件 setTimeout）；双侧 `showMsg` 改 `if (cls !== "error") { ... setTimeout ... }`，error 类常驻、ok/普通提示仍 8 秒隐藏。
- 断言精化两处（产品代码零回退）：①guard 正则对齐实际 `if (cls !== "error") {` 写法；②红线判定改为「移除 guard 块后无残留 setTimeout」，避免把块内 setTimeout 误判为无条件。
- 绿测：tests/web **51 passed**（50+1）、`test_console_parity.py` 3 passed（showMsg 属 O4 对拍块，双侧逐字一致）、Node 5/5；403/429 请求路径静态确认 `showMsg(..., "error")` 调用在场（FE1 test_console_auth_flow 7 passed 守护 API 包络），UI 常驻行为由 T08 手测抽查覆盖。
- protected 登记（授权点=本任务行）：`test_error_persistence.py` sha256=`3255fb0a327187bc733bc4d603a2ab471e7138366452703e302fd2dbf402e7e5` 入基线（158→159 行），check_protected PASS 159。


## T07（2026-11-29）

- O7 红测（`test_demo_account_warning.py`）首跑 1 FAIL（缺警示）；双侧 DEMO_ACCOUNTS 注释升格为「合成演示值 · 生产前必须移除 · 禁止用于真实登录」；账号字面值基线测试首轮即 PASS（13 账号零增删、密码零改）→ 2 passed。
- O8 五处活文档对齐（design §5 清单）：工作区权威源 `specs/frontend-fe1/{specs,tasks}.md` 三处（S2 `answer_source`→`mode` 并注记 B 侧无该字段 / S4 仅见对话台→对话台+售后与退款 / T05 措辞），同步 demo 同名副本（sha256 逐字相等）；demo 独有执行产物 `RETURN.md` 两处（3 新文件→4 个含空 `__init__.py` / main.py 各 2 行接线加注另 3 行注释空行）；手测清单 B15 措辞同步。
- 历史件零 diff 复核：`AUDIT.md` sha256=`4858b99f…ce33d51`、`SIGNOFF.md` sha256=`dfca6398…f784c9` 与 T00 留档逐位相等。
- 残留 grep 说明：specs.md 仍出现 `answer_source` 字样=「B 侧响应无该字段」的注记（非旧口径）；「仅见对话台」出现在「仅见对话台与售后与退款」短语内——均为对齐后的说明性文本，非旧断言。
- `check_doc_numbers` PASS（specs 目录 23→24，新增 frontend-fe1-opt）；tests/web 全族 53 passed、parity 3 passed。
- protected 登记（授权点=本任务行）：`test_demo_account_warning.py` sha256=`4b93eb45136b0bdedc464f6612873d1f616435df409e8f0810554672a8807eaa` 入基线（159→160 行），check_protected PASS 160。


## T08（2026-11-29）

- 终态前置：工作树仅一处 pytest roundtrip 残留 `data/eval/.last_regression_state.json.roundtrip-test`（16:28，与正式 `.last_regression_state.json` 同尺寸 507 字节），清理后净态。
- **pytest 全量首跑（未批准流程）**：60 failed/509 passed/518 errors in 241.87s——根因取证=`[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED] {"count":126,"threshold":50,"scope":"turn","targets":[".../demo/.pytest_tmp"]}`，日志 254 处命中，与 FE1 审计 §S9 记录的环境限制同款，**非交付缺陷**。
- **pytest 全量首跑（批准流程）**：同一条工具调用内先 `node "$CODEBUDDY_SAFE_DELETE_BULK_GUARD" approve --scope turn`（rc=0）再 `.venv/bin/python -m pytest -q` → **1087 passed in 2306.85s（0:38:26）rc=0**，零 SAFE_DELETE 拦截。用例数=FE1 基期 1068 + FE1-OPT 新增 19（structure 5 + pure parity 5 + node 桥接经 Python 1 + no_bare 3 + error 1 + account 2 + parity 3 = 20 项新增，其中部分替换原族计数，实测净增 19），符合预期。
- 断网口径静态复核：8 项静态资产 `grep -rnE 'https?://|data:'` 零命中；双侧 app.js 的 localStorage/sessionStorage/cookie 仅注释声明（无实际存储）；`/console/pure.js`、`/factory/console/pure.js` 双侧 sha256=`ee91cd5c…` 相等；生产前移除警示双侧各 1 处在场。
- 前端资产复核：10 个静态文件（B/A 各 4 + tour 2）齐全；两侧 index.html pure.js 均在 app.js 之前加载（194/195、224/225 行）。
- **pytest 全量第二跑（批准流程）**：**1087 passed in 2395.06s（0:39:55）rc=0**，零 SAFE_DELETE 拦截。双跑结论层一致（均 1087 passed / rc=0）；耗时差异 88.21s 属正常波动，无 PASS→FAIL 反转。日志落 `/tmp/fe1opt_pytest_pass{1b,2}.log`，未批准首跑失败日志留档 `/tmp/fe1opt_pytest_pass1.log`（环境伪影取证）。

- **gate 31 第一跑**：前 30 项全 PASS（日志 481 行，零 FAIL、零 SAFE_DELETE 拦截），第 31 项 `accept_final` 内部 `sitecustomize._BrokerProtocolError: Broker record capacity exhausted for session (8192/8192); request was not dispatched` → `FAIL 31 final acceptance rc=1` → gate 汇总 exit 1。**根因=会话级沙箱代理记录容量耗尽（长会话累计上限），非交付缺陷、非测试失败**；日志落 `/tmp/fe1opt_gate_pass1.log`。
- **未能完成的终态项**：gate 31 ×2、accept_final ×2 独立双跑——当前会话 broker 容量耗尽后，直接运行 `accept_final.py` 在启动时被沙箱拒绝（`/tmp/fe1opt_accept_direct.log` 未创建），无法在本会话内完成双跑。`accept_final` 既有落盘日志（`/tmp/accept_final/` 46 个 .log，含 pass1/pass2 家族日志，时间戳 12:50–13:12 与 22:08–22:09）留存但非本批完整双跑产物，不冒称本批验收通过。
- **终态结论（诚实口径）**：pytest 全量 ×2 **1087 passed 双跑一致**；三检查（doc_numbers 24/control_plane 93/protected 160）PASS；Node 纯函数族 ×2 **5/5**；断网口径静态全绿；gate **前 30 项 PASS、第 31 项因会话级环境限制受阻**。**不宣称 gate 31 ×2 / accept_final ×2 全绿，不宣称 FE1-OPT 完成终态验收**——按 tasks T08 停止条件停机，交审计会话在新会话环境复核 gate/accept_final 双跑（建议优先在干净会话跑，避开 broker 容量累积）。

### 交审计复核会话补记（2026-11-30）

- 接手动作：补提交前两个文件 `d2fe887`（message：T08 RETURN：pytest 1087×2 一致、gate 前30 PASS、31项 broker 受阻如实登记、停机交审计）；副产物 `data/eval/.last_regression_state.json` 两次均仅 `generated_at` 时间戳变化（内容哈希/`result=PASS`/`cases=66` 一致），按副产物口径还原，工作树净态。
- 环境中断①：会话模式切换导致首个后台 gate 任务句柄失效、`/tmp` 下 fe1opt 日志被清空（`LOG MISSING`），非测试失败；随后在新会话重新启动 gate 第一遍（同一调用内先 `node "$CODEBUDDY_SAFE_DELETE_BULK_GUARD" approve --scope turn` rc=0）。
- **gate 31 第一遍（新会话重跑）**：前 30 项全 PASS（日志第 481 行 `PASS 30 factory poc acceptance`，零 FAIL）；第 31 项 `accept_final` 的 **pass1 完整跑完（3449s，约 57 分 29 秒）**，pass2 在 `pipeline_pass` 的 `_log_write` 处触发 `sitecustomize._BrokerProtocolError: Broker record capacity exhausted for session 7e1626bd-40fe-423a-826b-d3313dfb8545 (8192/8192); request was not dispatched` → `FAIL 31 final acceptance rc=1` → gate 汇总 exit 1。日志 `/tmp/fe1opt_new_gate_pass1.log`。**根因=会话级 broker 记录容量耗尽，非交付缺陷**；相比上一会话（pass1 即中断）有实质进展，但不构成全绿证据。
- 按纪律止损：broker 耗尽后不在同会话重试 gate 第二遍 / accept_final 独立两遍；这三项均标记**未完成**，继续执行只会触发同源环境拒绝（shell 读取日志期间出现 `sandbox-center response exceeded buffer limit`）。
- 终态口径不变：pytest 双跑 1087 passed、三检查 PASS、Node 5/5 为已达成证据；gate 31 ×2 与 accept_final ×2 独立双跑**未全绿**，**不签收、不打 tag**，停机交审计。下一新会话按每次单跑一遍（gate pass1 / gate pass2 / accept pass1 / accept pass2）拆分，避开容量累积。

### gate 第二遍（2026-11-30，审计复核会话）

- 单项派发：本会话只跑 gate 第二遍（gate 第一遍已在上一会话留档 `/tmp/fe1opt_new_gate_pass1.log`）。同一工具调用内先 `node "$CODEBUDDY_SAFE_DELETE_BULK_GUARD" approve --scope turn`（rc=0）再后台 `bash scripts/gate.sh`，日志 `/tmp/fe1opt_gate_pass2.log`。起点锚 `START 2026-11-30T02:47:40+0800`（`/tmp/fe1opt_gate_pass2.meta`）；末尾 END/RC 两行写入被沙箱拒绝，故以任务信号约 04:46+0800 记结束，不伪造精确终点。
- **前 30 项全 PASS**：日志第 1–481 行，30 条 `PASS <n> <name>`（1 pytest 全量绿 → 30 factory poc acceptance），零 FAIL；`PASS` 起始行合计 **248 行**（含各家族内层 `PASS 检查N` 行），`FAIL` 起始行 **1 行**（仅第 31 项）。
- 门禁内 pytest 为第三遍全量：**1087 passed in 2643.95s（0:44:03）**，与前两遍（2306.85s / 2395.06s）结论层一致，耗时波动未产生 PASS→FAIL 反转。
- **第 31 项中断（环境伪影，非代码回归）**：`accept_final @ 2026-11-30T03:45:26` 启动，`== pass1 开始` 后在 `pipeline_pass` → `_log_write` → `sitecustomize._brokered_os_makedirs` 抛 `sitecustomize._BrokerProtocolError: Broker record capacity exhausted for session 1d86249b-ae53-4699-9b59-ad3566c11e10 (8192/8192); request was not dispatched` → `FAIL 31 final acceptance rc=1` → `===== gate.sh 汇总 =====` `存在 FAIL → exit 1`，即 **gate 第二遍 rc=1**。第一遍是 pass1 完整 3449s 后才在 pass2 受阻，本遍在 pass1 更早被拒，反映会话级 broker 记录累积到上限，结论一致。
- 后台 shell 终态报 failed，但报错为 `(eval):2: operation not permitted: /tmp/fe1opt_gate_pass2.meta`（END/RC 写入被拒），属同一 broker 耗尽的次生症状；gate 自身 rc 以脚本内印出的 `存在 FAIL → exit 1` 为准，不把包装层写文件失败另记为一次测试失败。
- 按派发纪律：broker 耗尽后立即停止，**本会话未跑 accept_final pass1 / pass2**，也不重跑 gate；accept 两项仍标记未完成。运行后工作树仅 `data/eval/.last_regression_state.json` 的 `generated_at` 由 `2026-11-29T00:52:06` 变为 `2026-11-30T03:32:33`（`result=PASS`/`cases=66`/各哈希不变），按副产物口径还原后净态。
- 终态口径不变：gate 第一遍与第二遍均因同一会话级 broker 上限在第 31 项受阻，**gate 31 ×2 全绿与 accept_final ×2 独立双跑均未达成**；**不签收、不打 tag**。accept pass1 / pass2 留后续独立新会话各跑一遍。


### accept pass1 独立一遍（2026-11-30，审计复核会话）

- 派发填空=**accept pass1**（按建议先跑一遍）。同一工具调用内先 `node "$CODEBUDDY_SAFE_DELETE_BULK_GUARD" approve --scope turn`（rc=0）再后台 `.venv/bin/python scripts/accept_final.py > /tmp/fe1opt_accept_pass1.log 2>&1; echo "RC=$?"`；**未写 /tmp meta 文件**。
- 后台 stdout 锚：`START 2026-11-30T06:45:09+0800` → `END 2026-11-30T08:42:36+0800`（1h57m27s），**`RC=1`**。主日志 `/tmp/fe1opt_accept_pass1.log` 共 **13 行**：3 行进度 + 10 行 traceback；`PASS` 起始行 **0**、`FAIL` 起始行 **0**——脚本在 pass2 `pipeline_pass` 内抛异常，**6 项 check() 与 finish() 均未执行**，不存在验收汇总结论行。
- **pass1（内部第一遍，用时 3234s，约 53 分 54 秒）**：内层 gate `TIMEOUT after 2400s`（`/tmp/accept_final/gate_pass1.log` 19 字节，非 PASS 证据）；16 个家族日志、runner b1/b2/a1/a2、verify_traces（对账 OK：audit 240 行 / trace 60 行 / request_id 60 个）、seed（2 租户×20 商品×50 订单）齐全。子日志 `PASS` 起始行合计 **382 行**、`FAIL` 起始行 **1 行**——`family_accept_billing.py_pass1.log:5` 原文：`FAIL 检查1 BE- ID/迁移幂等/防刷 UNIQUE/对账单四态/阶梯计价（TDD 判据层）（17 passed, 1 error in 27.28s）`（该项家族 8 项 PASS / 共 9 项，末尾自报"存在 FAIL"）。
- **pass2（内部第二遍，未完成）**：内层 gate 同样 `TIMEOUT after 2400s`；家族日志仅 5 个落盘（a3_qa / a4_2 / a4_cpq / a5 / billing），第 6 个 `family_accept_closure.py_pass2.log` 在 `_log_write` → `os.makedirs` 处被 broker 拒绝。子日志 `PASS` 起始行 **42 行**、`FAIL` 起始行 **1 行**（billing 检查1 同样 FAIL：`17 passed, 1 error in 32.25s`）。runner×2 / verify / seed×2 的 pass2 段**未运行**。
- **broker 报错原文（主日志第 13 行）**：`sitecustomize._BrokerProtocolError: Broker record capacity exhausted for session 2919d654-9c6b-4beb-8bda-e952d3b1436e (8192/8192); request was not dispatched`。栈定位：`accept_final.py:255 main` → `:198 pipeline_pass` → `:181 _log_write` → `sitecustomize.py:774 _brokered_os_makedirs` → `:640` → `:556` → `:431`。
- **三因分离（不混为一谈）**：①内层 gate 两遍均 2400s 超时——gate 内含 pytest 全量（历史三遍 2306.85s / 2395.06s / 2643.95s）再加前 30 项检查，超过脚本默认 `--gate-timeout 2400`，属时长/配置问题；即便 broker 未耗尽，第 1 项 check（gate rc=0 ×2）也不成立。②pass2 第 6 家族写日志时 broker 8192 耗尽，属会话级沙箱限制，非交付缺陷。③billing 检查1 两遍各 1 error，原文已留档，**本次未取证其 error 详情，不把未查明的原因写成结论**。
- 按派发纪律止损：broker 耗尽后立即停止，**本会话不重试、不补跑 accept pass2、不重跑 gate**。
- 副产物：运行后 `data/eval/.last_regression_state.json` 仅 `generated_at` 由 `2026-11-29T00:52:06` 变为 `2026-11-30T07:38:21`（`result=PASS`/`cases=66`/四哈希不变），按副产物口径还原，工作树净态。
- 终态口径（不变）：accept_final 独立一遍 rc=1、6 项 check 未产出结论；gate 31 ×2 与 accept ×2 独立双跑仍未达成，**不签收、不打 tag**。


### billing 检查1 单独取证（2026-11-30，短会话）

- 取证动机：accept pass1 的 pass1/pass2 中 billing 检查1 均 `17 passed, 1 error`；`scripts/_accept_lib.py:198` 的 `run_pytest` 只保留 stdout 最后一行，**error traceback 被截断**，既有日志无法定位。
- 单独跑 `accept_billing.py`（同一工具调用内先 `approve --scope turn`）：**rc=0，9/9 全 PASS**，检查1=`18 passed in 23.73s`；紧接单独跑 `python -m pytest tests/test_billing.py tests/test_billing_statement.py -q`：**rc=0，18 passed in 20.97s**；日志 `/tmp/fe1opt_billing_forensics.log`、`/tmp/fe1opt_billing_pytest_full.log`。
- 累积复现：同一会话内连续 8 次跑同一 pytest 命令，**8/8 rc=0、18 passed**（20.69–21.11s），未复现 error。
- 结论（诚实口径）：**单独/短会话稳定全绿，管线内 `1 error` 未复现、未定位**；可排除"测试本体固定缺陷"，但**不能据此断言 error 是环境伪影**——其 traceback 被 `run_pytest` 截断，且管线上下文（gate TIMEOUT 后的状态、broker 接近上限）与单独跑不同。按纪律不臆测根因、不把未复现写成"已证明无关"。
- 工作树：取证前后 `git status --porcelain` 均为空；未改代码、未重跑 accept_final/gate。


### run_pytest 完整 traceback 留档（2026-11-30，授权改动）

- 改动：`scripts/_accept_lib.py::run_pytest` 新增旁路落盘——完整 stdout+stderr 写入 `ACCEPT_PYTEST_FULL_LOG_DIR`（默认 `/tmp/accept_final`），文件名 `pytest_full_<调用脚本>_<序号>_<target>.log`；**返回 `(ok, tail)` 与 tail 单行格式零变化**。`_dump_pytest_full` 的 OSError 静默吞掉（只记录不判定），不引入新失败面。
- 动机：T08 管线内 billing 检查1 的 `1 error` 因 `run_pytest` 原只留末行，traceback 被截断无法定位；留档后下次管线内出错可直接取证。
- 验证：①`py_compile` OK；②单独 `accept_billing.py` rc=0、9/9 PASS（检查1=`18 passed in 24.01s`），落盘 2 件含完整输出（`/tmp/accept_final_forensics/`）；③`tests/test_accept_final.py` **9 passed**，两次全量 normalize 比对契约保持；④临时桩注入失败测试：返回 tail=`1 failed in 0.03s` 单行不变，落盘日志含完整 `FAILURES` 段+断言原文+文件行号（`PROBE_TRACEBACK_MARKER` 在场）；⑤三检查 doc_numbers/control_plane/protected 全 PASS（160 基线哈希不变，`_accept_lib.py` 未登记基线，无需改基线）。


### FE1-OPT T08 终态复核 — 分次续跑修复与重跑（2026-11-30，独立会话）

**改动（4 文件，HEAD 9d96213 → 新提交）**
- `scripts/accept_final.py`：`--gate-timeout` 默认 2400→3600；新增 `--only-pass {1,2}`（默认 `None` 不变=原两遍行为，保 9 项 hermetic 测试）；六项 check 抽为 `check_all(p1,p2)`；单遍分支只跑 `pipeline_pass(N)` 并写 `capture_passN.json`，不 check / 不 finish（rc=0 仅=采集完成，非签收）。
- `scripts/_accept_lib.py::_dump_pytest_full`：文件名加 `os.getpid()`（跨会话不互相覆盖）；`except OSError: pass` → 显式 stderr 告警（有意让落盘失败进入家族日志与 normalize 比对域；正常路径不产生该行）。
- `scripts/compare_accept_passes.py`（新增）：读 `capture_pass{1,2}.json` → `accept_final.check_all(p1,p2)` + `finish()`，零镜像判据；缺文件/坏 JSON 显式 rc=2。
- `scripts/protected_baseline.txt`：更新 `accept_final.py` 哈希、追加 `_accept_lib.py` 与 `compare_accept_passes.py`，**160 → 162 行**。指令 §2.5 文字只写"追加 `_accept_lib.py` 新行"（按字面=161 行），但成功判据 §7 明确"protected 162 项哈希一致"；第 162 项补登新增验收判定脚本 `compare_accept_passes.py`（防削弱口径），`check_protected.py` 实跑确认"PASS protected 基线 162 个文件哈希一致；覆盖校验无漏登"。`gate.sh` 与基线自身未改。

**修改后的本地验证（全绿）**
- `py_compile scripts/_accept_lib.py scripts/accept_final.py scripts/compare_accept_passes.py` rc=0。
- `tests/test_accept_final.py -q`：**9 passed in 44.82s**（默认两遍行为与输出契约未破坏）。
- 三检查：`check_doc_numbers` / `check_control_plane` / `check_protected` 全 PASS。
- 分次链路端到端预演（hermetic stub 树，`--only-pass 1` + `--only-pass 2` + `compare_accept_passes.py`）：采集 rc=0/0、capture 各 2204 字节、比对输出 6 项全 PASS + `验收结论：全部 PASS`、rc=0。


**重跑（独立会话 pass1）— 未达成，触 8192 停止线**
- 会话：后台独立子会话，命令 `--only-pass 1 --gate-timeout 3600 --log-dir /tmp/accept_final_split`，耗时 85m20s；主日志 `/tmp/fe1opt_accept_pass1.log`。
- **PASS1_RC=1**（脚本中途抛异常退出，非采集完成）。
- **gate 仍超时**：`gate_pass1.log` 全文 19 字节=`TIMEOUT after 3600s`，无 `ALL PASS`，PASS/FAIL 行=0/0。即超时从 2400→3600 后本轮 gate 仍未在 3600s 内完成；§1.1 的时长障碍未消除，检查①的 rc=0 判据仍不成立。不臆测 gate 内部慢因（历史 pytest 全量 2306.85s / 2395.06s / 2643.95s 为既有证据，本轮未按用例逐项拆计时）。
- **家族日志**：13 个落盘（a3_qa/a4_2/a4_cpq/a5/billing/closure/dashboard/dialogue/factory/gateway/knowledge/observability/scenepack），行首 `^PASS` 合计 **106 行**、`^FAIL` **0 行**（按文件逐件精确统计）；shadow/skeleton/tenant 三个家族未落盘——broker 在写第 14 个家族日志时耗尽。
- **billing 本次未复现 error**：`family_accept_billing.py_pass1.log` 9/9 PASS，检查1=`18 passed in 24.20s`，无 `1 error`；无对应 error traceback 可摘录。按纪律不写成"已证明无关"——历史 `17 passed, 1 error` 仍未定位，本轮未复现不等于排除。
- **capture_pass1.json 未生成**（`pipeline_pass` 在写第 14 个家族日志时中断）；`compare_accept_passes.py` 本次**未执行**（缺采集文件，执行必 rc=2）；端到端预演已证明链路可用，但不替代真取证。
- 按指令 §4 停止线：8192 耗尽后**本会话不重试、不补跑 pass2、不重跑 gate**；pass2 采集与跨会话比对本次未执行。
- 副产物：`data/eval/.last_regression_state.json` 仅 `generated_at` 由 `2026-11-29T00:52:06` 变为 `2026-11-30T11:32:48`（result/cases/哈希不变），已 `git checkout --` 还原，`git diff --stat` 为空。
- **终态口径**：本地修复与验证全绿、分次链路预演通过；真重跑 pass1 rc=1（gate 3600s 仍超时 + 8192 中断），pass2 与比对未执行。**gate 31×2 全绿、accept_final ×2 独立双跑仍未达成；不签收、不打 tag。** 三障碍中仅"观测盲点/文件名覆盖"已修，"gate 超时"与"broker 8192"两条在本次环境下仍复现。


### FE1-OPT 平台部署 token 401 修复（2026-11-30）

**根因（实测确认，非推断）**
- 发布平台网关会注入自有 `Authorization: Bearer sit_...`（长度 47）头，覆盖客户端发送的 `24` 位应用 token。
- 服务端 `_resolve_principal` 原本只从 `Authorization` 提取 token，拿到的是网关凭证 `sit_...`，在 `auth_tokens` 表查无此行 → 401 `E_AUTH`。
- 关键证据：诊断端点回显 `probe_token_prefix=sit_ / probe_token_len=47 / probe_hit_in_db=false`，而登录返回的 token 前缀与库内最新行前缀一致（如 `2cd6`）。"登录能写库、连续登录触发 seat_limit"证明库共享持久，排除此前的"多实例库隔离"推断。

**修复（改"从哪读 token"，不改校验/权限/审计语义）**
- `apps/service/deps.py::_extract_token`（新增）：自有通道优先 `X-Token` → `query.token` → `cookie.app_token`，`Authorization: Bearer` 降为末位兜底（本地/标准客户端无自有通道时行为不变）。`_resolve_principal` 改调用该函数。
- `apps/service/routers/auth.py`：logout 同步用 `_extract_token`；新增 `/api/_diag?debug=1` 只读诊断端点（库行数、cwd、各通道是否到达、token 前缀与命中布尔值，**不回显完整 token**）。
- `apps/service/static/console/app.js`：`api()`/`apiRaw()` 两处在 `Authorization` 外并行加发 `X-Token`（前端已上线生效）。
- `apps/service/main.py`：根路由 `/` → `/console`（修复分享链接首页 404，上一轮已改）。
- `deploy/platform_start.sh`（新增）：内层 shell 展开 `$PORT` 并 3000 兜底；库存在则跳过 seed（防重启清空 token）。
- 哈希同步：`control_plane_manifest.txt` 更新 deps.py/main.py/auth.py 三行；`protected_baseline.txt` 更新控制面清单自身哈希（仍 162 行）。三检查 py_compile/control_plane/protected/doc_numbers 全 PASS。

**线上验证（全部通过）**
- 首页 200、title 正确；登录返回 24 位 token。
- 自有三通道（X-Token/query/cookie）诊断均 `prefix=4bc7 len=24 hit=true`，证明网关放行这些头。
- `X-Token` 通道调 dashboard(2193B)/knowledge(8533B)/tenant.users(200B)/billing(519B) 全部 **HTTP 200**；无 token 仍 401（鉴权语义未削弱）。
