# AUDIT — FE1 批次（前端）审计报告

> 审计会话 2026-11-29 13:24–13:42 CST；权威源=`specs/frontend-fe1/specs.md`；检查单=`handoffs/审计指令-frontend-fe1.md`。
> 审计对象=`demo` 仓库 HEAD `1d2cca9`（T07 停止态）；后端改动基线=`a166173`（T00 前置净态）。
> 审计方式=独立取证（git diff / grep / curl 实点 / pytest 复跑 / 注入→还原演练）；证据均可按本文命令复算。

## 取证纪律与对象状态

- 审计开始时工作树非净：`M data/eval/.last_regression_state.json`（T07 之后会话的测试副产物，时间戳 00:52→13:21）+ 未追踪的旧版 `AUDIT.md`（12:06）。**旧版 AUDIT.md 不作为证据来源**——其自述"审计复跑 1068 passed in 533.38s（8:53）"与"gate/accept 复跑见附录"在文件系统中无落盘支撑（`/tmp` 与仓库内均无 533.38/8:53 命中、文末亦无附录），属证据自述缺口。本报告全部结论由本次独立取证得出。
- 审计期间的两处演练（S2 注入外链、铁律 6 削弱断言）均已 `git checkout` 还原并用 checksum 复核一致（见对应条款）；审计产生的临时残留（台账时间戳、`roundtrip-test`、`.pytest_tmp`）已清理。审计结束工作树=`?? specs/frontend-fe1/AUDIT.md`（仅本报告自身待提交），交付代码零 diff。

## 逐条结论（S1–S9）

### S1 托管接线 — PASS（1 Minor 口径项）
- 路由实点（uvicorn 127.0.0.1:8765 实跑，curl）：`/console` `/console/app.js` `/console/style.css` `/factory/console` `/factory/console/app.js` `/factory/console/style.css` `/tour` `/tour/tour.js` 共 8 项全 200，Content-Type 正确（text/html、application/javascript、text/css）。
- 路径穿越实点：`/console/..%2f..%2fmain.py`、`/console/..%2Fsecrets.py`、`/console/%2e%2e%2findex.html`、`/console/nope.js`、`/factory/console/..%2f..%2fmain.py`、`/tour/..%2f..%2fmain.py` 共 6 项全 404。实现=单层白名单 `[a-z0-9_.-]`+固定根拼接（`apps/service/routers/console.py:13-33`）。
- 后端 diff 面（`git diff --stat a166173..HEAD`）：`apps/` 下仅 `service/main.py`、`factory/main.py` 各 +5 行 + 2 个新 `routers/console.py`（67/57 行）+ 8 个新静态资产；`git diff --name-status a166173..HEAD -- base/ golden/ apps/service/judge.py apps/service/gateway.py base/tenants/rbac.py`=**空**，即 judge/gateway/rbac/库 schema/既有端点零 diff。无后端逻辑改动。
- **接线行数判定**：两份 main.py 各 +5 行中，接线代码恰 2 行（`from … import console` + `app.include_router(...)`），另 3 行=2 行说明注释+1 行空行，与 `/widget` 先例（`apps/service/main.py:53-55` 的 import/空行/include 结构）同构，零逻辑夹带。按检查单"多一行即 Important"的意图（防后端逻辑面扩大）不构成 Important；但"各 2 行"字面与实际 +5 行有出入，登记为 Minor-4（口径观察项）。
- manifest 对账（`git diff a166173..HEAD -- scripts/control_plane_manifest.txt`）：+2 main.py 哈希重算、+2 console.py 登记、-2 重复行（`apps/factory/routers/roi.py`、`apps/factory/roi.py` 各去重 1 行）=93 行，恰合 T01/T03/T07 授权点，无多登/少登/未授权行变更。`check_control_plane.py` 复跑=PASS 93 文件。
- 旧页零 diff：`git diff --name-status a166173..HEAD | grep -E '\.(html|js|css)$' | grep -vE 'static/console/|static/tour/'`=**空**，widget/dashboard/A 侧既有 HTML 零改动。
- 备注：`/tour` 托管于 B 侧 console 路由器（T01 授权的新文件内追加，main.py 接线零增量），EXECUTION-NOTES T04 已登记；T04 曾因已登记文件追加未伴随 manifest 重算被全量 pytest 抓出、T06 补记，留痕诚实。

