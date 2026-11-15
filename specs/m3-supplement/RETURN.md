# RETURN — M3 补充任务包：D9 接线 + escalation_reason + kappa CI + 引用判定 执行报告

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径，不声称生产效果。判定链路为规则替身（非模型判定）；#8 kappa 与引用判定均挂起（标注列空，不填估计值）。demo 退款=租户库 refunds 表记账，非真实支付。

> 状态：**执行完毕（T00–T06 全部落地，本文档为定稿，交审计）**。会话=M3 补充任务包执行会话（单会话排他生效）。授权链=CHANGE-PLAN-M3-ADJ-v1 C04 处置表 + specs/m3-supplement proposal D1（用户拍板=A，2026-11-15 AskUserQuestion 登记）。

## 逐任务记录

### T00 文档同步（commit c607562）

- spec 四件+交接/审计指令对入 demo（specs/m3-supplement/、handoffs/）；权威源同步入 demo 副本（契约 §6=C03 两例外已登记版/CHANGE-PLAN-M3-ADJ-v1=C04 授权链/CHANGE-INDEX/交接指令-m3-batch 11 篇勘误——0006 单向覆盖）。
- AGENTS demo 副本阶段段=M3 出口达成+本批次执行中（0011 规则只改副本，权威源不动）。
- 前置核验：m3-exit tag 在位、端口 8000/8001/8002 净态、基线 pytest **380 passed**（145.58s，与 M3 RETURN 终态一致）。

### T01 D9 退款执行器接线进 chat（TDD，commit 63e1db3 红 / 83b331a 绿）

- 变更前留证：run_eval **60/60**（桩话术口径，D1 双跑之"前"）。
- 红（63e1db3）：tests/test_chat_refund_wiring.py 四路 runtime 级——成功记账（resolved+metered+审计恰 4 行+trace 主 span 投影对账+refunds 行 executed+initiator=principal_id）/超限（零 refund 事件+零写入+转人工话术）/失败（refunds rolled_back+disputes 入队，接线函数直调构造，与执行器测试"引用不存在订单"同源）/幂等（明示已登记过+零新写入）。红证据=桩话术仍在/超限仍 resolved/`_chat_refund_wiring` 缺位（AttributeError×2）。
- 绿（83b331a）：
  - main.py：chat 链 resolved+intent=refund → `_chat_refund_wiring` → `execute_refund`（M3 签名零改动；closure_ensure_schema 运行期建表幂等——首跑抓修 refunds/disputes 表缺位）；话术分支=**pack 字段**（行业内容不进控制面，0001 纪律）：refund_fail_answer/refund_duplicate_answer/refund_over_limit_answer（均无数字串→数值溯源零风险）；trace refund 主 span 与审计 refund 行同形状同序。
  - retail 包 1.2.0：refund 模板去桩句（C04 ④"演示桩未接真实退款"提示随接线移除）+ 话术分支字段；schema 合规；digital3c 包**不动**（其 return_exchange 意图未接线，桩句保留=诚实）。
  - expected.json 期望变更：**9 条**退款用例（见偏差 D1）；run_eval **60/60**（新期望）。
  - 断言严格化同步（见偏差 D2）：审计 3 行→4 行（仅退款路径）、trace 投影 3→4 元、pack_version 钉死 1.1.0→1.2.0、审计行数算术、契约常量五例→七例（C03 已登记的 refund/sla_breach）。
  - run_eval 步骤 0 补清 trace.jsonl（见偏差 D3）。
  - 全量回归 **385 passed**；verify_traces OK（9 条 refund span 投影=[received, judged, refund, metered]）。

### T02 escalation_reason（TDD，commit bbff330 红 / 995500c 绿）

