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
