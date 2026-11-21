# RETURN — SEC1 安全整固批执行回报（T00–T11）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 授权链=specs/sec1-safety-hardening/ 四件+CHANGE-PLAN-SEC1-v1（①-⑤已亲批）+审计指令-sec1-safety-hardening.md。
> 形态=specs/a-m4-2-ops-team-roi/RETURN.md 同构；逐任务证据（命令+输出摘要）+对抗测试逐 ID 清单+期望变更清单+偏差登记+自省。

## 1. 任务-提交映射（每任务一 commit；commit 前 check_protected+check_control_plane 当 lint）

| 任务 | commit | 交付 | 绿证据（要点） |
|---|---|---|---|
| T00 | 38964f9 | spec 四件+指令对+变更单入 demo+AGENTS 副本阶段段+EXECUTION-NOTES（前置核验+影响面 grep 五项+断言影响面清单+设计决议九条+偏差 D1-D5） | 前置：tag a-m4-2-signoff/端口净态/git 干净；protected+control_plane PASS |
| T01a | b573db3 | tests/test_refund_guard.py（14 测）红 | 14 failed=红面（词表/模块缺失+恒首单反题） |
| T01b | 7fd7866 | refund_guard.py+pack refund_guard/refund_guard_answer+chat.py 接线（S1 guard+S2 解析；judge.py 零 diff 亲证 git diff 4cc8ca6=0 行）+14 文件断言影响面同步 | 全量 pytest 891 passed |
| T01c（随 T02 后） | b30a924 | 期望库 60→66（9 改+6 增）+EXPECTED_CASES+SIMLIB 台账+accept 六件迁移+EXPECTED_SHADOW 随库重算 | run_eval 66/66 ×2+全量 pytest 899 passed |
| T02a/b | 0b33c1b / 82342f6 | tests/test_refund_executor_order.py 8 测红→绿：执行器订单级守卫+orders.status 回写+after_sales 内建绑定（refunds.order_id 列+closure 防御式迁移） | 896 passed |
| T03a/b | 5717273 / 7cded9e | rbac 硬拒+quote:approve（svc 白名单误配也拒）+base v1.4.0+冻结记录 §9 | 3 failed→rbac/contract 62 passed |
| T04a/b | 1a301c5 / b75036a | tests/test_shadow_promote.py 3 测红→绿：promote 同事务 UPDATE shadow_mode=0+accept_shadow 检查 4 严格化（促升端到端段） | accept_shadow 6/6 PASS |
| T05a/b | 40b425c / 3ba3105 | tests/test_closure_attribution.py 3 测红→绿：reopen 回滚=after_sales 归因粒度+诚实矩阵 F-07 行措辞更正（变更单③） | 897 passed |
| T06a/b | b626aaf / 924f296 | 域守卫双向对抗红→绿：deps.require_platform（A/B 两侧）+四类端点挂守卫（A/B knowledge+trace）+pen 双向扩展 | pen 29 测+knowledge/trace 契约族 84 passed |
| T07a/b | eea882d / 3a395d4 | tests/test_pack_schema_strict.py 5 测红→绿：schema 加严（fallback_answer 必填/fallback_status 枚举 resolved 禁用/keywords 非空）+四包合规核实=零补包 | strict 5 passed+schema/loader/contract 全绿 |
| T08a/b | 86c9b5d / 5523ff0 | tests/test_sec1_t08.py 9 测红→绿：A RAG 出口 mask_pii+FTS 清洗单源三处 422+statement exists 守卫+退款/SLA 审计 tenant_id+导出多包解析+verify 通用化 | test_sec1_t08 9 passed |
| T09a/b | df4615b / 3181309 | tests/test_sec1_t09.py 14 测红→绿：golden 部分预测+seed FIXED_TS+签名覆盖 qty/part_no（两实现同改+语料重生成）+latest_published 自然排序+溯源单位边界+损坏 PDF+端点类型校验四类+审批状态守卫（D3） | test_sec1_t09 14 passed |
| T10 | aea7207 | ci.yml 重写三步（venv/lock diff/gate；python 3.12）+check_ci_same_gate 升级（结构断言+--simulate 环境断言）+accept_a4_2 检查 9 随批同步（v1.4.0+judge.py 基线=派发基线判据） | 结构断言 PASS+simulate ①② PASS（完整 simulate=T11 轮 rc=0） |
| T11-fix | 0dee426 | gate round1 六处 accept 迁移缺口补齐（observability/billing/dashboard/dialogue/route_eval 覆盖+cpq 基线） | accept 五件复跑全 PASS |
| T11-fix2 | f1cf7c6 | accept_gateway 检查 4 订单冲突修复（SO-1-002=S3 连带正确行为） | accept_gateway 8/8 PASS |
| T11 | （本次提交） | 终态回归 ×2+探针 22/22×2+verify_traces OK×2+grep 判据+simulate rc=0+RETURN 定稿 | 见 §5 |