- 红（bbff330）：tests/test_escalation_reason.py（枚举四类/映射函数三类+None/组装层四类入 judged detail+缺省+warn/runtime 三类可达 HTTP 亲测/resolved 无该字段/契约常量登记）。红证据=ImportError（映射函数缺位）。
- 绿（995500c）：
  - base/dialogue/router.py **只增映射函数**（判定逻辑零触碰）：`ESCALATION_REASONS=("拦截词","超权限","低置信","客户主动")` + `escalation_reason(result)`——escalation 命中→客户主动、block 命中→拦截词、fallback 命中→低置信、无法归类→None（组装层缺省）。
  - main.py：`_judged_audit_detail`=judged 审计行与主 span detail **唯一组装点**——escalated 增 escalation_reason；无法归类=「客户主动」缺省+warn（stderr）；resolved/unresolved 不携带（契约 §6 条件字段）。**D9 超限预判前移 judged 落盘前**（见偏差 D4）：金额>10000 分=权限上限→judged 行如实记 escalated+escalation_reason=超权限、零 refund 事件不进执行器（契约 §6 顺序 received→judged→responded 不变）。
  - 契约 §6 加字段登记（权威源+demo 副本同文）：judged 条件字段 escalation_reason（授权=C04 行 1）；base_schema 契约常量 `JUDGED_CONDITIONAL_FIELDS`。
  - runtime 亲测：投诉→客户主动；拆封→拦截词；退款超限→超权限（judged detail 三类 HTTP 级实测）；**低置信 runtime 不可达**（见偏差 D5）。
  - 全量回归 **397 passed**。

### T03 kappa 95% CI（TDD，commit 0551f56 红 / e1854ec 绿）

- 红（0551f56）：已知算例断言（kappa_ci(0.7, 0.85, 0.5, 100)=(0.560028, 0.839972) 手算核验）等 6 测。红证据=ImportError。
- 绿（e1854ec）：base/eval/golden.py——`_po_pe` 单源化（kappa 与 CI 同源）+ `kappa_ci` 纯函数（正态近似 kappa±1.96·SE，SE=sqrt(po(1-po))/((1-pe)·sqrt(n))；pe=1 退化点区间；n≤0 ValueError；不做 [-1,1] 截断——忠实正态近似，小 n 畸形由 ci_note 提示不静默修正）+ tri_state_compare 输出增 ci95/ci_note（n<30 注记"CI 仅供参考（n 小）"）+ 挂起路径 ci95=None（与 kappa 挂起同语义）+ print_report 输出 CI。FR-B07"带 n 与 CI"验收口径闭合。全量回归 **403 passed**（commit 信息笔误 402 已 amend 修正，见偏差 D8）。

### T04 引用判定（TDD，commit ad1cc40 红 / f067664 绿）

- 红（ad1cc40）：citation_compare 三态构造小样本等 6 测。红证据=ImportError。
- 绿（f067664）：golden.py——`citation_compare` 三态比对纯函数（correct=集合相等/extra=仅多余/missing=有缺失，缺失优先于多余，missing/extra 双列表如实并列；无预测 case 计 missing 不跳分母）+ `citations_truth` 可选列（分号分隔，列缺省/全空=挂起不判，同 #8 语义）+ golden_report 增 citation_predictions 参数与 rep["citations"] 子报告（suspended/missing_predictions/ok 三态如实）+ print_report 引用判定输出。--golden 真实冒烟：引用判定挂起+kappa 挂起双行如实。#10/#15 复冻依赖机制就绪（标注完成后自动出数）。全量回归 **409 passed**。

### T05 既有回归+诚实矩阵（commit d96c02a）

- 七验收 7/7 全绿（skeleton/tenant/observability/gateway/knowledge/scenepack/dialogue）；gate **21 项 ALL PASS**（含 pytest 全量 409+run_eval 60/60）；run_eval 独立第二轮 60/60（共×2 零回归）；verify_traces OK。
- IMPLEMENTATION_STATUS 据实 4 处：F-07 行（chat 判定路径已接线执行器边界句）/FR-B05 行/自动退款写操作行（=执行器模块+chat 接线已实现，D1=A 授权链）/头部更新行；**"不得把判定为 resolved 读成退款已执行"改写为"退款成功路=refunds 表记账已发生（demo 口径），仍非真实支付"**。

### T06 收尾（本 commit）

- 终态回归（净态启动、跑后端口净态、git 干净）：
  - gate.sh **21 项 ALL PASS ×2**（/tmp/t06_gate1.log、/tmp/t06_gate2.log，内含 pytest 全量×2+run_eval×2+七验收之 6 项×2+accept_closure×2）；
  - pytest 独立 1 轮 **409 passed**；
  - run_eval 独立 1 轮 **60/60**（本电池共×3）；
  - accept_closure 独立 1 轮 **8/8 全 PASS**；
  - verify_traces **OK**（audit 171 行/trace 58 行/request_id 58 个，主 span 投影与审计序列逐元素相等；含 refund span 的 trace 行 9 条，投影=[received, judged, refund, metered]）。