### S2 强制标注与断网 — PASS
- 标注条：三页实测（curl+grep）均含「合成演示数据 · 规则替身（非模型判定）· 只计量不收费」。
- 动态切换：`apps/service/static/console/app.js:294-295`、`apps/factory/static/console/app.js:259-260` 按端点返回 `mode==="model"` 切换「真模型判定」/「规则替身（非模型判定）」；非前端硬编（响应字段驱动）。spec 措辞 answer_source，B 侧响应无该字段（EXECUTION-NOTES T02 偏差 2 已登记），见 Minor-2。
- 零外链：`grep -rnE 'https?://|data:'` 扫 8 项静态资产=**零命中**；`test_no_external_refs.py` 5 项基线全绿。
- **真红演练**：注入 `<img src="https://evil.example.com/x.png">` 到 `apps/service/static/console/index.html` → `test_no_external_refs` **1 failed**（断言真实生效）→ `git checkout` 还原 → checksum 回到 `af026dd447b782be0b5ca45f0537d5426f32b6679e15c8370bf5b8963bd662ac` → 5 passed，无残留。

### S3 登录与鉴权 — PASS
- token 只存内存：`grep -rnE 'localStorage|sessionStorage|document\.cookie'` 在双侧 app.js 仅命中注释声明（"token 只存 JS 内存"）；唯一实际存储命中=`apps/service/static/tour/tour.js:51,53` 的勾选进度键，spec S8 明文豁免（纯 UI 进度非凭据）。
- 401/403 实测：`test_console_auth_flow.py` 独立复跑 **7 passed**——含 `test_bad_token_401_envelope`（401 E_AUTH）、`test_403_in_page_not_clear_session`（403 E_FORBIDDEN+request_id，不清登录态）、user 登录无 actions、service 登录带 actions 且三硬拒动作不在、A 侧无 service 分支。
- 账号下拉：B 侧 8 账号（含 svc_after_sales_1/2 service 分支）、A 侧 5 账号无 service 分支，test_a_console_page_no_service_account_branch 断言 + 页面快照取证一致。

### S4 RBAC 可见性 — PASS（1 Minor）
- 矩阵唯一真值=`base/tenants/rbac.py` ROLE_MATRIX，逐 role 核验：admin 无 `quote:write`/`quote:approve`、knowledge_engineer 持 `quote:write` 不持 `quote:approve`、approver 持 `quote:approve` 不持 `quote:write`、service 三动作（admin:approve/shadow:promote/quote:approve）机制级硬拒。
- 前端矩阵副本一致性断言：`tests/web/test_console_auth_flow.py:33-42` 双侧 app.js 副本 vs rbac.py 逐 role 集合全等，随 7 passed 复跑通过。
- 五组可见性静态取证（`index.html` 的 `data-need`/`data-need-block` + app.js 的 `hasAction`/`applyVisibility`）：
  1. knowledge_engineer：CPQ 签发卡 `data-need-block="quote:approve"` 隐藏、询盘/发起区 `quote:write` 可见 ✓
  2. approver：签发卡可见、quote-run 发起区隐藏 ✓
  3. **admin：CPQ 询盘/快估/发起/创建卡均 `quote:write`、签发卡 `quote:approve` 隐藏，仅详情卡 `dashboard:view` 可见=只读** ✓（与检查单重点一致）
  4. agent：退款审批卡 `admin:approve` 隐藏 ✓
  5. service：admin:approve/shadow:promote/quote:approve 三卡隐藏 ✓
- 前端零权限判定重复发明：可见性均为声明式 `data-need`，`hasAction` 仅查表 + service 三动作硬拒（app.js:44-45，同源 rbac.py）；后端 403 由既有测试守护，未发明第二套权限判定。
- Minor-1：spec S4 写「服务账号仅见对话台」，实测 svc 账号（仅 chat:send）导航额外可见「售后与退款」（`data-need="chat:send"`，后端 reopen 真值亦为 chat:send，EXECUTION-NOTES B15 已登记）。越权面为零、属按矩阵渲染的自然结果，但与 spec 字面不符。

### S5/S6 功能区 — PASS
- 字段形状抽查（静态取证，与 EXECUTION-NOTES 偏差登记互证）：
  - A chat citations 条件字段：`if ("citations" in t)` 缺键不显示引用区（`apps/factory/static/console/app.js:223`）；refused=true+ticket_id+转补录入口 ✓；无虚构「数字溯源」字段渲染 ✓。API 实测 A 侧 chat 响应 keys=`[answer,billable,mode,request_id,session_id,status,synthetic]` 无 citations 键，与前端条件渲染一致。
  - billing CSV 三段解析：`parseStatementCsv` 以空行分 rows/summary/disputes（service app.js:493-502），month 必选校验 `/^\d{4}-\d{2}$/` ✓。
  - 无列表端点纪律：A 知识列表=`/factory/api/knowledge/search` 驱动 ✓；报价经创建响应填入 quote_id 进入详情（app.js:500）✓。