## 2. 对抗测试逐 ID 清单（S12 义务：每修一条 ≥1 反题；测试/检查只增不减）

| 探针（审计指令编号） | 对抗测试（pytest 族） | 任务 |
|---|---|---|
| ① 否定/疑问/无关词零退款 | tests/test_refund_guard.py::test_negation_never_refunds / test_question_never_refunds / test_unrelated_word_with_ret_never_refunds + eval c-adv-001/002/003 | T01 |
| ② 点名 SO-1-005 退该单 | tests/test_refund_guard.py::test_named_order_refunds_that_order + eval c-adv-004 | T01 |
| ③ 同订单二次退款 duplicate 零新 executed 行 | tests/test_refund_executor_order.py::test_same_order_second_refund_duplicate_zero_new_row + eval c-adv-005 | T02 |
| ④ 跨产品 knowledge/trace 404 | tests/factory/test_factory_pen.py::test_b_creds_a_knowledge_404_domain_guard / test_b_creds_a_trace_404_domain_guard + tests/pen_test_tenant.py::test_a_creds_b_knowledge_404_domain_guard / test_a_creds_b_trace_404_domain_guard | T06 |
| ⑤ FTS 引号三处 422 | tests/test_sec1_t08.py::test_fts_quote_b_search_422 / test_fts_quote_a_search_422 / test_fts_quote_a_chat_422 + test_fts_legit_query_still_works（误伤对照） | T08 |
| ⑥ A RAG PII 脱敏 | tests/test_sec1_t08.py::test_rag_answer_masks_pii | T08 |
| ⑦ promote 真实 mode=0 | tests/test_shadow_promote.py 全 3 测 + accept_shadow 检查 4 促升真实化段 | T04 |
| ⑧ reopen 归因独立 | tests/test_closure_attribution.py 全 3 测 | T05 |
| ⑨ svc×quote:approve=False | tests/test_rbac.py 矩阵行 + tests/test_approval_separation.py 白名单误配两条 | T03 |
| ⑩ fresh 缺审计文件对账单 200 | tests/test_sec1_t08.py::test_statement_fresh_missing_audit_200 | T08 |
| ⑪ pack 缺 fallback/非法 status/空 keywords 拒载 | tests/test_pack_schema_strict.py 全 5 测 | T07 |
| ⑫ seed 两次 diff=0 | tests/test_sec1_t09.py::test_seed_knowledge_timestamps_constant | T09 |
| ⑬ 溯源单位边界 | tests/test_sec1_t09.py::test_validate_numbers_unit_boundary | T09 |
| ⑭ 损坏 PDF 422 | tests/test_sec1_t09.py::test_parse_pdf_corrupt_returns_text_layer_false / test_corrupt_pdf_upload_422 | T09 |
| ⑮ golden 部分预测 missing | tests/test_sec1_t09.py::test_golden_partial_predictions_missing_not_keyerror / test_factory_golden_partial_predictions_missing_not_keyerror | T09 |
| 附加：签名覆盖 qty/part_no | tests/test_sec1_t09.py::test_quote_signature_covers_qty_and_part_no | T09 |
| 附加：版本自然排序 | tests/test_sec1_t09.py::test_latest_published_natural_order | T09 |
| 附加：JSON 类型四类 422+零半写入 | tests/test_sec1_t09.py 四测 | T09 |
| 附加：退款/SLA 审计 tenant 在场 | tests/test_sec1_t08.py 两测 | T08 |
| 附加：导出多包解析 | tests/test_sec1_t08.py::test_export_audit_resolves_pack_from_tenant_config | T08 |
| 附加：审批状态守卫（D3） | tests/test_sec1_t09.py 两测 | T09 |

