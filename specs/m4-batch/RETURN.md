# RETURN — M4 合并批次：B-S10 计费 + B-S11 看板 + B-S12 影子 + 底座 v1.0 冻结 执行报告

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径，不声称生产效果。判定链路为规则替身（非模型判定）；影子报告反事实统计=规则替身链路口径；#8 kappa/#10 引用/#15 RAG 质量终值仍挂 B M3 标注批（本批次不改）。demo 计费=只计价不收费，非真实支付。

> 状态：**执行完毕（T00–T15 全部落地，本文档为定稿，交审计）**。会话=M4 合并批次执行会话（单会话排他生效，全程每轮回归前 lsof 8000/8001/8002 净态确认）。授权链=specs/m4-batch 四件 + handoffs/交接指令-m4-batch.md + proposal 决策点表（D1–D4 用户拍板全 A，2026-11-17 逐字留痕；D2=A 超出计划会话推荐属用户裁量）。

## 逐任务记录（红绿证据）

- **T00**（commit 34e988c）：权威源→demo 单向覆盖 7 文件（0006，均工作区较新已核 diff 方向）+spec 四件+handoffs 对入 demo+AGENTS 副本阶段段（0011 只改副本）+EXECUTION-NOTES 建档。前置核验：m3-supplement-signoff tag 在位+ADR-005 已冻结（adr05-lab SIGNOFF）+gate 21 项 ALL PASS 基线（/tmp/m4_t00_gate.log）+端口净态+D1–D4 拍板值全 A 核对（停止条件⑥不触发）。
- **T01a/b**（cbf6206 红 / c3dceed 绿）：红=tests/test_billing.py 6 测+test_meter 严格化（6 failed, 4 passed，ImportError ensure_schema+no such column billing_id）；绿=meter.py ensure_schema 幂等迁移（三形态）+UNIQUE 防刷+BE-<uuid4.hex[:12]>；全量 415 passed。
- **T02a/b**（b953280 红 / 21b84de 绿）：红=billable_count 6 测（ImportError）；绿=billable_count 纯函数（注入 now/严格 ≥/影子无 metered 行排除/回滚排除/租户过滤/tz 归一/对账误差 0 四态测试）；任务内修正 test_billing 顶部 import；全量 421 passed。
- **T03a/b**（812a21c 红 / 8ec2fbe 绿）：红=对账单 6 测（ImportError tier_cost_cents/statement_rows/ensure_pricing_column+端点 404）；绿=tier_cost_cents 渐进阶梯（非法形状 fail closed）+ensure_pricing_column+statement_rows 四态推导（rolled_back=audit append-only 留痕 BE 如实空；影子不入单）+GET /api/billing/statement（CSV 逐条+summary 阶梯计价+disputed 暂不计入结算=PRD §10②+影子说明行）；任务内修正 pending 行时刻笔误+404 比较归一（既有口径）；全量 427 passed。
- **T04a/b**（374a302 红 / 0efca02 绿）：红=看板 6 测（ImportError dashboard_metrics/METRICS_DOC+端点 404+ADR 文件缺）；绿=dashboard_metrics 四指标+原因四类分组+METRICS_DOC 单一口径+render_dashboard 13 列+首响指标块+/api/dashboard/metrics+ADR-007-看板.md（三判据评估命中预设规则=薄层延续，Superset 改判生产参考候选，部署形态【厂商自报】不编造实测）+accept_skeleton 检查 5（6→13 列逐字节）检查 8（对账单跨租户扩展）；**执行中发现 pen_test_tenant 同族精确行断言同步严格化**（6→13 列）；全量 433 passed。
- **T05a/b**（5694817 红 / 5f0429e 绿）：红=影子 4 测（ImportError base.workflow.shadow）；绿=shadow.py 迁移+chat 链四接入点（零计量拦截 resolved∧非影子/前缀/退款执行器影子跳过=零副作用/响应 shadow 键缺省零改动）+**S8 授权影响面**：record_event 改注入 now（required fail closed）+调用点全量固定钟；全量 437 passed+run_eval 60/60（缺省 0 佐证）。
- **T06a/b**（07045d6 红 / 8c8885c 绿）：红=simlib 5 测（文件缺失）；绿=gen_ai_edge_cases.py 双路径（D1=A 真模型机制就绪未跑——key 环境实测未注入，见偏差 D-env；无 key=规则模板 6 变换×8 源用例全过自校验 0 弃）+SIMLIB_MANIFEST total=108（g2 60+ai_edge 48）≥50+ai_edge_cases.json 48 条；测试改 helpers.http（免扩 check_network 白名单）；全量 442 passed+run_eval 60/60。
- **T07a/b**（d09825a 红 / f3754e4 绿）：红=变更触发 6 测（ModuleNotFoundError）；绿=check_change_trigger.py 四类哈希+evaluate 发布闸（缺快照 fail closed/差异类别如实）+run_eval 成功路径写快照；**FAIL→回归→PASS 循环亲测**（无快照 rc=1→run_eval 60/60→rc=0）；全量 448 passed。
- **T08a/b**（3cfbb5d 红 / 8c84d38 绿）：红=周报 4 测（ModuleNotFoundError）；绿=export_weekly_report.py（四类计数含零类/ISO 周窗口注入/知识缺口清单/合成标注首行/--now 可注入可复现/缺库 fail closed）+exports/weekly_report_2026-W47.md 真实产物（n=1 c-blk-005）；任务内修正 IsoCalendarDate 格式化+测试漏 import。
- **T09a/b**（0d65587 红 / efda812 绿）：红=影子报告+RBAC 6 测（ModuleNotFoundError+authorize 无 shadow:promote）；绿=shadow_report.py（compute_stats 分母纪律/recommend 双边恰边界 1e-9 漂移补偿/CLI 全库回放 dry-run 影子租户+复原）+rbac 第 7 动作（admin+svc 机制级硬拒）+POST /api/shadow/promote（前置=报告存在且达标且本租户+正则防穿越+旁路审计第 8 例 request_id=None=sla_breach 先例）+契约 §6 八例（权威源+demo 同文）+base_schema 常量+consumer_a 同步；**执行中发现 test_rbac 字面矩阵第三处同步**；真实冒烟：回放 108（n_judged=106/n_compared=100）自动解决率 45.3%/误判率 1.0%（c-ai-033 真实反事实发现=路由段与 judge 级差异，报告如实定位）/hold 如实/shadow_mode 复原；全量 461 passed+run_eval 60/60。
- **T10**（b6af9ea，单 commit）：base/__version__="1.0.0"+tests/contract/test_base_version.py 冻结守护+docs/plan/底座v1.0冻结记录.md（F-01..F-13 指针化清单/契约测试 9 passed 证据/A 侧形态就绪/F-13 时序注记逐字=单考+补验承诺）+权威源镜像；契约测试 9 passed；全量 462 passed。
- **T11a/b**（f573cdc 红 / 8084cb7 绿）：红=clock 7 测（ImportError base.clock+main 未收拢）；绿=base/clock.py（real 缺省逐字/fixed 注入/解析失败与非法值 fail closed；设计注释载明=时钟源边界不在 grep 四目录）+main.py 8 调用点收拢 clock.now+未用 import 移除；固定钟端到端亲测（reopen 24h 窗 1h→200/25h→422+对账 24h 窗 36h→billable/16h→pending，种子日期 2026-11-18/19/20 跨真实日期边界）；全量 469 passed+run_eval 60/60。
- **T12**（129e9b2+修复收尾 5c864e5）：A8=create_after_sales opened_at 显式预转 ISO 绑定（warnings 4→0，断言零改动）；**影响面补漏**：test_chat_refund_wiring 两处 main_mod.datetime 模块属性引用（T11b 机械后果）→测试自持 import（独立修复 commit+protected 重算）；全量 469 passed 0 warnings（提交树复跑）。
- **T13**（edd5489，单 commit）：A3 FR-B07 指针化/A4 expected.json 末尾换行/验收剧本幕 9.5 影子落地注记（lab 建议区 1）/复用清单 F-04 行 ADR-05 已裁决状态（lab 建议区 2）/诚实矩阵大更新（F-04 增仿真库+变更触发+周报；F-08/FR-B08/09/10 桩→已实现；CSAT D4=A+低置信 D3=A+时钟源 D2=A 三声明）——权威源先行+demo 同步；check_labels PASS。
- **T14**（526523b，单 commit）：accept_billing.py（9 项）/accept_dashboard.py（6 项）/accept_shadow.py（6 项，含影子报告端到端+发布闸快照比对+篡改副本反向红）+gate.sh 21→24 用例+G1-gate用例清单.md 22–24 行+check_network 白名单+4（0007 判定式）；三脚本 9/9+6/6+6/6+**gate 24 项 ALL PASS**（/tmp/m4_t14_gate.log）；test_clock urllib→helpers.http。
- **T15**（本 commit）：终态取证（见下节）+RETURN.md 定稿。