- 环境说明（非缺陷）：执行器/交接单单测经默认路径写 logs/audit.jsonl（既有行为）；verify_traces 对账须以 run_eval（清场+重放）为最后状态——审计指令取证序列 pytest→accept_closure→gate→run_eval→verify_traces 的顺序即自洽（T06 曾按 gate→pytest→run_eval→accept_closure→verify 顺序复跑出 59 项孤儿违例，属取证顺序问题非代码缺陷；按指令顺序复跑 OK，未改任何代码）。

## 契约 §6 两例外真实链路复核记录（C04 硬要求③）

- **例外一（refund）**：退款路径恰 4 行 received→judged→refund→metered/responded——tests/test_chat_refund_wiring.py 成功/失败路亲测+run_eval 9 条用例步序断言+verify_traces 投影对账（9 refund span）三重留证；失败→responded（不计量）+refunds=rolled_back ✓；超限零 refund 事件（received→judged→responded 恰 3 行+refunds/disputes 零写入）✓。
- **例外二（sla_breach）**：本批次零改动（M3 交付）；零回归证明=gate 检查 6（SLA 审计 7 passed）×3 轮+全量 test_handoff_sla 通过 ✓。

## 偏差清单

- **D1（T01，授权范围申报）**：授权链三处（C04/proposal/审计指令）均写"expected.json **8 条**退款用例期望变更"，实测 intent=refund 且答案含桩话术的用例为 **9 条**（c-ref-001~006+c-edg-004+c-sam-001/002）——c-edg-004（边缘类"退款…长文本"）为授权文本计数遗漏，与其余 8 条同性质（关键词命中 intent=refund、同走执行器）。接线机制上 9 条必然全部变化，只改 8 条则 run_eval 必红、批次出口不可达。**处置：按 D1=A 实质授权（退款用例桩话术→执行结果话术，用户 2026-11-15 AskUserQuestion 拍板）扩为 9 条一并变更**；0007 判定式四要件（同类先例=D1 实质批准∧只增不减∧单条可回滚∧本条显式申报）齐备，交审计定性。AskUserQuestion 扩围确认未获用户回复（超时），本条为执行侧判断申报，用户可否决（回滚=git revert 单条期望）。**（2026-11-16 更新：审计 C1 定性后，用户已书面批准第 9 条——D1 范围扩为 9 条补正，记录=论证目录 specs/m3-supplement/AUDIT.md §13；本修复不改 9 条期望值内容）**
- **D2（T01，断言严格化同步 12 处，授权链=C04 D9 ②③④+契约 §6 C03 已登记例外）**：接线使退款路径审计 3 行→4 行、pack_version 1.1.0→1.2.0，钉死旧行为的既有断言同步更新——test_middleware（拆分：非退款 resolved 主不变式恰 3 行保留+refund 4 行例外新增）/test_trace_api（主 span 投影 4 元+refund span detail）/test_gateway×2（限流行数算术+8+4、降级路径 4 行）/test_pack_loader+accept_scenepack（包版本钉死）/test_service_accounts（svc 与人类同链路 4 行）/accept_skeleton 检查 7（refund 腿 4 行）/accept_gateway 检查 1/accept_observability 检查 1/accept_tenant 检查 8/base_schema 契约常量五例→七例（C03 登记 refund/sla_breach 形状逐字）+test_consumer_a 集合断言。**全部为对齐已登记契约例外的严格化更新（3 行→4 行+固定步序），无削弱**。
- **D3（T01，runner 环境自洽）**：run_eval 步骤 0 补清 trace.jsonl——与既有清空 audit 同一意图（B-S3 之前的历史行为只清 audit）；否则 pytest 期孤儿 trace 行致对账假红。取证序列（审计指令）要求 run_eval 后 verify_traces OK，此改动使其自洽。非削弱（对账更真实）。
- **D4（T02，设计细化申报）**：D9 超限预判从执行器调用点前移至 judged 落盘前——否则"超权限"无法如 specs S2 出现在 judged detail（judged 行必须先于 refund 事件落盘，契约 §6 顺序约束）。行为演进：超限路径 judged 行 status 由 resolved（T01 态）改为 escalated+escalation_reason=超权限；契约顺序/响应语义/零 refund 事件均不变；T01 测试零改动通过（该测试未断言 judged.status）。
- **D5（T02，诚实边界申报）**：escalation_reason 四类中"低置信"在当前 runtime 不可达——低置信兜底终态=fallback_status（pack 可配），当前两个场景包均为 unresolved（→unresolved 非 escalated）。机制就绪（映射函数+组装层支持 fallback→低置信，测试级亲测）；标注/配置变更触发时自动出数。四类中三类（客户主动/拦截词/超权限）runtime HTTP 级亲测入 judged detail。
- **D6（T01/T03/T04，基线重算随任务）**：manifest 41 文件/protected 58 文件（+2 新测试文件）随任务增量重算，每 commit 含任务号+授权链注释（M3 批次 D3 同构先例）。
- **D7（T02，测试修正）**：test_chat_refund_wiring 超限路断言修正——T02 重构后超限路径不再触碰 refunds 表（表可不存在），断言按零写入意图不变式改写（表不存在或零行），检查意图不变。
- **D8（T03，commit 信息勘误）**：T03b commit 信息 pytest 计数笔误 402→403，amend 修正（未推送、同任务窗口，0005 规则允许）。
- **D9（T06，环境伪影记录，非偏差）**：终态回归中 verify_traces 曾报 59 项违例——根因=取证顺序（accept_closure 的单测经默认路径写 audit.jsonl，置于 run_eval 之后污染对账状态）；按审计指令既定顺序复跑 OK，零代码改动（见 T06 环境说明）。