## 3. 期望变更逐 ID 清单（变更单①两类边界对账；0013 课一）

**(a) 类 intent=refund 既有用例期望变更 = 9 条**：c-ref-001/002/003/004/005/006、c-edg-004、c-sam-001/002——expected_answer=守卫话术+expected_billable=false+expected_audit_steps=[received,judged,responded]（judged intent=refund 不变）。实测集合=EXECUTION-NOTES §1.1 grep 产物（"已为您登记退款诉求"执行话术全量=恰 9 条），与授权计数边界一致。

**(b) 类新增对抗用例 = 6 条（≤12 边界内）**：c-adv-001 否定句/c-adv-002 疑问/c-adv-003 无关词含"退"/c-adv-004 点名订单退该单/c-adv-005 同订单二次退款 duplicate/c-adv-006 不存在订单存在性不泄漏。EXPECTED_CASES 60→66。

**两类之外期望变更 = 零**（c-blk-* 十条零改动；SIMLIB_MANIFEST g2/total 与 EXPECTED_SHADOW 钉值=库规模随动的派生值重算，D4 登记）。

## 4. 偏差登记（执行侧申报）

- D1：guard"状态可退"denylist={"退款中"}（S2 未给枚举；"refunded"态由 S3 执行器守卫分层承载=EXECUTION-NOTES §3.2）。
- D2：S7"四类端点"=A knowledge/A trace/B knowledge/B trace（specs 列举含"workorders 等"，任务指令"A M4-2 交付物零触碰"优先——工单/团队/ROI 端点不挂守卫）。
- D3：proposal #15（审批状态守卫）落 T09 执行；tasks.md 未显式分配该条（spec 包内不一致=0012 课一同族），按 proposal 范围内清单执行不扩面。
- D4：accept_shadow EXPECTED_SHADOW 钉值随库重算 [144,142,2]/[75,142,52.8]/[1,136,0.7]（钉值自述规则+变更单①库边界；重算=实测回放非放宽；误判 1 条=c-adv-005 影子 dry-run 不执行→judged resolved≠期望 escalated，诚实单列）。
- D5：handoffs/README.md sec1 重复 stale 行移除（T00 索引去重）。
- D6：tasks.md T01 测试路径 tests/service/ 调整为仓库扁平约定 tests/（check_doc_numbers 真值④ glob 形状）。
- D7：tasks.md 任务序 T01c 期望库落于 T02 后（c-adv-005 链路级对抗依赖 S3 执行器守卫，避免 EXPECTED_CASES 两步 churn）。
- D8：refund 审计 detail 加 after_sales_id 字段（变更单④ 加字段合规+契约 §6 refund 例同步；trace span 同形状双写=例外一保持）。
- D9：**环境伪影登记（非本批代码）**：T03b 起用户侧 Clash Verge 代理（127.0.0.1:7897 系统代理）运行使模型轨 5 测+mock 启动 1 error 超时（故障注入端口 127.0.0.1:9 黑洞化+litellm 默认重试 ≈33s>客户端 12s；gateway/chat/team/dialogue 零 diff、T01b/T01c/T02b 三轮全绿=代理未运行基线态）；处置=交用户切换代理状态，T11 终态净态复跑定性（T11 实测见 §5）。
- D10：guard 拒绝路径审计形状=design.md §1 定稿优先于 specs.md S1"judged→escalated 正常链"措辞（tasks.md T01"审计 3 行 received→judged→responded"为可执行判据；judged 行 resolved(intent=refund) 零触碰=判定语义不重排）。

