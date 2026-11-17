# EXECUTION-NOTES — M4 合并批次执行交接笔记（边执行边维护）

> ⚠️ 合成演示数据 —— 本笔记属 Demo 交付物工作记录，全部数据为合成演示口径。

> 用途：长批次上下文压缩后凭本笔记续作（派发指令纪律）。格式：每任务一行——任务号 / 红绿证据 / 偏差 / 下一步。

## 环境（T00 确认）

- 排他会话：全程单会话触碰 demo（PLAYBOOK §9）；每轮 pytest/gate 前 lsof 8000/8001/8002 净态确认。
- demo HEAD 起点=8730360（tag m3-supplement-signoff 在位 ✓）；ADR-005 已冻结（specs/adr05-lab/SIGNOFF.md ✓）。
- **MODEL_API_KEY 环境实测未注入**（launchctl getenv + shell env 均 NOT SET，2026-11-17 T00 时点）——派发指令称"已注入"与实测不符。处置=T06 双路径脚本（真模型路径机制就绪；缺 key 按 specs.md S4 明文兜底"无 key=规则兜底如实登记"执行并登记偏差，不编造 AI 生成留痕）。T06 执行时再查一次 key。
- D1–D4 拍板值核对：全 A（proposal 决策点表逐字留痕）✓ → 停止条件⑥不触发。

## 任务流水

- **T00**（进行中）：权威源→demo 同步 7 文件（0006 单向覆盖：验收剧本/PRD-B/路线图/复用清单/M0实验方案/阈值表/总汇——全部工作区较新，已核 diff 方向）+ spec 四件+handoffs 对入 demo + AGENTS 副本阶段段=M4 执行中（0011 只改副本）+ 前置核验（tag/ADR-005/端口净态/D1–D4）。待办：gate 21 基线绿取证 → commit。

- **T01**（完成，commit cbf6206 红 / 见 git log 绿）：红=test_billing 6 测+test_meter 严格化（6 failed, 4 passed）；绿=meter.py ensure_schema 幂等迁移+UNIQUE 防刷+BE-<uuid12>；全量 415 passed；manifest meter.py+protected（manifest/test_meter/test_billing 59 行）重算随任务。偏差：无（UNIQUE 索引对既有测试零破坏，逐文件盘点过 test_reopen_rollback/test_meter 插入点）。下一步=T02 重算器。

- **T02**（完成，commit b953280 红 / 本次绿）：红=6 测 ImportError；绿=billable_count 纯函数（matured/边界严格 ≥/影子无 metered 行排除/回滚排除/租户过滤/tz 归一/对账误差 0 四态测试）；全量 421 passed；manifest+protected 重算随任务。**任务切分偏差（登记）**：tasks T02 文字含"chat 链影子拦截"——实做判读=chat 链拦截依赖 shadow_mode 迁移列（T05 范围），T02 只落重算器侧影子排除（无 metered 行不计）；chat 链拦截=T05 红测覆盖（零计量断言）。specs.md S1+S3 由 T02+T05 合并交付完整，无口径收窄。

- **T03**（完成，commit 812a21c 红 / 本次绿）：红=6 测 ImportError+端点 404；绿=tier_cost_cents+ensure_pricing_column+statement_rows 四态+端点 CSV（跨租户 404 归一 request_id 逐字节=test_trace_api 既有口径；disputed 暂不计入结算=PRD §10②；rolled_back 行 BE 如实空）。任务内修正 2 处：pending 行时刻笔误（T03a 数据）/404 比较归一（非放宽——既有测试家族同口径）。全量 427 passed；manifest+protected 重算随任务。**设计细化登记**：跨租户 404 语义=端点 query 显式指名他租户（token 身份不可变），提供可测 404 路径，实现 specs『他租户 404 存在性不泄漏』；statement 的 disputed 关联=disputes 表当前状态（不限月），段落只列本月。下一步=T04 看板。

- **T04**（完成，commit 374a302 红 / 本次绿）：红=6 测；绿=dashboard_metrics+METRICS_DOC+端点+模板+ADR-007 记录（薄层延续命中预设规则）+检查 5 严格化（13 列）+检查 8 扩展（对账单跨租户）。**断言影响面执行中发现 1 处（0013 课二）**：pen_test_tenant 同族精确行断言（grep 全仓确认为唯一漏网）→同步严格化 6→13 列+protected 重算。全量 433 passed。下一步=T05 影子开关。

- **T05**（完成，commit 5694817 红 / 本次绿）：红=3 failed（+1 回归守护默认绿）；绿=shadow.py 迁移+chat 链四接入点（配置读取/零计量/前缀/执行器跳过/响应键）。**断言影响面执行中发现 2 类（S8 授权）**：①审计 grep 口径含 base/billing→record_event 改注入 now（required，fail closed），调用点 main.py+test_meter+test_billing 全量注入固定钟；②docstring 字面量 datetime.now 两次自查清理（shadow.py/meter.py）。全量 437 passed+run_eval 60/60。下一步=T06 仿真库。

