# EXECUTION-NOTES — FE1 批次执行留痕

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费

## T00（2026-11-28）

- 前置复核：demo 工作树净态（git status 干净，HEAD=a166173「MT15 真模型轨复测报告」）；tag `demo-exit`+`protect-tail-signoff` 已在历史（git log 可查）。
- 探针①：读 scripts/check_control_plane.py——仅逐行重算已登记条目，无「未登记文件覆盖校验」→ 新静态资产（console/tour）不入 manifest 不会 FAIL，与 spec/design 预核一致。
- 探针②：读 scripts/check_protected.py PATTERNS——含 `tests/**/*.py`（八类模式），tests/web/ 新测试文件命中覆盖校验 → T07 须登记入 protected_baseline.txt（任务行已授权）。
- 探针③：scripts/control_plane_manifest.txt 现 93 行，含 2 行重复登记：apps/factory/routers/roi.py（第 26/27 行）与 apps/factory/roi.py（第 43/44 行），与 spec 记载一致；去重执行=T01/T03 授权点。
- 同步：spec 四件迁入 demo/specs/frontend-fe1/；指令对迁入 demo/handoffs/；demo/AGENTS.md 订正为与根目录权威版一致+在办段写 FE1 执行中；handoffs/README 索引登记 FE1 两件（流转中）并顺手订正 B-S14 行漏更状态（该切片 2026-11-24 已签收 tag `b-s14-signoff`，索引仍挂"可派发"——纯状态行更正，不改任何历史件内容）。

## T02（2026-11-28）

- 逐端点读源抄字段完成（routers/{chat,knowledge,workflow,shadow,billing,auth}.py + base/{knowledge/search,workflow/approval,workflow/labels}.py），关键形状与 design §3 一致；偏差/澄清三条登记：
  1. **/api/tenant/users 响应仅 `{tenant_id, users:[{id,username,role}]}`**——无服务账号列表/席位字段（specs S7 措辞「租户列表+用户+服务账号+席位」宽于端点真值；按纪律以源码为准，控制面页只渲染返回字段，已页面内注明）。
  2. **B chat 响应无 answer_source 字段**（A 侧概念）——标注条动态切换依据端点返回 `mode`（"model"→"真模型判定"，其余→"规则替身（非模型判定）"），S2「依据端点返回，不前端硬编」达成。
  3. /api/knowledge/search 结果七键=doc_id/doc_title/version/seq/text/injection_flag/pii_flag/score（base/knowledge/search.py），按此渲染（含 injection/pii 徽标）。
- 手测清单起草落 specs/frontend-fe1/手测清单.md（B 段 18 行；A 段/动线段为 T04 起草基线，已一并预写）。
- 售后退款区：reopen=chat:send、退款审批整卡仅 admin:approve 可见（S4）、labels source 四枚举=reopen/approve/escalation_closed/抽检（base/workflow/labels.py 逐字）。
- 影子 promote 前置 window.confirm 双确认；未达标 422 hold 消息内联呈现。
- 账单 statement=text/csv 以空行分隔三段（rows/summary/disputes），前端 apiRaw+parseStatementCsv 解析（api() JSON 客户端不适用）。

## T03（2026-11-28）

- A 侧同构落地：apps/factory/routers/console.py（同构复制 B 侧，仅 _STATIC_ROOT 路径与 docstring 差异）/main.py 2 行接线/apps/factory/static/console/{index.html,app.js,style.css}。
- index.html 改造点：登录下拉=A 侧 5 账号（无服务账号选项——test_a_console_page_no_service_account_branch 断言 data-service/svc_ 零出现）；导航=工厂问答/知识管道/CPQ 报价/设备工单/ROI；无控制面入口与 /api/tenant/users 引用（test_a_no_cross_side_controlplane_endpoint 断言）。
- app.js 改造点：DEMO_ACCOUNTS=A 5 账号；登录恒 user 分支（A 无 service 分支，S3）；auth 路径=/factory/api/auth/*；ZONES=chat/knowledge/cpq/workorder/roi；矩阵副本与 B 侧同源（rbac.py ROLE_MATRIX）。
- manifest 更新=T03 授权点：factory/main.py 重算+factory/routers/console.py 登记+**去重既有 2 行重复（routers/roi.py、roi.py）**，93 行（=94-1 新增+去重 2 行→93）。

## T04（2026-11-28）

- A 侧五区+动线页落地；逐端点读源抄字段（factory/knowledge/replenish/cpq/workorder/team/roi routers+team.py run_team）。
- **动线页托管口径澄清**：/tour 与 /tour/{fname} 由 B 侧 console 路由器托管（T01 授权的新文件内追加，main.py 接线零增量）——specs S1 只定义 /console 两路由，/tour 托管点由本注记登记（路由器仍=2 个新文件边界内）。
- team/quote-run 响应真值：{run_id,status,inquiry_id,mode,synthetic[,model][,stop_stage,stop_reason][,quote_id]}（apps/factory/team.py _finish）——refused 判据=d.status==="refused"（非 d.refused 键），UI 按 stop_stage/stop_reason 呈现；成功含 quote_id。
- A 知识区：search 驱动列表（无列表端点）；publish 可带 published_processes（逗号分隔输入→列表）；import-batch rows+dry_run 报告 pre 渲染；replenish 列表+retest 按钮双入口（列表行 data-id 或输入框）。
- ROI 渲染兼容 metrics.metrics_doc 与平铺两种 payload 形状（compute_roi 输出），挂起指标 reason 如实。
- tour 幕序数据内联自验收剧本-v0.2 逐幕抄录；幕 3 明确标注 FR-B11/12/13 未做；localStorage 仅存勾选进度（纯 UI，非凭据）。

## T05（2026-11-28）

- test_no_external_refs.py：全 8 资产零 http(s)://+零 data: URI；token 禁落 localStorage（tour.js 勾选进度豁免=纯 UI 进度非凭据）；标注条动态切换表达式（resp.mode==="model" 驱动）在场。**首轮即绿=零违例**（T02/T04 写资产时已按红线自检——无违例可修，测试族为守护性断言非事后补红，如实登记）。
- test_console_auth_flow.py：S9⑤ 矩阵一致性断言（双侧 app.js 副本 vs base/tenants/rbac.py ROLE_MATRIX 逐 role 全等，import 真值直接对比）+API 层登录流（user 无 actions/service 有 actions 且三硬拒动作不在/A 无 service 分支/401 E_AUTH 包络/403 E_FORBIDDEN+request_id 不清登录态）。
- tests/web 全族 33 passed。
