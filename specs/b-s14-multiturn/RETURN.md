# RETURN — B-S14 切片（短期多轮上下文 L1，T00–T06）

> 日期：2026-11-24 ｜ 执行 agent 会话（单会话排他窗口全程）｜ 授权链=CHANGE-PLAN-B14-L1-v1（D12=A 立项裁定，权威源=记忆策略 ADR ③ §3 做 L1 不做 L2/§4 七护栏/§5.5 窗口）+specs/b-s14-multiturn/ 四件+handoffs/交接指令-b-s14-multiturn.md。
> ⚠️ 合成演示数据 —— 本文件属 Demo 交付物，全部数字为合成演示口径；**停止条件①曾触发一次（T05 真模型轨 key 失效挂起，如实登记不静默兜底——0013 课一），2026-11-24 key 恢复后已补跑解除挂起（真模型轨命中率 33.33% 实测回填 #16）**。
> 形态=specs/m4f1-batch/RETURN.md 同构；逐任务证据+终态取证数字+偏差清单+断言影响面+铁律自查+停止交审计。

## 一、逐任务红绿与交付

| 任务 | commit | 交付 | 绿证据 |
|---|---|---|---|
| T00 | `e65f80c` | spec 四件+指令对入 demo+AGENTS 副本阶段段=B-S14 执行中+EXECUTION-NOTES 建档（断言影响面 14 处+偏差 D-T00-1/2/3+D-env-1/2/3）；前置 m4f1-signoff tag/git 净/端口净/key SET 未打印 | 基线 gate 30/30 外层+accept_final 干净环境 6/6 rc=0（内含 gate×2）全绿；README 计数 14→15 对齐真值 |
| T01a | `bbdb5b3` | tests/test_multiturn.py 6 测红（四结局全落/交替历史/审计步序不变式零影响） | 6 failed=红面（assistant 行未落库） |
| T01b | `6f9eb2e` | chat.py 落库段增 role=assistant 行（四结局全落，text=finalize 后最终答案，clock.now 口径）+断言影响面 4 处严格化（pen_test 1→2/accept_skeleton 2b 2→4 与检查5 5→10/审计期望 refund 4 行）+manifest/protected 随任务重算 | pytest 972 passed（966+6）+accept_skeleton 11/11+protected 124/control_plane 双 PASS |
| T02a | `c6a8075` | tests/test_window.py 13 测红（同 session 隔离/跨会话 0/预算/轮数/确定性重放/轮序号） | collection error（window.py 未建）=红 |
| T02b | `a5cc801` | base/dialogue/window.py 纯函数 assemble_window（同 session 硬隔离/(created_at,id) 稳定排序/一问一答=轮[用户拍板 A]/滚动最近 max_turns 轮/超预算整轮丢弃/最新轮超预算→空窗口/turn_seq 不重编号/零时钟依赖）+protected 登记 test_window.py | 13/13+protected 125/control_plane 双 PASS |
| T03 | `0e2d0b0` | model_generate/_model_call/reply 各增可选形参（history/messages，缺省 None=既有逐字）+_rag_segment window 注入（mode=model）+chat() 窗口装配（仅 mode=model+resolved）+judged 条件字段 context_turns+base_schema 同步+护栏 3 结构断言钉死+安全层反题/rule 模式零改动 e2e+manifest/protected 重算 | pytest 996 passed+accept_dialogue/accept_gateway PASS+protected 126/control_plane 92 双 PASS |
| T04a | `3972cc9` | tests/test_simlib.py 形状断言族扩展 3 测+gen_multiturn_cases.py 用例表 15 条×五类（D-T04-1 扩展字段） | multiturn_cases.json 未生成=红 |
| T04b | `18b5b2d` | data/eval/multiturn_cases.json 15 条×五类反题（省略实体 4/指代回指 4/正常多轮 3/跨会话隔离反题 2/安全层反题 2），generator=rule_replay 可复现（回放×2 逐轮一致，时间戳不入产物）；自校验=rule_stand_in API 全量回放；D-T04-2=隔离反题 final 选 RAG 型问句 | test_simlib 8/8（含新增 3 测） |
| T05 | `cd4e897` +（补跑 commit 本次） | scripts/run_multiturn_eval.py 双开关 runner（--endpoint/--mechanism）+机制轨报告 multiturn_eval_20261124_160025.json +**真模型轨补跑报告 multiturn_eval_20261124_185526.json**；#16 provisional 首值登记（demo+工作区双写，双轨齐）；D-T05-1/2/3 | 机制轨 15/15 PASS failed=0（状态/隔离=0/安全逐字/context_turns）；**真模型轨 key 恢复后补跑 9/15 PASS、实体命中 3/9=33.33%（n=9，总 n=15；29 calls usage 厂商自报）**，failed=6 全在 entity_hit（模型多轮消歧真实效果）；lint 三绿 |
| T06a | `6770e11` | 文本同步：诚实矩阵 FR-B04"多轮未做"→短期多轮 L1 已实现 Demo 口径（护栏 6 不写长期记忆能力）+AGENTS 在办段=执行完毕待审计+总汇 §8 B-S14 段（demo+工作区双写）；doc_numbers 7 文档对账 PASS | check_doc_numbers PASS |
| T06b | （本次提交） | 两轮全量回归（gate 31×2）+本 RETURN；期间抓出 D-T06-1/D-T06-2 两处 T01b/T04/T05 遗留并修复（fix1=4e84e51/fix2=fa3bda4） | gate 31 ALL PASS ×2（rc=0，顶层 FAIL=0），两轮 PASS 行归一 diff=0；见 §二 |

