# AUDIT — A M4-1 批次（A-S4 CPQ+F-08 计量接线）

> ⚠️ 合成演示数据 —— 本审计对象为 Demo 交付物，全部数字为合成演示口径。
> 审计 agent 只读：未写任何代码、未修任何问题、未改任何测试。取证完成已将 `data/eval/.last_regression_state.json`（run_eval 步骤 0 快照副作用）git checkout 还原，终态 git 干净（HEAD=2a3e66e）、端口 8000/8001/8002 净态。
> 审计指令：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/handoffs/审计指令-a-m4-1-cpq.md`。审计读 `demo/specs/a-m4-1-cpq/RETURN.md` + `demo/specs/a-m4-1-cpq/EXECUTION-NOTES.md`（不采信其结论，全部亲自取证）。

## 取证环境说明（伪影定性，如实前置）

1. **PYTHONPATH shim**：自检发现 `PYTHONPATH=/Applications/WorkBuddy.app/.../sandbox-center-runtime-kit/shim`（agent 运行时注入）。按审计指令全部取证命令以 `env -u PYTHONPATH` 去除 shim 后执行；自检 `PYTHONPATH=[<empty>]`、python 3.15.2。**无 shim 影响**。
2. **serial/净态/写权限**：串行独占（无并发取证）；取证前 lsof 8000/8001/8002 全空、未发现非本会话进程；写权限自检 touch+sqlite 临时库 OK（0007 课三）；git 干净 HEAD=2a3e66e（T11 commit）。
3. **verify_traces 首次 FAIL=我方取证序列伪影（不计发现）**：按审计指令取证命令字面顺序执行时，我在 `run_eval` 与 `verify_traces` 之间插入了 `accept_skeleton`，得 58 项 FAIL（"trace 多行，审计无该 request_id"）。定性：① `run_eval.py:143-152` 步骤 0 **同时清空 audit+trace**，注释明示"verify_traces 对账以本 runner 日志为自洽集合"；② `accept_skeleton.py:54` 步骤 0 调 `_accept_lib.reset_state()`，**只删 audit.jsonl 不删 trace.jsonl**（`_accept_lib.py:122-128`）；插入后 audit=18 行（accept_skeleton 自测）、trace=65 行（残留 run_eval(B) 的 58 个 id），集合不等=假红。按审计指令"伪影假设净态复跑定性"，重排为 `run_eval → verify_traces`（紧邻，符合指令原文"最后一步 [run_eval 清场后跑]"）复跑：`对账结论：OK（audit 171 行 / trace 58 行 / request_id 58 个，主 span 投影与审计序列逐元素相等）` rc=0，与 RETURN 一致。**非产品缺陷，不计发现。取证序列口径本身无问题，问题在我方执行时插入了中间步骤。**

## ① S1–S10 逐条核验

**S1 费率卡对象 — PASS**。v1.0 published 参数逐字 10 项（管理 0.12/利润 0.25/税 0.13/良率 0.98/毛坯损耗 0.05/余量 3mm/外协管理 0.08/季节上浮 0.15/学习曲线 0.05/快估系数 2.5）在 `apps/factory/ratecard.py:33-42` 与种子逐字在位；v1.1 draft 利润 0.26 其余同 v1.0（`ratecard.py:45` RATE_CARD_V11_PARAMS）；`tests/factory/test_factory_ratecard.py:86-136` 逐字参数断言/published_at=注入 FIXED_TS/两工厂租户两行/版本链追加不改写；publish draft→published/已 published=422/不存在=404 存在性不泄漏/latest_published/读零审计断言在场（test 文件 docstring L3-8 + L152-155 + cpq_api.py L285-290）；publish 审计 1 行 cpq_event 经 accept 检查1/6 亲测；契约 §6 第 11 例 detail 五键逐字在位。

**S2 最小本体+生成器 — PASS**。五对象（factory_parts/processes/equipment/materials/quote_layers）DDL 见 design §2 + `apps/factory/quotes.py` DDL，双工厂租户 6 零件/租户（accept 检查1 输出"本体 6 零件/20 报价[factory_demo]"）；全部行 synthetic=1（ratecard.py:75/quotes.py DDL + manifest.json synthetic）。生成器 seed=20261120、两次 diff=0、40 报价+20 询盘逐 ID 点数、独立算式双实现对拍经 `tests/factory/test_factory_costing.py`/test_factory_cpq_gen 覆盖（819 passed），accept 检查2 输出 `checked=40 mism=[]` 误差 0；process_card_ref 调用方注入（D-T02-1）如实登记。

**S3 五层成本引擎 — PASS**。冻结公式逐字见 specs S3，`apps/factory/costing.py` Decimal 精确算术+cents 单点 ROUND_HALF_UP（`test_factory_costing.py:134 test_cents_is_single_rounding_point` / `:142 test_no_float_drift_in_layer_rates`）；手算 fixture 三组逐层全等（EXPECTED_F1=[33660,229592,31590,73711,47912]，test L84-119）；外协 1.08/良率÷0.98/季节+重复因子哨兵在位（L107/L121）；缺设备材料 fail closed/负数量 422；层名与 refs 字段形状（L154/L179）；QuoteFlow 实跑数字 3636/10161 在 apps/factory/ data/factory/ reports/ exports/ 全零命中（诚实边界守住）。

**S4 快估四档 — PASS**。档位边界 ≤5000g/≤3 道无磨削无外协为易、难档禁快轨（`costing.py` 头部冻结常量）；快估值=五层×2.5+标注"快估参考价，非正式报价，不进签发"（`costing.py:38 QUICK_ESTIMATE_LABEL` / `:115`）；难档 refused 不给假数（`cpq.py:58-59 _QUICK_REFUSED` reason=difficult_tier_quick_track_disabled，`:160`）；快估不进签发=结构性排除（输出无 layers 无签名，costing.py:105）；accept 检查3 PASS。

**S5 询盘与报价草稿 — PASS**。INQ-/Q- ID 契约格式、quote:write RBAC、created_by=principal_id、draft 五行入 layers+latest_published+cpq_event(quote_created) 1 行（cpq.py:238）；工艺匹配失败 422 reason=process_match_failed 拒答不编造（cpq_api.py:223/226 assert）；跨租户/不存在 404 逐字节一致（cpq_api.py:373-383 `_norm(raw1)==_norm(raw2)==_norm(raw3)`）；草稿全量 GET 五层+inputs+refs+审批记录。accept 检查4/9 PASS。

**S6 审批签发红线 — PASS**。require_auth("quote:approve") 仅 approver（rbac.py 加行，B 三角色零 diff）；绑定校验 created_by==principal_id/发起不可证→ApprovalError→403 E_FORBIDDEN+denied 1 行（`quotes.py:193-198`，自批自签权限层禁止）；状态机 reducer 纯函数穷举（`quotes.py:37 TRANSITIONS / :120-123 IllegalTransition`）；签名 sha256 canonical（`:131`）+verify not_issued（`:221`）；签发审计恰 2 行 cpq_event(quote_issued,from=draft,to=issued)→metered(event_type=quote_issued)（cpq.py:295-300，状态先行计量随后）；重复 issue=IllegalTransition→422 零审计零计量。accept 检查5 PASS（自批 403+denied 1 行/draft verify=not_issued/issue 后 verify=valid）。

**S7 签名失效与费率卡 bump — PASS**。验签三态逐字（`quotes.py:212-227`：not_issued/signature_mismatch/rate_card_superseded/valid）；outcome UPSERT 覆盖（`:230-237`，quote_id PRIMARY KEY，行数不涨）；回流验收题"回流 actual_minutes→publish v1.1→旧签名 rate_card_superseded"端到端可复现，accept 检查6 PASS；生成器内嵌 canonical 签名与 quotes.py 同 spec 双实现、verify(valid) 互证（D-T04-1 如实登记）。

**S8 解释页 — PASS**。JSON 逐层下钻字段 `{"rate_card_version","hours_source","process_card"}` 逐层在场（cpq_api.py:311），历史报价引用+费率卡版本+总价；HTML 解释页同数据渲染+页首"合成演示数据"（cpq_views.py:159/178/181）+draft 页明示"草稿未签发"（`:165`）；数字全部来自成本引擎存储层，本片零模型调用结构性满足。

**S9 F-08 计量接线 — PASS**。chat resolved→metered(resolution) 审计末步收尾+billable true+主 span 投影==步序（accept 检查8 PASS，counts 含 resolution:1）；escalated/unresolved/denied 恒无 metered（test_factory_metering/test_factory_observability 语义反转=加严）；签发 metered(quote_issued)（cpq.py:298/300）；meter 白名单 `BILLABLE_EVENT_TYPES=("resolution","quote_issued")` 加值、`BILLABLE_EVENT_TYPE="resolution"` 单值常量保留（meter.py:24-25，closure.py:22 import 零 diff）；A 侧 recompute 同构独立实现零宿主域 import（grep③=0）；**对账独立 SQL 复算**：审计侧 metered 按 event_type={quote_issued:1, resolution:1} == billable_events 表 GROUP BY={quote_issued:1, resolution:1}，误差 0；cpq_event detail 五键形状与变更单§4/契约第11例逐字一致，session_id=null 不写 trace（cpq.py:64-66）；A 侧影子不接线如实登记。**断言族严格化同步（002/0013 课二）**：test_factory_chat/chat_rag/observability/run_eval_factory 逐处只增不减、`test_zero_metering_invariant_all_factory_requests` 语义反转=加严方向，EXECUTION-NOTES T00 A 组逐行清单在场；git log -p 未见断言删除/放宽。

**S10 通用 — PASS**。
- pytest 全量：819 passed rc=0（亲自跑 348.51s）；
- gate 28：rc=0，ALL PASS（27 run 行+1 内联 pytest=28；G1 清单；check_doc_numbers PASS）；
- run_eval_factory 60/60 ×2 rc=0，三指标逐行一致（引用 100% n=30/拒答 100% n=30/误拒 0% n=30，#19 分母纪律）；run_eval(B) 60/60 rc=0；accept_skeleton 11/11；
- verify_traces：净态复跑 OK（见环境说明第3条伪影定性）；
- grep 三条守恒：① apps/factory datetime.now|utcnow=0（base/clock.py:20 单点例外=设计）；② apps/factory 引用 apps.service=0；③ base import apps=0；
- 零 diff：`git diff f07334e HEAD` 对 apps/factory/judge_lite.py、machining pack、apps/service/{judge,chat,closure,approval}.py、scripts/{run_eval,accept_skeleton}.py、base/workflow/closure.py 全 0 行；B 三角色矩阵行零 diff（rbac.py diff 仅 A 两行 quote:write/quote:approve+注释）；
- base __version__=1.2.0（base/__init__.py:13）；requirements 三件 vs a-m3-signoff 零 diff；
- check_* 家族独立全 PASS：check_secrets（key 未落盘）/check_network（17 白名单文件全在册）/check_deps/check_labels/check_no_skip（819 无 skip）/check_protected（105 文件哈希一致）/check_control_plane（77 文件一致）/check_doc_numbers（7 文档对账，gate 总数命中 3 行）/check_health rc=0；
- 合成标注：CPQ 表族 synthetic=1+解释页 HTML+manifest+诚实矩阵（IMPLEMENTATION_STATUS FR-A05/F-07/F-08/FR-A07 行 A 侧消费+桩话术"规则替身（非模型判定）"行在场，≥5 行）。

## ② Critical

无。S1–S10 全 PASS；铁律 1–9 未见违反（合成标注全覆盖/key 零落盘/黄金集未入仓/F-xx 口径唯一源未动/场景包不混装/检查只增不减/审批分离自批自签禁止/无编造/规则替身标注维持）；无假绿灯（反向红 meter 白名单剔除 quote_issued→accept rc=1+对账红显式取证，RETURN 载 /tmp/am41_t11_reverse_red2.log，且本审计独立复算对拍口径成立）；判定语义零改动（judge_lite/pack 零 diff）；B 侧零回归（run_eval 60/60、零 diff 组）；审计形状与契约第 11 例逐字一致。

## ③ Important

无。

## ④ Minor（一行一条，不展开不修不进复审）

1. **变更单状态行机械态未翻转**：CHANGE-PLAN-A4-CPQ-v1.md 文件头 + CHANGE-INDEX.md:24 状态列仍为"proposed（待批）"，与"已派发执行/审计"事实不一致——已由 EXECUTION-NOTES T00 如实登记为"用户批准以派发指令为准，状态行翻转=计划会话签收批回写义务"，属已记账挂起项，非本切片出口违反。
2. **工作区权威源回写未完成**：契约 §6 第 11 例（工作区副本 cpq_event 0 命中）、CONSTRAINTS gate 计数仍 25→应 28、阈值表 #13 A 侧注记、CHANGE-INDEX 状态行——RETURN §6 已明确登记为"计划会话签收批义务（本执行侧未动工作区，0011 课二）"，tasks T00 亦明示"工作区权威源不动"；非本切片缺陷，交签收批兑现。

## ⑤ 建议区（spec 外意见，不构成本切片发现）

1. 审计指令取证命令清单把 `accept_skeleton` 列在 `run_eval` 与 `verify_traces` 之间，而 accept_skeleton 的 reset_state 只清 audit 不清 trace——若审计 agent 逐字照做且不做伪影复跑，verify_traces 必假红。建议指令模板在该处加一行注记"verify_traces 须紧邻 run_eval（其步骤 0 同时清 audit+trace）"，消除执行歧义（本次即因逐字照做触发一次伪影，经复跑定性）。
2. check_network 白名单累计 17 个文件（RETURN D-T10-1 记本批实际 +0、预授权 +2 未消耗）——白名单只增不减、check_network PASS，不构成削弱；建议后续批次对白名单做一次"逐文件仍在用"清理复核（非本切片范围）。
3. RETURN 自省第 6 条已登记"收尾汇报文件引用相对路径=0014 课一明知故犯"——建议收尾汇报模板固定含绝对路径文件清单节（交计划会话裁决是否入总汇，不在本切片审计范围）。

## ⑥ 结论

**Critical=0 且 Important=0，可提交用户签字。**（2 条 Minor 一行登记不阻塞；verify_traces 首次 FAIL 已定性为取证序列伪影并经净态复跑排除，不计发现。）