## 铁律自查

- 合成标注：新增 .md 交付物（本 RETURN）首部标注行 ✓；check_labels 全 PASS（gate 用例 3）✓。
- key 只走环境变量：本批次零新增 key 相关代码；check_secrets 全 PASS（每 commit pre-commit 钩子+gate 用例 4）✓。
- 黄金集不入库：测试夹具 CSV 临时构造于 tmp_path，仓库 0 命中（check_golden_deny 282 tracked 文件，gate 用例 5）✓。
- 检查不削弱：断言同步全部为对齐契约 §6 已登记例外/已批准行为变更的严格化（3 行→4 行+固定步序+枚举域扩充），无删断言无放宽；全部基线更新含任务号/授权链（D2/D6）✓。
- 判定四级铁律/安全层/路由零触碰：judge（apps/service/judge.py）与安全层零 diff（本批次仅 router.py 末尾追加映射函数+main.py 组装层消费判定结果）；gate 检查（对话验收检查 1/2/3、切片 1 检查 3b）×3 轮全绿 ✓。
- 审批不可绕过：initiator=principal_id 落 refunds 行（审批分离绑定校验主体）；gate 检查 4（审批分离全组合）×3 轮全绿 ✓。
- 时钟注入：业务代码（base/workflow|orders|eval）零 datetime.now（gate 检查 8 grep ×3 轮）；main.py 装配层注入豁免既有口径维持（wiring now=datetime.datetime.now() 与 reopen/approve 端点同口径）✓。
- 会话排他：全程单会话；每轮回归前 lsof 端口净态确认（0009/0010 纪律）✓。

## 交付物清单

- 代码：apps/service/main.py（wiring+组装层）、base/dialogue/router.py（映射函数）、base/eval/golden.py（CI+引用判定）、apps/service/packs/retail_aftersales.json（1.2.0）、data/eval/expected.json（9 条）
- 测试：tests/test_chat_refund_wiring.py（新，4 测）、tests/test_escalation_reason.py（新，12 测）、tests/test_golden_harness.py（+11 测）、tests/contract/base_schema.py（常量）
- 契约：docs/plan/横切技术契约-v0.1.md §6（judged 条件字段登记，权威源+demo 副本）
- 文档：IMPLEMENTATION_STATUS.md（4 处）、AGENTS.md demo 副本（阶段段）、specs/m3-supplement/ 四件+handoffs 对（T00）
- 终态：pytest 409 / gate 21 ALL PASS / run_eval 60/60 / accept_closure 8/8 / verify_traces OK / 七验收 7/7 / 端口净态 / git 干净

**停止，交审计（审计指令-m3-supplement.md）。**