## 二、终态取证数字

- **pytest 全量**：独立 1 轮 **999 passed**（/tmp/b14_t06_pytest_pre.log，517s）+gate 内 ×4（两轮 gate 各跑 accept_final 内含 gate 内层 30×2，每次含 pytest 全量）——0 failed 0 skip（966 基线 +T01 6 +T02 13 +T03 接线 11 +T04 题集 3=999）。
- **gate.sh 31 项 ALL PASS ×2**（ROUND1 rc=0 @17:35:37 / ROUND2 rc=0 @18:23:43；/tmp/b14_t06/round1.log、round2.log；顶层 FAIL 数 R1=0/R2=0；两轮 PASS 行归一时间戳/ID 后 diff=0）——外层 31 项含第 31 项 `PASS 31 final acceptance`。
- **accept_final 六检查全过 ×2**（两轮 gate 内第 31 项）：①gate.sh 全项 rc=0 ×2（内层防递归排除 31）②accept 家族 16 脚本 rc=0 ×2+诚实矩阵行级引用核对 ③**run_eval 60/60 连跑 ×2 两次一致 + run_eval_factory 60/60 连跑 ×2 两次一致**（主口径 60 条零改动=L0 逐位一致佐证）④verify_traces OK ×2 ⑤seed 重建两次租户库 sha256 diff=0 ×2（platform.db salt 随机排除）⑥两次全量连跑结果一致（确定性总验证）。
- **十一验收 accept_skeleton 11/11 rc=0**（accept_final 家族第 16 脚本内，每轮 gate ×2，两轮共 4 次）。
- **专项取证**（T01–T04 已验，回归再证）：窗口跨会话隔离=0（test_window 13/13）/四结局全落（test_multiturn 6/6）/安全层反题逐字一致（test_multiturn_wiring 11/11）/context_turns 条件字段仅多轮 model resolved 生效。
- **真模型轨补跑**（2026-11-24 key 恢复，/tmp/b14_t05_rerun.log + reports/multiturn_eval_20261124_185526.json）：track=model，DeepSeek 真调 29 calls（2902 prompt+2092 completion tokens，usage【厂商自报】），**9/15 PASS、实体命中 3/9=33.33%（n=9 实体题，总 n=15）**；failed=6 全部落在 entity_hit，status/隔离/安全逐字/context_turns 判据全过；失败题答案串入他题实体=模型多轮消歧真实效果，非工具缺陷（诊断见 D-T05-1）。
- **时钟注入 grep**：新增脚本 run_multiturn_eval.py 用 datetime 仅生成报告时间戳（非业务判定），业务代码零新增 datetime.now（既有许可口径不变）。
- **提交前 lint 三绿**：protected 126 文件哈希一致 / control_plane 92 一致 / doc_numbers 7 文档对账一致。
- **端口净态**（8000/8001/8002 lsof 空）+git 两仓库干净（本 commit 后）。

## 三、偏差清单（如实，逐条带处置）