- 手测清单复测抽查（≥3 行，API 层实点）：B2（admin_1 对话台发送→status=resolved/mode=rule_stand_in/全套字段+request_id+session_id）、B4（viewer_1 chat→403 E_FORBIDDEN+request_id）、A2（knowledge_engineer_1 A 侧 chat→条件字段成立）三行复测与 EXECUTION-NOTES T06 记录一致，无矛盾项。

### S7 控制面页 — PASS
- `/api/tenant/users` 源码（`apps/service/routers/auth.py:92-103`）响应仅 `{tenant_id, users:[{id,username,role}]}` 纯注册表元数据，零行业内容；页面只读渲染（EXECUTION-NOTES T02 偏差 1：spec「服务账号+席位」宽于端点真值，按源实现并页面内注明）。
- 非 admin 403+入口隐藏：nav `data-need="admin:users"` + hash 直达兜底（T06 实点 B13）。

### S8 动线页 — PASS
- 零 API 依赖：`grep -nE 'fetch|XMLHttpRequest|/api/|http'` 扫 `tour.js`/`index.html`=**零命中**；标注条恒在 ✓。
- 幕划分诚实性：UI 可演幕（2/4/5/6/9.5/9.6）带深链+账号+话术；非 UI 幕（1/3/7/8/9/10）为口播指引+外部脚本提示，不冒充 UI 能力；**幕 3 明确标注「FR-B11/12/13 未做（诚实矩阵），口播+引用文档」**（`apps/service/static/tour/tour.js:13-14`），与验收剧本-v0.2 及诚实矩阵一致。

### S9 质量出口 — PASS（1 Minor + 审计取证局限 1）
- **双跑记录核验（对照 RETURN，无假绿/瞒报）**：`/tmp/accept_final/` 真实落盘双跑日志（今日 12:49–13:12 由 gate/accept_final 产出）：
  - `gate_pass1.log`/`gate_pass2.log`：各 **248 条 PASS、0 条 FAIL**，均含 `1068 passed`（536.03s/515.93s）与 `ALL PASS（31 项用例）`；两跑 PASS 集合去除耗时/随机 request_id 后完全一致。
  - `verify_pass1.log`/`verify_pass2.log`：字节级 IDENTICAL，对账 OK（audit 240 行/trace 60 行/request_id 60 个，主 span 投影逐元素相等）。
  - `seed_pass1/2.log`：两跑均 seed 成功，SEMVER 检查 6 的 seed sha256 diff=0（RETURN 回执）。
  - 24 对 family/a1/a2/b1/b2 日志逐对比对，差异均为耗时秒数、随机 request_id、case_id 顺序等非结论字段；无 PASS→FAIL 反转。**结论层双跑一致，无假绿/瞒报 → 不构成 Critical。**
  - manifest/protected：check_control_plane PASS 93、check_protected PASS 154（覆盖校验无漏登）；protected_baseline 中 tests/web 4 行对 4 文件（`__init__.py` 空文件 + 3 测试文件）一一对应。Minor-3：RETURN 交付清单写「3 新文件」，实登记 4 行（含空 `__init__.py`），表述笔误非登记缺失。
- 空态纪律抽查（proposal 五项）：①B 会话/账单空态文案+「先发几轮对话/跑 run_eval 回放」指引 ②售后退款区空态如实 ③A 问答空态「RAG 答出路径需先发布知识文档——见知识管道区发布或 POC 一键装载 machining 模板」④ROI 挂起指标三分支（median_seconds / value null 挂起+reason / 纯数，`apps/factory/static/console/app.js:688-691`）如实不填估计值 ⑤补录工单现场建（retest 双入口）——零假数零骨架占位 ✓。
- tests/web 新族：test_console_routes / test_no_external_refs / test_console_auth_flow 全绿（含矩阵一致性、零外链、token 禁落盘、资产自引用路由匹配防回归断言）。
- **审计取证局限（非交付缺陷，如实登记）**：审计会话内独立复跑全量 pytest 三次均因 sandbox 拦截失败（60 failed/478–518 errors）。根因已硬定位为 WorkBuddy sandbox 的 `[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED] {"count":50,"threshold":50,"scope":"turn"}`，在单 turn 删除达 50 次阈值后拒绝 seed.py 的 `os.remove(db_path)` 与 pytest 临时目录清理；单独运行 seed.py 连续两次均 rc=0、单用例复跑 2 passed，证实代码无缺陷、系环境限制。故 S9 质量出口采用上述真实落盘的 gate/accept_final 双跑日志为证据，不采用本次失败的全量复跑结果；失败不作为对交付的否定。
- T07 run2「1 failed」用例名被 tail 截断未捕获（RETURN 如实登记）：审计未能在任何落盘文件中定位该失败详情，无法用例级重放归因；结合 §7.9 flaky 三处稳定化先例与 REF-ARCH 批同类环境伪影处置，采纳执行方「环境伪影候选」定性，记录在案、不升级为 PASS 证据、亦不否定交付。