## 5. T11 终态回归（取证序列：探针→run_eval→verify_traces 紧邻 runner=0013 课三；gate ×2）

| 项 | 结果 | 证据 |
|---|---|---|
| 审计探针全转绿复跑 ×2 | **22/22 PASS ×2**（①否定/疑问/后退一步零退款+零 refunds 新行/②点名 SO-1-005 退该单/③二次退款 duplicate/④跨产品 knowledge+trace 404/⑤引号三处 422/⑥RAG PII 脱敏/⑦promote 真实 mode=0+促升后 chat 零影子/⑧reopen 归因独立×2/⑨svc quote:approve=False+端点 RBAC/⑩fresh 对账单 200/⑪三反题拒载+四包合规/⑫seed diff=0/⑬单位边界/⑭损坏 PDF 422/⑮golden 部分预测 missing） | /tmp/sec1_t11_run.sh probes（脚本内联=探针命令逐条；两轮 rc=0） |
| run_eval（B）66/66 ×2 | PASS ×2（含 J1 labels 判据 21=三类事件计数） | /tmp/sec1_t11_evalB_1.log、_2.log |
| run_eval_factory 60/60 ×2 零回归 | PASS ×2（引用正确率 100% n=30/拒答率 100% n=30/误拒率 0% n=30——与 #19 provisional 基线逐值一致） | /tmp/sec1_t11_evalF_1.log、_2.log |
| verify_traces ×2（紧邻 runner） | OK ×2（audit 240 行/trace 60 行/request_id 60 个，主 span 投影与审计序列逐元素相等） | /tmp/sec1_t11_verify_1.log、_2.log |
| gate 全项 ×2 | **29/29 ALL PASS ×2，rc=0 ×2** | /tmp/sec1_t11_gate_1.log、_2.log |
| 十一验收 accept_skeleton ×2 | 11/11 PASS ×2 | /tmp/sec1_t11_skeleton_1.log、_2.log |
| accept 家族（gate 内含） | accept_a4_2 9/9+accept_a4_cpq 9/9+accept_dialogue 8/8+accept_gateway 8/8+accept_observability 8/8+accept_billing 9/9+accept_dashboard 6/6+accept_closure/billing/knowledge/scenepack/factory/a3_qa… 全部 PASS（gate 用例 7/16-29） | gate 两轮日志 |
| grep 判据 | judge.py 对派发基线 a-m4-2-signoff 零 diff（git diff=0 行）；apps/factory 零 datetime.now（0 命中）；apps/factory 零宿主域 import（0 命中——grep 2 处=docstring 文档引用非 import，基线既有：judge_lite.py:5/knowledge.py:8）；base 零 apps import（0 命中） | git diff+grep 实测 |
| judge_lite 对拍全等 | tests/factory/test_factory_chat.py 对拍测试绿（gate 用例 1 含 939 passed：模型轨 5 测=代理关闭后恢复全绿） | gate 日志 |
| check_deps 零新增 | pip freeze==lock（79 项一致）+顶层 import 白名单内（含 refund_guard 纯标准库新模块） | check_deps PASS |
| check_health/check_doc_numbers/check_no_skip | files_over_400=0+doc_numbers 7 文档对账一致（gate 总数 29 命中）+无 skip（939 collected） | gate 用例 2/25+check_health |
| simulate（T10 验收） | check_ci_same_gate --simulate 全序列 PASS：①venv 在位→②install→②b lock 79 项一致→③gate 全项 rc=0——本地逐步骤模拟 CI 通过 | /tmp/sec1_t11_simulate.log（rc=0） |
| 十六验收出口判据 | 1-6 全达成（proposal 出口判据逐条） | 本表+§1-§4 |