1. **D-T05-1 真模型轨挂起（停止条件①）→ 2026-11-24 已闭环**：初次 preflight——DeepSeek key 余额预检返回 `401 invalid`（key=****ad56 失效，非 402 余额不足），按停止条件①挂起真模型轨、机制轨继续全交付，**不静默兜底、不冒充真模型效果（铁律 9）**。**补跑处置**：用户恢复有效 key（key=****c4e7，从 keychain `MODEL_API_KEY` 带 account 条目直取入 env，零落盘零打印；排查发现 keychain 存在同名双条目，不带 `-a` 默认命中旧失效条目=此前误读根因）→ 起 8002 转发器（ADR-006 先例，档位名重写 fast→deepseek-chat/quality→deepseek-reasoner，key 内存透传）→ `.venv/bin/python scripts/run_multiturn_eval.py` 真模型轨补跑成功，留痕 `reports/multiturn_eval_20261124_185526.json`（track=model，29 calls）。结果 **9/15 PASS、实体命中 3/9=33.33%**，failed=6 全在 entity_hit——诊断确证为模型多轮消歧真实效果（6 题答案串入他题实体，但 status 全 resolved/resolved、context_turns 判据到位证明历史注入生效、判定链零 diff），非工具缺陷，如实回填不粉饰。
2. **D-T05-2 #16 首值登记口径 → 双轨齐**：proposal/design 写"#16 首值=真模型轨 run 命中率"；挂起期按铁律 9 先登记机制轨结构判据 15/15（n=15），**不填真模型命中率估计值**；key 恢复补跑后回填真模型轨实测 **33.33%（3/9，n=9 实体题；总 n=15）**，demo+工作区权威源双写（0006 反向漂移纪律）。终值冻结仍待 G-B100 多轮子集标注后复冻（阈值表总纪律不变）。
3. **D-T05-3 T04b 受保护基线漏重算**：T05 提交前 lint 抓出 check_protected FAIL=tests/test_simlib.py 基线 `86fb83f4` vs 实际 `b150558f`——根因 T04b 为隔离反题豁免合法改动了 test_simlib.py（commit stat 载 `4 +-`）但随批未重算 protected 哈希行。处置=补单行 sha256 重算（0013 课二最小插入纪律），非 T05 引入=T04b 遗留，借 T05 lint 闭环。
3a. **D-T06-1 T01b 断言影响面漏项（accept_dashboard 钉值）**：T06 终态回归 round1 检查 23 FAIL——accept_dashboard.py 检查 2 看板行钉值 `<td>5</td><td>5</td>`（sessions/messages）未随 T01b 助手落库同步（messages 5→10），T00 盘点清单第 13 项误判为"无钉值断言"。处置=单行 messages 列 5→10（sessions 列不变，严格化同步，授权=proposal 断言影响面盘点），独立复跑 6/6 PASS。T01b 遗留，借 T06 回归抓出闭环。
3b. **D-T06-2 T04/T05 网络白名单漏登记**：T06 终态回归 round1 检查 9（无网络出站）FAIL——gen_multiturn_cases.py + run_multiturn_eval.py 的 127.0.0.1 自起自停回放出站点未登记 check_network.py ALLOWLIST_FILES。处置=按 0007 判定式（同类先例 run_eval.py ∧ 只增不减 ∧ 可一行回滚 ∧ RETURN 申报）登记两脚本+头注同步，check_network.py 属 protected 模式随批重算 sha256 `de3fbbed`；登记≠豁免语义变更。T04/T05 遗留，借 T06 回归抓出闭环。
4. **D-T00-1 计数边界漂移**：spec/tasks/指令对四处写"gate 25 项"——起草于 2026-11-19（当时 gate=25），现行 gate=31（总装 accept_final 入列）。处置=按事实集合执行（gate 31⊃25 只增不减=更严口径），不改指令对原文（计划会话产物），交审计定性。
5. **D-T00-2 既有基线文本位漂移修复**：demo README"现 14 篇"漂移于磁盘真值 15 篇（签收 commit 落第 15 篇后未跑 gate）。处置=计数一行 14→15（0012 课二，非本切片引入）。
6. **D-T00-3 既有时间戳 flake**：tests/factory/test_factory_roi.py 入库跨真实秒边界 median 0.5 vs 0.0；净态单测复跑 13 passed=时序竞态非回归，不修如实登记（A M2 Minor-3 同族）。
7. **D-T03-1 spec 包内注入面不一致**：proposal 写注入点="已 resolved 的 RAG/task 答复生成段"，design §3 只列 _rag_segment。处置=按 proposal+立项验收口径执行 RAG 段（model_generate history 加参）+task/兜底段（gateway.reply 增可选 history=None 经 _model_call messages= 通路；reply 非护栏 3 保护面），交审计定性。
8. **D-T04-1/2 题集扩展字段与隔离反题 final**：扩展字段 expected_rule_status/expected_entity/session_b_id/reference_answers/no_repeat_spec；隔离反题 final 选 RAG 型问句（B 会话意图关键词题触发模板默认首实体渲染=桩行为非泄漏，如实登记）。
9. **D-env-1/2/3 环境伪影**：WorkBuddy 沙箱 shim safe-delete 批量守卫拦截 pytest fixture rmtree（D-env-1）+PATH python3=3.13.12 与 wheelhouse 3.15.2 解释器漂移（D-env-2，设 PYTHON=.venv/bin/python 对齐）+宿主 shim 环境渗透 accept_final 全链路假红（D-env-3，证伪探针 accept_a5 干净环境 8/8 PASS）。处置=T00 基线及全部取证统一经 /tmp/b14_clean_run.sh（env -i 干净环境）+解释器对齐，伪影日志留 /tmp 不作取证。
10. **拍板登记（T02 轮粒度）**：「一轮」=一问一答对（user 行开启新轮，其后 assistant 属同轮；连续 user 各自成新轮）；窗口按轮取最近 max_turns 轮、超预算整轮从最旧丢弃、最新轮自身超预算→空窗口（预算红线优先）；turn_seq=会话内轮序号截断不重编号；预算字符口径=窗口内全部 text 长度和。已写入 window.py 头注+test_window.py 断言钉死。