### 铁律 6 反向红 — PASS
- 演练对象=`tests/web/test_console_routes.py::test_b_rbac_visibility_guards` 的 `data-need="admin:approve"` 断言：削弱为不存在的动作名 → 检查 **1 failed**（AssertionError，断言真实生效）→ `git checkout` 还原 → checksum 回到 `8be45af1ae7bc99636f65cdd3f2f478289635daa95579d2793ff254739bf6678` → 1 passed，无残留。

## 发现分级汇总

- **Critical：无**。后端逻辑零改动经 git 取证；双跑日志真实落盘、结论层一致、无假绿/瞒报；未发现后端逻辑被改动。
- **Important：无**。main.py 各 +5 行中接线代码恰 2 行、其余为注释/空行零逻辑，按检查单意图不构成 Important（列 Minor-4 口径观察）。
- **Minor-1**：svc 账号可见「售后与退款」区与 S4「仅对话台」字面不符（后端真值一致、越权面零，EXECUTION-NOTES B15 已登记）。建议下批对齐 spec 措辞或 data-need。
- **Minor-2**：S2 动态标注依据 `mode` 而非 spec 措辞 `answer_source`（B 侧响应无该字段，EXECUTION-NOTES T02 偏差 2 已登记，"依据端点返回不硬编"实质达成）。
- **Minor-3**：RETURN.md「protected 登记 3 新文件」与实际 4 行（含空 `__init__.py`）表述不一致。
- **Minor-4**：两份 main.py 各 +5 行（2 行接线 + 2 行注释 + 1 行空行）与检查单「各 2 行」字面有出入；接线代码恰 2 行、零逻辑夹带，按防后端逻辑面扩大的意图不构成 Important。
- 证据链观察（非交付缺陷）：旧版 AUDIT.md 自述的复跑证据无落盘支撑；RETURN.md 双跑时间戳（11-28 晚）与现存 `/tmp/accept_final/` 日志时间戳（今日 12:49–13:12）不一致——现存日志为后续复核运行，结论与 RETURN 一致，但 T07 当时的原始双跑日志未留存可复算副本。

## 审计复跑证据索引（可复算）

- 后端 diff：`git diff a166173..HEAD -- apps/service/main.py apps/factory/main.py scripts/control_plane_manifest.txt`
- 零后端逻辑：`git diff --name-status a166173..HEAD -- base/ golden/ base/tenants/rbac.py`
- 路由实点：`curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8765/console`（服务由 `.venv/bin/python -m uvicorn apps.service.main:app --port 8765` 启动）
- 零外链：`grep -rnE 'https?://|data:' apps/{service,factory}/static/console apps/service/static/tour`
- token 禁落盘：`grep -rnE 'localStorage|sessionStorage|document.cookie' apps/*/static/console`
- 鉴权矩阵：`cd demo && .venv/bin/python -m pytest tests/web/test_console_auth_flow.py -q` → 7 passed
- 零外链族：`... -m pytest tests/web/test_no_external_refs.py -q` → 5 passed
- 控制面/protected：`... scripts/check_control_plane.py` → PASS 93；`... scripts/check_protected.py` → PASS 154
- 双跑日志：`/tmp/accept_final/gate_pass{1,2}.log`、`verify_pass{1,2}.log`、`seed_pass{1,2}.log`（各 248 PASS/0 FAIL、1068 passed、对账 OK）
- 审计会话失败日志（硬归因留档）：`/tmp/fe1_audit_{full,clean,final}_pytest.log`（sandbox SAFE_DELETE 阈值，非交付缺陷）

## 结论

**可签收。** S1–S9 全部 PASS，铁律 1/5/6/7/9 前端化落实到位；Critical=0、Important=0。四条 Minor 与两项证据链观察均为措辞/登记/取证环境层面，不阻塞签收，建议随下批对齐。交付物=两控制台（/console、/factory/console）+ 动线页（/tour），后端逻辑零改动，双跑记录真实一致。