**环境伪影处置闭环（D9）**：T03b 起 Clash Verge 系统代理使模型轨 5 测+accept_gateway 模型调用超时（loopback 故障注入端口黑洞化+litellm 重试 ≈33s>12s）——用户 2026-11-21 亲答"现在关代理"后净态复跑：pytest 939 passed（5 模型测恢复）+gate 29/29 ×2+simulate rc=0 全绿；gateway/chat/模型轨代码全程零 diff（T01b/T01c/T02b 基线三轮全绿佐证代理未运行=正常态）。D9 关闭。

## 6. 执行侧自省（总汇 §8 预登记）

1. **跨文件批量补丁的"断言中断=全文件丢失"**：T06b 首个补丁脚本对单文件多 pair 断言失败中断→整文件（B knowledge 七端点守卫）未落盘，被 import 探针抓到——可执行规则=多 pair 补丁逐 pair 提交生效（先写后验），或中断时回滚同文件已应用 pair（本次实际损失=2 轮返工）。
2. **夹具卫生=下游检查面**：test_shadow_promote 导出夹具残留污染 accept_shadow 检查 3 的 reports[-1] 拾取（字典序 sec1>日期）——可执行规则=写 exports/ 的测试用后即清+夹具名排序前置于日期形态文件。
3. **SQL 字符串内嵌 Python 注释**：labels 夹具状态替换把 "# 注释" 写进 SQL 字符串→OperationalError/SyntaxError 两连——可执行规则=对 SQL 字符串做文本替换后必跑目标测试（本次靠 pytest 收集错误即抓）。
4. **T02 行为的跨脚本连带**：订单级守卫使"同订单二次退款"全链路变 duplicate——accept_gateway 检查 1/4 同订单连用即断（T11-fix2）——可执行规则=行为变更类任务的 accept 脚本影响面清单要包含"脚本内多检查共用同一订单/资源"的次序敏感面（0013 课二的资源维度扩展）。

## 7. 绝对路径清单（0014 课一）

- 本回报：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/sec1-safety-hardening/RETURN.md
- 执行笔记：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/sec1-safety-hardening/EXECUTION-NOTES.md
- spec 四件（demo 镜像）：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/sec1-safety-hardening/{proposal,specs,design,tasks}.md
- 变更单：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/docs/process/CHANGE-PLAN-SEC1-v1.md
- 审计探针源：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/docs/process/项目审计-2026-11-20/{ROUND2,EVIDENCE}.md
- simulate 日志：/tmp/sec1_t10_simulate.log（T10）；T11 终态日志=/tmp/sec1_t11_*.log

## 8. Important-1 修复段（i1-fix1，2026-11-21；授权链=specs/sec1-safety-hardening/AUDIT.md §3 Important-1+用户修复指令）

**三要素**：