## 四、断言影响面执行记录（0013 课二）

- messages 落库后计数断言族逐处严格化（按"行为变化"扫不按字面）：scripts/accept_skeleton.py 检查 2b n_msgs 2→4、检查 5 看板 messages 5→10；tests/pen_test_tenant.py 看板 messages 1→2；tests/test_multiturn.py 审计期望 refund 4 行。
- scripts/control_plane_manifest.txt：本批（b14-audit-fix）补登记 base/dialogue/window.py，终态 sha256=6660fcf020b8111cf00a95109aeccf15b39c7598eccbe6ed1234c066692b64c9，check_control_plane PASS（登记行覆盖，93 行清单）；apps/service/routers/chat.py 等原 B-S14 批次已随任务重算；判定链 judge.py/router.py 零 diff（护栏 3）。（原「+base/dialogue/window.py …随任务重算」表述不实——T03 新增 window.py 未入控制面清单，AUDIT Important-2 指出后本批如实补登。）
- scripts/protected_baseline.txt：+tests/test_window.py、+tests/test_multiturn.py、+tests/test_multiturn_wiring.py 登记；T04b test_simlib.py 哈希 T05 补重算（D-T05-3）。
- tests/contract/base_schema.py：JUDGED_CONDITIONAL_FIELDS 增 context_turns（契约 §6 加字段合规）。
- 阈值表 #16 行：demo+工作区权威源双写 provisional 首值（0006 反向漂移纪律）；key 恢复补跑后双写回填真模型轨 33.33%（3/9，n=9 实体题；总 n=15）。
- 时钟注入 grep 维持：业务代码零新增 datetime.now；runner 仅报告时间戳。

## 五、铁律自查（七护栏逐条）

- **护栏 1 预算**：窗口按轮整轮丢弃、超预算空窗口，test_window 钉死 ✓
- **护栏 2 硬隔离**：同 session 过滤、跨会话取回=0，test_window 反题+题集隔离反题 ✓
- **护栏 3 判定零触碰**：route/judge/safety 签名语义零 diff（结构断言 getsource 钉死），安全层 escalation/block 逐位一致 e2e，记忆只参与已 resolved 后答复生成 ✓
- **护栏 4 无隐藏状态**：窗口纯函数同输入同输出（确定性重放测试）✓
- **护栏 5 可重放**：题集 generator rule_replay 回放×2 逐轮一致、时间戳不入产物 ✓
- **护栏 6 不冒充**：#16 双轨首值均登记实测（机制轨 15/15 + 真模型轨 33.33% 3/9，挂起期不填估计值、key 恢复补跑后如实回填，失败即记 failed=6 不粉饰）；文档只写"短期多轮 L1"不写"长期记忆能力"；usage【厂商自报】✓
- **护栏 7 审计不变量**：四结局全落但审计步序恰 3/4 行不变（messages 业务库非审计）✓
- 合成标注全覆盖（题集 synthetic=1+报告 synthetic_notice）｜key 只走环境变量（值未打印/未落盘/未入 git；补跑从 keychain 带 account 条目直取入 env）｜黄金集/私藏未入仓（golden_deny 0 命中）｜检查未削弱（只增不减，所有严格化带授权链）｜无编造（真模型轨命中率含 failed=6 如实回填、挂起期不填估计值/机制轨实体判据标 n/a 不冒充）｜规则替身标注维持。