## 终态取证（T15，2026-11-18，净态启动/跑后端口净态/git 干净）

- **pytest 全量（独立 1 轮）**：**469 passed, 0 warnings**（462+7 时钟；/tmp/m4_t15_pytest.log）。
- **十验收全绿**：accept_closure **8/8** + accept_observability/gateway/knowledge/scenepack/dialogue/skeleton（gate 内 ×2 轮）+ accept_billing **9/9** + accept_dashboard **6/6** + accept_shadow **6/6**（独立取证+gate 内各 ×2）。
- **gate.sh 24 项 ALL PASS ×2**（/tmp/m4_t15_gate1.log、/tmp/m4_t15_gate2.log，内含 pytest 全量×2+run_eval×2+十验收×2）。
- **run_eval 零回归**：gate 内 ×2（60/60）+独立 1 轮 **60/60**（共 ×3；主口径 60 条零改动，shadow_mode 缺省 0；变更触发台账快照随成功路径更新）。
- **verify_traces OK**：audit 171 行 / trace 58 行 / request_id 58 个，主 span 投影与审计序列逐元素相等（取证序列=审计指令顺序：run_eval 为 verify 前最后一步，0013 课三自洽）。
- **时钟注入 grep**：base/workflow|orders|eval|billing 四业务目录零 datetime.now（0 命中，含 billing=审计指令口径）。
- **跑后端口净态**：lsof 8000/8001/8002 零监听；**git 工作区干净**（本 commit 后）。