1. **移动方案（自洽段外移=剪切粘贴+import，零断言删除/零行为变更）**：`routers/cpq.py` 头部自洽段外移既有 `cpq_views.py`（A M4-1 T11 拆分先例形态）——① `_QUICK_REFUSED` 快估响应常量（specs S4/design §5 逐字值）剪切粘贴至 cpq_views.py，cpq.py 改为 import；② `SEASON_MONTHS`（S3 冻结值 frozenset({11,12})）删本地重复定义改 import cpq_views 既有同值定义；③ 移除本地 `cpq_event` 定义（原 :64-66）——M4-1 T11 拆分遗留的遮蔽重复：cpq.py import 列表本已含 `cpq_views.cpq_event` 且两函数体逐字相同（`log_step(request_id, tenant_id, None, "cpq_event", detail, path=AUDIT_PATH)`），移除后端点走 cpq_views 版=零行为变更（`cpq_event.__module__`=apps.factory.cpq_views 直调取证）。**T09 两组类型校验断言完整保留**：现 cpq.py:123-124（requirements 非串写库前 422）/ :373-374（actual_minutes 非整数或 bool 422），grep 在场取证。
2. **行数账**：`apps/factory/routers/cpq.py` **405→396**（+2 import 行 −11 外移段；400 硬判据内余量 4）；`apps/factory/cpq_views.py` 194→199。连带重算（修复指令预授权"manifest/protected 相应重算"；先例 T01b/T02b/T11-fix2 同款）：`scripts/control_plane_manifest.txt` :18/:23 两文件哈希行 + `scripts/protected_baseline.txt` :15 manifest 哈希行；复跑 check_control_plane 90 项 PASS + check_protected 119 项 PASS。
3. **复跑证据**：pytest **939 passed rc=0**（首跑 4 failed=control_plane 哈希连带，清单重算后全量复跑全绿）；gate.sh **ALL PASS（29 项，rc=0）**（/tmp/i1fix1_gate.log，含用例 29 检查 9 judge.py 对 a-m4-2-signoff 零 diff）；探针快检 **⑨⑪ 7/7 ALL PASS**（/tmp/sec1_i1fix1_probes.py rc=0：⑨ svc 直调/混合白名单误配 quote:approve 双 False+approver 对照 True；⑪ 缺 fallback_answer/fallback_status=resolved/空 keywords 三反题拒载+四包合规）；run_eval **66/66**；run_eval_factory **60/60**（三指标 100%/100%/0% 与基线逐值一致）；端口净态；`data/eval/.last_regression_state.json` 已复原，git 干净（除本 commit）。

**⚠ 停机登记（停止条件③触发，交用户决断）**：修复后 `check_health` 仍 rc=1——残留 `FAIL health files_over_400: 478 行 apps/service/routers/chat.py`（cpq.py FAIL 行已消失）。**事实**：chat.py 在派发基线 4cc8ca6=394 行（<400），SEC1 T01b/T02b/T08b 接线共加 84 行→478；审计当期原始日志 `/tmp/sec1_audit_health.log`（2026-11-21 19:19）同含该 FAIL 行，但 AUDIT.md §3 引用块未列（引用不完整）——chat.py 与 cpq.py 同为 files_over_400 越限，然不在 Important-1 登记范围；本指令修复目标（唯一）=cpq.py，chat.py（S1 守卫所在最敏感编排面）未获拆分授权，未动。**cpq.py 的 Important-1 目标已达成（405→396）**；files_over_400=0 与 check_health rc=0 全仓达标须用户决断：扩范围走变更单拆 chat.py，或另行派单。复审会话派发前须先处置此项。

## 9. Important-1 扩范围修复段（i1-fix2，2026-11-21；授权链=CHANGE-PLAN-SEC1-I1-EXT-v1（用户 2026-11-21 拍板"扩范围"）+AUDIT.md §3 Important-1+用户修复指令 i1-fix2）

**三要素**：