## 六、停止，交审计

审计派发=**用户亲自**（审计指令-b-s14-multiturn.md，主会话不代派——口径已登记）。审计重点建议：①停止条件①触发+解除定性复核（首次 401 key 失效 vs 402 余额不足无静默兜底；key 恢复后补跑解除挂起、keychain 双条目误读根因如实登记）；②#16 首值口径（机制轨判据分轨 + 真模型轨 33.33% 3/9 实测回填，含 failed=6 不粉饰 vs 铁律 9）；③护栏 3 判定链零 diff 亲证（git diff m4f1-signoff..HEAD -- judge.py router.py）；④T04b protected 漏重算缺陷定性；⑤计数断言影响面对账（4 处严格化）。

---

## 七、b14-audit-fix 修复记录（2026-11-24，AUDIT 三条 Important 定向修复）

> 授权链=`docs/process/CHANGE-PLAN-B14-AUDIT-FIX-v1.md`（已批准起草）+ 修复指令 `handoffs/修复指令-b14-audit-fix-v1.md`；审计基线=`specs/b-s14-multiturn/AUDIT.md`（FAIL：Critical=0/Important=3/Minor=2）。范围仅 T1–T5，Minor-1/2 与建议区 6 条不修、RETURN §五保持原样。本记录数字全部本会话亲跑亲写，不采信上文旧数字。

### 三条修复与 commit

| 修复 | commit | 内容 | 零触碰核对 |
|---|---|---|---|
| F-1（Important-1） | `616c874` | window.py 输出段对用户/assistant 历史 text 调 mask_pii（手机号 13812345678→***）；预算 total/while 两处仍按原文长度（更保守，不重算窗口）；新增 3 测（window 脱敏/订单号负样本/gateway messages 无原文） | judge.py=9111ec…/router.py=8aad27…/gateway.py=13b62b… 三文件哈希逐字对拍基线 unchanged；当前轮 prompt 未改 |
| F-2（Important-2） | `334b523` | control_plane_manifest.txt 补登记 window.py 终态 sha256=6660fcf0…64c9（93 行）；RETURN §四第 53 行不实表述改为如实补登声明；check_control_plane PASS | check_control_plane.py 零改动；gate 用例 10 计数不漂移；base v1.4.0 零 bump |
| F-3（Important-3） | `b52dc81`（demo）+ `d474c5e`（工作区权威源回写） | 契约 §6 escalation_reason 段末逐字追加 context_turns 条件字段（仅 trace judged 主 span detail：mode=model+resolved+窗口非空+answer_source=model；审计 judged 行不带）；双写 git diff --no-index 零差异；新增 tests/contract/test_context_turns_contract.py 两条一致性断言 | base_schema.JUDGED_CONDITIONAL_FIELDS 不拆（shasum=0c50c633 基线）、契约既有 12 例形状零改动（行数 96 不变） |
| T4 回归锚点 | `380667d` | 全量回归证据锚点（空 commit，无代码改动） | 受保护清单按 0013「随任务重算」在 T1/T2/T3 各任务内完成，保证每笔 commit 前 lint 双绿 |

### T1 先红→后绿证据

- **先红**（干净环境，`pytest tests/test_window.py::test_history_phone_pii_masked_in_window_output tests/test_window.py::test_non_pii_order_id_not_masked tests/test_multiturn_wiring.py::test_history_pii_not_in_model_messages -q`）→ **2 failed, 1 passed**：
  - `test_history_phone_pii_masked_in_window_output` FAILED（窗口输出含 13812345678 原文）；
  - `test_history_pii_not_in_model_messages` FAILED（`assert '13812345678' not in '[{"role": "system", ...}, {"role": "user", "content": "我的手机号 13812345678, ...'`，原文确已进入模型 messages——证明「原文进模型请求」而非「答案已脱敏」，AUDIT Important-1 复现成立）；
  - 负样本 `test_non_pii_order_id_not_masked` 绿（订单号 SO-1-001 本就非 PII，防误伤守卫）。