## 偏差清单

- **D-env（T06，key 环境实测与派发参数不符）**：派发指令称"MODEL_API_KEY 已在本环境注入"，实测 launchctl getenv 与 shell env 均 NOT SET（T00+T06 两次复核）。处置=specs.md S4 明文兜底"无 key=规则兜底如实登记"：gen_ai_edge_cases.py 双路径（真模型路径机制就绪：MODEL_SYSTEM 三态定义内嵌+temperature=0+逐条自校验；无 key=规则模板确定性可复现），manifest generator=rule_template_fallback_no_key 如实登记。**AI 边缘 48 条全部经规则 judge 自校验复跑一致（0 弃）**。key 注入后重跑脚本即补 D1=A 真模型留痕。
- **D-T02（tasks T02"chat 链影子拦截"判读）**：chat 链拦截依赖 shadow_mode 迁移列（T05 范围），T02 只落重算器侧影子排除（无 metered 行不计入）；chat 链拦截=T05 红测覆盖。specs.md S1+S3 由 T02+T05 合并交付完整，无口径收窄。
- **D-T03（跨租户 404 语义细化）**：statement 端点 query tenant_id 仅允许显式指名本租户；他租户/不存在租户→404 逐字节一致（归一 request_id=test_trace_api._norm 既有口径）。disputed 关联=disputes 表当前状态（不限月），段落只列本月。
- **D-T05（record_event 注入 now）**：specs.md S8+审计指令 grep 口径含 base/billing——record_event 改 required 注入参数（None 即 ValueError），调用点全量注入（T11 收拢为 clock.now）；docstring 字面量 "datetime.now" 两次自查清理（grep 断言匹配注释字面量）。
- **D-T09（shadow_promoted=旁路审计事件）**：契约 §6 第 8 例（design §3 形状逐字），request_id=None 同 sla_breach 先例（不计入请求链路、不写 trace）——避免 verify_traces 集合破坏与 TERMINALS 检查器改动；recommend 边界 1e-9 容差=浮点漂移补偿非放宽。
- **D-T11（影响面补漏申报）**：test_chat_refund_wiring 经 main_mod.datetime 模块属性引用（T11b 移除未用 import 的机械后果）——**装配层收拢类任务的影响面 grep 须含模块属性引用（0013 课二新形态）**。修复=测试自持 import（语义零改动），独立修复 commit。
- **D-T14（accept_shadow 检查 5 独立跑语义）**：发布闸依赖 run_eval 先行写快照（gate 内用例 14→24 恒绿）；独立跑若代码在末次 run_eval 后有变更则如常 FAIL=T15 取证序列按审计指令顺序自洽（run_eval 在 verify 前）。
- **D-runtime（运行期台账文件随取证刷新）**：SIMLIB_MANIFEST.json/.last_regression_state.json 的 generated_at 随每次生成/回归刷新（内容性字段不变），随 T15 commit 固化终态。

## 断言影响面执行记录（0013 课二：盘点清单+执行中新发现）

