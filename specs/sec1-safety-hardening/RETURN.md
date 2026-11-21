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
| T10 | （T10） | ci.yml 重写三步（venv/lock diff/gate；python 3.12）+check_ci_same_gate 升级（结构断言+--simulate 环境断言） | 结构断言 PASS+--simulate 全量（见 §5） |
| T11 | （T11） | 终态回归 ×2+审计探针 ×2+verify_traces+grep 判据+RETURN 定稿 | 见 §3/§5 |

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

## 5. T11 终态回归（取证序列：探针→run_eval→verify_traces 紧邻；gate ×2）

（T11 执行后回填）

## 6. 执行侧自省（总汇 §8 预登记）

1. **跨文件批量补丁的"断言中断=全文件丢失"**：T06b 首个补丁脚本对单文件多 pair 断言失败中断→整文件（B knowledge 七端点守卫）未落盘，被 import 探针抓到——可执行规则=多 pair 补丁逐 pair 提交生效（先写后验），或中断时回滚同文件已应用 pair（本次实际损失=2 轮返工）。
2. **夹具卫生=下游检查面**：test_shadow_promote 导出夹具残留污染 accept_shadow 检查 3 的 reports[-1] 拾取（字典序 sec1>日期）——可执行规则=写 exports/ 的测试用后即清+夹具名排序前置于日期形态文件。
3. **SQL 字符串内嵌 Python 注释**：labels 夹具状态替换把 "# 注释" 写进 SQL 字符串→OperationalError/SyntaxError 两连——可执行规则=对 SQL 字符串做文本替换后必跑目标测试（本次靠 pytest 收集错误即抓）。

## 7. 绝对路径清单（0014 课一）

- 本回报：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/sec1-safety-hardening/RETURN.md
- 执行笔记：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/sec1-safety-hardening/EXECUTION-NOTES.md
- spec 四件（demo 镜像）：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/sec1-safety-hardening/{proposal,specs,design,tasks}.md
- 变更单：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/docs/process/CHANGE-PLAN-SEC1-v1.md
- 审计探针源：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/docs/process/项目审计-2026-11-20/{ROUND2,EVIDENCE}.md
- simulate 日志：/tmp/sec1_t10_simulate.log（T10）；T11 终态日志=/tmp/sec1_t11_*.log