- **后绿**：只改 window.py 输出段 + 顶部 import，预算两处不动 → `pytest tests/test_window.py tests/test_multiturn_wiring.py -q` = **27 passed**（15+12，含 3 条新增）。

### T4 全量回归数字（亲跑）

- **pytest 全量**：`env -i … .venv/bin/python -m pytest tests/ -q` → **1004 passed / 0 failed / 0 skip / rc=0**（/tmp/b14_fix_pytest_clean.log，497.59s）。999 基线 + T1 三条 + T3 两条=1004，增量对账一致。
- **gate**：`ACCEPT_FINAL_INNER=1 NO_PROXY='*' PYTHON=… bash scripts/gate.sh`（干净环境）→ **rc=0，用例 1..30 全 PASS**（/tmp/b14_fix_gate30_clean.log）；用例 9 无网络出站/10 控制面哈希/12 检查防削弱/25 doc numbers 均 PASS。第 31 项 `accept_final` 是自递归全量闭包，本轮**未独立复跑**（AUDIT §〇 口径，历史证据 T06 两轮 gate 31×2）；脚本汇总打印「31 项用例」为固有措辞，不冒充本轮亲跑 31 项。
- **run_eval**：`.venv/bin/python scripts/run_eval.py` → **66/66 PASS**（/tmp/b14_fix_run_eval_clean.log），生成物 data/eval/.last_regression_state.json 已 `git checkout --` 复原。
- **受保护清单**：`check_protected.py` PASS，**127 条目**（原 126 + 新增 test_context_turns_contract.py 1 条，只增不减；覆盖校验无漏登）。重算分布=T1 改 test_window/test_multiturn_wiring 两行哈希、T2 改 manifest 自身哈希行、T3 新增契约测试条目。
- **控制面清单**：`check_control_plane.py` PASS，**93 行**（原 92 + window.py 1 行，登记行覆盖）。
- **专项四项**：窗口跨会话隔离=0（test_window 反题）/ 四结局全落（test_multiturn 6/6）/ 安全层反题逐字一致（test_multiturn_wiring）/ context_turns 条件字段仅 mode=model+resolved+窗口非空且审计行不带（两个 e2e 单独复跑各 1 passed）。
- **零触碰三文件哈希逐字对拍**：judge.py=9111ec9983c2…/router.py=8aad27bbb830…/gateway.py=13b62b2a3efe…（与 T1 前基线一致）；阈值表=2e692856… 未改；gate 计数 30 不变；契约 12 例零改动；golden/ 私藏区零写入。
- **环境伪影如实登记（D-env 纪律，均未改期望/未删断言/未放宽阈值）**：①首轮 pytest 误与 run_eval 并发 → sqlite `readonly database`/`disk I/O error` 1 error，净态串行复跑 1004 全绿；②首轮 gate 未隔离宿主 shim（`CODEBUDDY_SAFE_DELETE_ENABLED=1` 注入）→ safe-delete 批量守卫拦 pytest fixture rmtree，干净环境（env -i + ENABLED=0）复跑 rc=0；③专项 e2e 连续起 mock 遇 8001 瞬时占用，单独复跑各 1 passed。三者均先定位后复跑，非代码缺陷。

### 工作树与绝对路径清单

- demo 仓库：`git status --short` 无输出（净态）；顶层工作区仓库：无输出（净态）；端口 8000/8001/8002 `lsof` 无输出。
- **修改**：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/base/dialogue/window.py；/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/scripts/control_plane_manifest.txt；/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/scripts/protected_baseline.txt（重算）；/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/docs/plan/横切技术契约-v0.1.md；/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/docs/plan/横切技术契约-v0.1.md；/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/b-s14-multiturn/RETURN.md。
- **新增断言**：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/tests/test_window.py（2 条）；/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/tests/test_multiturn_wiring.py（1 条）；/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/tests/contract/test_context_turns_contract.py（2 条）。
- **零 diff 核验**：demo/apps/service/judge.py、demo/base/dialogue/router.py、demo/base/gateway/gateway.py、demo/docs/plan/阈值基线表-v0.1.md。
- **停止**：全部完成 → 停止，交审计（用户亲自派发 `handoffs/审计指令-b14-audit-fix-v1.md`）。本批不打 tag、不写 SIGNOFF。