1. **移动方案（纯移动=剪切粘贴逐字+import，零断言删除/零行为变更）**：`routers/chat.py` SEC1 接线自洽段下沉既有 `apps/service/refund_guard.py`（SEC1 refund 域模块=变更单候选一）：5 符号剪切粘贴——`_chat_refund_wiring`（D9 执行器接线，SEC1 S10 after_sales_id 双写）/`_refund_answer_for_order`（S2 订单解析包装）/`REFUND_BLOCKED_ORDER_STATUSES`（S2 状态可退 denylist）/`_refund_over_limit_precheck`（D9 超限预判+S2 订单解析口径）/`_refund_execute`（D9 执行段+T01b 守卫拒绝改写）——对 HEAD 版 chat.py 逐行字节比对 **diff=0**（131 行含注释/空行/行序逐字一致）。**路由主体与守卫调用点不动**：chat() 编排层调用链原位（_refund_over_limit_precheck/judged 落盘/S1 守卫复核 refund_guard/_refund_execute/_meter_or_respond/finalize_answer 全部留在 chat.py，请求处理流程零改动）；chat.py 回 import `_chat_refund_wiring` 供 tests/test_chat_refund_wiring.py `chat_mod._chat_refund_wiring` 直调兼容（`is` 同对象取证；**tests 零触碰**=protected 测试面零改动）；随块死 import 清理（execute_refund/REFUND_AUTO_LIMIT_CENTS/closure_ensure_schema/parse_order_id）。**judge.py/main.py/deps.py/judge_lite 零 diff**。
2. **行数账+连带重算**：`apps/service/routers/chat.py` **478→351**（400 硬判据内余量 49；构成=派发基线 394+SEC1 T01b/T02b/T08b 接线 84=478）；`apps/service/refund_guard.py` 43→191。连带重算（修复指令预授权；i1-fix1 同款）：`scripts/control_plane_manifest.txt` chat.py 哈希行 + `scripts/protected_baseline.txt` manifest 哈希行各 1 行；复跑 check_control_plane **90 项 PASS** + check_protected **119 项 PASS**。
3. **复跑证据**：check_health **rc=0 files_over_400=0**（243 个 .py；**chat.py+cpq.py 双达标=§8 停机登记项闭环**；复杂度硬面 chat.py/chat_segments.py/main.py/deps.py 全函数 ≤15）；pytest **939 passed rc=0**（净态复跑 422.93s，/tmp/i1fix2_pytest_2.log）；gate.sh **ALL PASS（29 项，rc=0）**（/tmp/i1fix2_gate.log，用例 29 检查 9 亲证 judge.py 零 diff vs a-m4-2-signoff）；探针快检 **①②③ 6/6 ALL PASS**（/tmp/i1fix2_probes_123.log，守卫接线面回归：①否定/疑问/后退一步=零 refunds 写路径+零 refund 审计行+responded 不计量转人工 ②点名 SO-1-005 退该单（refund 审计行 order_id=SO-1-005）③同单二次退款 duplicate+零新 executed 行）+**⑨⑪ 7/7 ALL PASS**（/tmp/i1fix2_probes_9_11.log：svc quote:approve 双 False+对照不误伤；三反题拒载+四包合规）；run_eval **66/66**；run_eval_factory **60/60**（三指标 100%/100%/0% 与基线逐值一致）；verify_traces **OK（240/60/60，紧邻 runner=0013 课三）**；端口净态（8000/8001 无监听）；`data/eval/.last_regression_state.json` 已复原，git 干净（除本 commit）。

**环境伪影登记（非代码回归，T11 D9 同款）**：首跑 pytest 8 failed+1 error，两类均非移动引入——①5 模型轨 mock 端点超时+1 ERROR（test_gateway_model×3/test_dialogue_router×1/test_factory_team_guard×1+test_factory_team_model ERROR）：本机系统代理开启（`scutil --proxy` HTTPProxy=127.0.0.1:7897）致 litellm 栈对 loopback 8001 黑洞（T11 D9 已登记同款），`NO_PROXY='*'` 环境净态单测转绿实证（1 passed in 4.53s）+全量复跑 939 全绿，gateway/模型轨代码零 diff；②3 控制面哈希连带（test_factory_maintenance_pack×1/test_pack_selection×2）=chat.py 哈希变更的预期连带，清单重算后复跑 3 passed。失败面均不在 chat.py/refund_guard.py 消费路径；直击面（test_chat_refund_wiring+test_refund_guard+test_escalation_reason=30 测）首轮即全绿。取证全程统一 `NO_PROXY='*'` 环境净态（代码零改动，仅 shell 环境）。

**停止，交复审**：§8 停机登记的 chat.py 478 行 FAIL 已消除、check_health rc=0 全仓达标；按审计指令-sec1-safety-hardening.md 复审段派发新会话（复审按扩展范围核验 **cpq.py+chat.py 双文件 ≤400**+全量回归，结论写入 specs/sec1-safety-hardening/AUDIT-fix1.md）。审计引用不完整事实（AUDIT.md §3 复现块仅列 cpq.py FAIL 行、原始日志 /tmp/sec1_audit_health.log 双 FAIL 并存）如实保留于 §8 登记，不构成审计结论错误。