| 处 | 授权链 | 处置 |
|---|---|---|
| accept_skeleton 检查 5（6→13 列严格化+指标块） | proposal 盘点+tasks T04 | 严格化，无放宽 |
| accept_skeleton 检查 8（对账单跨租户扩展） | proposal 盘点+tasks T04 | 扩展（404 归一逐字节+零他租户字符串） |
| test_meter 行形状（billing_id 列） | proposal 盘点+tasks T01 | 严格化（BE- 前缀断言） |
| gate.sh 21→24+G1-gate用例清单.md 22–24 行 | design §8+tasks T14（M3 T11 先例） | 只增不减（protected 重算随 commit） |
| test_rbac 字面矩阵第三处+6→7 动作 | tasks T09+执行中发现 | 严格化（admin 集合+shadow:promote） |
| pen_test_tenant 精确行断言（6→13 列） | proposal 盘点（看板行扩展）+执行中发现 | 严格化（100.0%（1/1）） |
| test_chat_refund_wiring main_mod.datetime | T11 影响面+执行中发现（D-T11） | 语义零改动（测试自持 import） |
| test_clock/test_billing_statement/test_dashboard_metrics 直用 urllib | 执行自查（check_network 抓到） | 改 helpers.http，零检查器改动 |
| record_event 签名（now required） | specs.md S8+审计指令 grep 口径 | 调用点全量严格化注入 |
| manifest/protected 重算（每任务随 commit） | 批次级授权（M3 D3 先例） | 见各 commit 授权链注释 |

## 铁律自查

- 合成标注：新增 .md 交付物（本 RETURN/EXECUTION-NOTES/ADR-007/冻结记录/周报/影子报告）首部标注行 ✓；check_labels 全 PASS（gate 用例 3）✓；check_secrets 全 PASS（每 commit 钩子+gate 用例 4；key 只走环境变量，本批次零 key 相关代码落盘，gen 脚本仅读 env 变量名）✓。
- 黄金集不入库：check_golden_deny 全 PASS（gate 用例 5，314 tracked 文件 0 命中）✓。
- 检查不削弱：断言同步全部为对齐已授权行为变更的严格化（13 列/固定钟注入/7 动作矩阵/BE- 列），无删断言无放宽；gate.sh/用例清单/check_network 改动=只增不减（protected 重算随任务，授权链在各 commit）✓。
- 判定四级铁律/安全层/路由零触碰：apps/service/judge.py、base/security/、base/dialogue/router.py 判定主干零 diff（git log m3-supplement-signoff..HEAD 复核——router.py 仅 M3 补充包既有映射函数，本批次零改动）✓。
- 审批不可绕过：promote=shadow:promote 仅 admin+svc 机制级硬拒（铁律 7）；gate 用例 4 全组合 ×3 轮全绿 ✓。
- 时钟注入：四业务目录（含 billing）零 datetime.now（独立复扫+gate 用例 21 检查 8 ×3 轮）；装配层收拢=base/clock.py 单点（D2=A）✓。
- 会话排他：全程单会话；每轮回归前 lsof 净态确认；跑后端口净态 ✓。
- 《M0实验方案》/阈值基线表：本批次零改动 ✓（#15 终值=B M3 标注批）。

## 交付物清单

- 代码：base/billing/meter.py、apps/service/recompute.py、apps/service/main.py、base/workflow/shadow.py、base/clock.py、base/tenants/rbac.py、base/workflow/closure.py（A8）、base/__init__.py（v1.0.0）
- 脚本：scripts/gen_ai_edge_cases.py、check_change_trigger.py、export_weekly_report.py、shadow_report.py、accept_billing.py、accept_dashboard.py、accept_shadow.py、gate.sh（24 项）、run_eval.py（快照写入）
- 数据：data/eval/ai_edge_cases.json（48 条）、SIMLIB_MANIFEST.json（total=108）、.last_regression_state.json（运行期台账）、expected.json（末尾换行=A4）
- 测试：新 10 文件（test_billing/test_billing_statement/test_dashboard_metrics/test_shadow_mode/test_simlib/test_change_trigger/test_shadow_report/test_clock/test_base_version/test_weekly_report）+同步 6 文件（test_meter/test_rbac/pen_test_tenant/base_schema/test_consumer_a/test_chat_refund_wiring）
- 文档：docs/adr/ADR-007-看板.md、docs/plan/底座v1.0冻结记录.md、契约 §6 第 8 例（权威源+demo 同文）、IMPLEMENTATION_STATUS.md 大更新、验收剧本幕 9 注记+复用清单 F-04 行（权威源先行+demo 同步）、specs/m4-batch/EXECUTION-NOTES.md
- 终态：pytest 469 passed 0 warnings / gate 24 项 ALL PASS ×2 / run_eval 60/60 ×3 / 十验收全绿（closure 8/8+billing 9/9+dashboard 6/6+shadow 6/6+六既有 ×2）/ verify_traces OK / grep 0 命中 / 端口净态 / git 干净 / 底座 v1.0.0 冻结记录在案

**停止，交审计（审计指令-m4-batch.md）。**