- **T06**（完成，commit 07045d6 红 / 本次绿）：台账 total=108（g2 60+ai_edge 48）≥50；规则兜底 6 变换×8 源用例全过自校验（0 弃）；真模型路径机制就绪未跑（key 未注入，S4 兜底如实登记）。任务内：测试改 helpers.http（免扩 check_network 白名单）。全量 442 passed+run_eval 60/60。**待用户动作**：key 注入后可重跑 gen_ai_edge_cases.py 补 D1=A 真模型留痕（机制就绪）。下一步=T07 变更触发。

- **T07**（完成，commit d09825a 红 / 本次绿）：四类哈希+发布闸 evaluate（缺快照 fail closed/差异类别输出）+run_eval 成功写快照；FAIL→回归→PASS 循环亲测（无快照 rc=1→60/60→rc=0）。全量 448 passed。下一步=T08 周报。

- **T08**（完成，commit 3cfbb5d 红 / 本次绿）：周报导出（四类计数/本周窗口/知识缺口清单/合成标注首行/ISO 周命名/--now 注入可复现/缺库 fail closed）+exports/weekly_report_2026-W47.md 真实产物（n=1 c-blk-005）。全量绿见后续 T15 终态。下一步=T09 影子报告+切正式（契约 §6 加 step）。

- **T09**（完成，commit 0d65587 红 / 本次绿）：影子报告端到端回放成立（108 库/106 判定/100 可比/45.3% 自动解决率/1.0% 误判=路由段与 judge 级差异的真实反事实发现/hold 如实）+切正式端点（RBAC 第 7 动作+机制级硬拒+旁路审计第 8 例 request_id=None=sla_breach 先例）+契约 §6 八例（权威源+demo 同文）。**影响面执行中发现**：test_rbac 字面矩阵第三处同步；recommend 浮点边界 1e-9 补偿。全量 461 passed+run_eval 60/60。下一步=T10 底座冻结。

- **T10**（完成，单 commit）：__version__=1.0.0+守护测试+冻结记录（指针化清单/9 passed 证据/A 侧形态就绪/F-13 单考+补验承诺逐字）+权威源镜像。全量绿随 T15 终态取证。下一步=T11 时钟。

- **T11**（完成，commit f573cdc 红 / 本次绿）：base/clock.py 三形态+main.py 8 调用点收拢；固定钟端到端（reopen 窗/对账窗跨真实日期边界）亲测；real 缺省零回归（run_eval 60/60）。全量 469 passed。下一步=T12 A8。

- **T12**（完成，commit 129e9b2 + 修复收尾）：A8 修复 warnings 4→0（create_after_sales opened_at 预转 ISO 绑定，断言零改动）；**影响面补漏申报**：test_chat_refund_wiring 经 main_mod.datetime 模块属性引用（T11b 移除未用 import 的机械后果）→测试自持 import，独立修复 commit+protected 重算。全量 469 passed 0 warnings（提交树复跑）。教训登记（0013 课二延伸）：装配层收拢类任务的影响面 grep 须含模块属性引用（main_mod.X）。下一步=T13 文本同步。

- **T13**（完成，单 commit）：A3/A4/剧本幕 9 注记/复用清单 F-04/诚实矩阵大更新（含 CSAT D4=A/低置信 D3=A/时钟源 D2=A 三声明）。下一步=T14 门禁基线。

- **T14**（完成，单 commit）：三验收脚本 9/9+6/6+6/6+gate 24 项 ALL PASS；check_network 白名单+4（0007 判定式）；protected 69 行重算；test_clock urllib→helpers.http。注意=accept_shadow 检查 5 依赖 run_eval 先行（gate 内恒绿；独立跑需先 run_eval——发布闸设计语义本身）。下一步=T15 终态。

- **T15**（完成，本 commit）：终态取证=pytest 469 passed 0 warnings（独立）+十验收全绿（closure 8/8+billing 9/9+dashboard 6/6+shadow 6/6+六既有 gate 内 ×2）+gate 24 项 ALL PASS ×2（/tmp/m4_t15_gate1.log、gate2.log）+run_eval 60/60 ×3（gate×2+独立）+verify_traces OK（171/58/58）+grep 0 命中+端口净态+git 干净。RETURN.md 定稿交审计。批次执行完毕，停止。

----

**【主会话补登 2026-11-18】审计派发口径（用户 2026-11-17 拍板）：M4 审计由用户亲自开新会话粘贴 handoffs/审计指令-m4-batch.md 派发——主会话不代派审计、不预审；进度依据=本笔记+RETURN.md。另登记：MODEL_API_KEY 派发核验时曾在（主会话 shell SET）、执行时不在（子代理双查）——D1=A 真模型路径未执行，48 条 AI 边缘=规则模板生成（specs.md S4 明文兜底，RETURN D-env 如实登记），真模型补跑待 key。**

----

**【主会话签收注记 2026-11-18 深夜】M4 出口达成（用户签字；审计 Critical=0/Important=0/Minor=0；tag m4-exit）。运行期台账产物（.last_regression_state.json/SIMLIB_MANIFEST generated_at 刷新）随本 commit 入库（审计建议区④处置）。下一步=M4 签收后首批（CHANGE-PLAN-REVIEW-2026-11-18-v1）。**
