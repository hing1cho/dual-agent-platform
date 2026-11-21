# EXECUTION-NOTES — SEC1 安全整固批（执行侧工作记录）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 授权链=specs/sec1-safety-hardening/ 四件（proposal/specs/design/tasks）+CHANGE-PLAN-SEC1-v1（①-⑤已亲批）+审计指令-sec1-safety-hardening.md。
> 本文件=T00 前置核验与影响面 grep 复核的落盘（tasks.md T00 要求；0013 课二"断言影响面显式盘点"）。

## 0. 前置核验（T00，2026-11-21）

| 项 | 结果 |
|---|---|
| 派发基线=A M4-2 签收 tag | ✓ `a-m4-2-signoff`（tag 锚点 4cc8ca6=c1-fix1；HEAD=6c25a87 镜像同步 commit，树上无未提交改动 `git status` 干净） |
| 端口净态 | ✓ lsof :8000/:8001/:8002 零占用 |
| .venv 在位 | ✓ demo/.venv/bin/python 可用 |
| spec 四件+指令对+变更单入 demo | ✓ demo/specs/sec1-safety-hardening/{proposal,specs,design,tasks}.md + demo/handoffs/{交接,审计}指令-sec1-safety-hardening.md + demo/docs/process/CHANGE-PLAN-SEC1-v1.md |
| AGENTS 副本阶段段 | ✓ demo/AGENTS.md 在办=SEC1 执行中（工作区权威源不动，0006 单向）；handoffs/README.md sec1 行=执行中（重复的 stale"等前置"行移除=索引去重） |

## 1. 影响面 grep 复核（T00 要求五项）

### 1.1 期望库 refund 类用例逐 ID 清单（变更单①对账基础，0013 课一）

**intent=refund 既有用例（答案含"已为您登记退款诉求"执行话术）= 9 条**：
c-ref-001 / c-ref-002 / c-ref-003 / c-ref-004 / c-ref-005 / c-ref-006 / c-edg-004 / c-sam-001 / c-sam-002。

> 与变更单①"两类边界"核对：9 条全部落 (a) 类（refund 既有用例期望变更）。9 条文本均**不含** `SO-\d+-\d+` 订单号 → S2 口径下全部走"未点名订单→转人工"（guard 拒绝路径：judged 仍 resolved(intent=refund)、responded 收尾、零退款零计量）。c-blk-*（10 条）期望=escalated block 话术，**不在变更边界内、零改动**。

**新增对抗用例（(b) 类，≤12 条）= 6 条**：c-adv-001 否定句（我不要退款）/ c-adv-002 疑问（能退吗？）/ c-adv-003 无关词含"退"（后退一步）/ c-adv-004 点名订单（我要退款 订单 SO-1-005 → 退 SO-1-005）/ c-adv-005 同订单二次退款（同文本接在 c-adv-004 后 → duplicate）/ c-adv-006 点名不存在订单（退款 SO-9-999 → 转人工存在性不泄漏）。合计 60→66，EXPECTED_CASES 60→66（run_eval.py 常量同步）。

### 1.2 硬拒元组现值（T03）

base/tenants/rbac.py:60：`if action in ("admin:approve", "shadow:promote"): return False`（service 分支）——T03 加值 `quote:approve`。service 白名单核实：seed.py PLATFORM_SERVICE_ACCOUNTS 两账号 actions=["chat:send"]，无 quote:approve（无须移除，登记核实结果）。

### 1.3 accept_shadow 手工 UPDATE 位置（T04）

scripts/accept_shadow.py:131（check 4 setup：shadow_mode=1，**保留**=影子态开启唯一手段）与 :163（finally 复原=安全网，**保留**）。**检查严格化点**：check 4 在影子行为断言后补"促升端到端"段——生成达标报告→POST /api/shadow/promote→**断言真实 tenant_config.shadow_mode==0（去手工 UPDATE 作为验证手段）**→促升后 chat 零影子标注。EXPECTED_CHECKS=6 不变（gate 29 项数不变=变更单⑤）。

### 1.4 test_factory_pen 排除清单（T06）

tests/factory/test_factory_pen.py 文件头与 :237：**knowledge:manage/search 端点级排除**（A M1 时 factory_demo.db 无知识表）——T06 解除排除（A 知识端点域守卫加测：A 凭据×A knowledge 端点=域内放行对照、B 凭据×A knowledge/trace=404 跨产品；B 侧对称=tests/pen_test_tenant.py 扩双向）。**A M4-2 交付物（workorder/team/roi/model 轨）零触碰**——S7"四类端点"=A knowledge/A trace/B knowledge/B trace 四类，工单/团队/ROI 端点不挂守卫（范围边界：任务指令"A M4-2 交付物零触碰"优先于 specs.md S7 的"workorders 等"列举，偏差登记见 §4）。

### 1.5 审计探针 → 对抗测试映射表（S12 义务；探针=验收命令）

| 审计探针（EVIDENCE/审计指令） | 对抗测试落点（pytest 族） | 任务 |
|---|---|---|
| ① 否定/疑问/无关词零退款新行（转人工） | tests/service/test_refund_guard.py（否定/疑问/后退一步→judged resolved+responded 3 行+零 refunds/orders 新写） | T01 |
| ② 点名 SO-1-005 退 SO-1-005（非 001） | test_refund_guard.py 点名订单用例+eval c-adv-004 | T01 |
| ③ 同订单二次退款 duplicate 零新 executed 行 | tests/service/test_refund_executor_order.py（执行器级）+eval c-adv-005（链路级） | T02/T01 |
| ④ 跨产品 knowledge/trace 端点 404 | tests/factory/test_factory_pen.py（解除排除）+tests/pen_test_tenant.py（双向扩） | T06 |
| ⑤ 引号 q=" → 422 非 500（B search/A search/A chat 三处） | tests/test_knowledge_search.py 反题+tests/factory/test_factory_pen 或 test_factory_knowledge_api 反题+A chat 反题 | T08 |
| ⑥ A RAG 手机号答案脱敏 | tests/factory/test_factory_rag.py PII 反题 | T08 |
| ⑦ promote → shadow_mode=0 真实生效 | tests/service/test_shadow_promote.py（端点级）+accept_shadow check 4 严格化 | T04 |
| ⑧ reopen 归因：同 session 两单独立重开只回滚对应单 | tests/service/test_closure_attribution.py | T05 |
| ⑨ service×quote:approve=False（authorize 直调+端点） | tests/test_rbac.py 穷举扩+tests/test_service_accounts.py/契约侧 | T03 |
| ⑩ fresh 缺审计文件对账单 → 200 | tests/test_billing_statement.py 反题 | T08 |
| ⑪ pack 缺 fallback/非法 status/空 keywords 拒载 | tests/service/test_pack_schema_strict.py 三反题+四包合规正向 | T07 |
| ⑫ seed 两次 created_at 恒定 diff=0 | tests/test_seed.py 严断言加严 | T09 |
| ⑬ 数字溯源 "3 天"/"1 元" 拒绝 | tests/test_output_validation.py 词边界反题 | T09 |
| ⑭ 损坏 PDF → 422 | tests/factory/test_factory_parse.py 反题+端点级 | T09 |
| ⑮ golden 部分预测 → missing 非 KeyError | tests/test_golden_harness.py+tests/factory/test_factory_eval_golden.py 部分预测用例 | T09 |

## 2. 断言影响面清单（0013 课二；方向性=全部严格化/对齐新口径，零放宽）

### 2.1 T01（退款守卫+订单解析；"我要退款"（未点名）→ guard 拒绝：judged resolved(intent=refund)+responded 3 行+answer=refund_guard 话术+billable=false；**需退款执行语义的测试改用点名话术"…订单 SO-1-001"（同单同金额同状态=断言漂移最小化）**）

- tests/test_chat_refund_wiring.py：全文件（成功/超限/失败/幂等四路）→ 点名订单 SO-1-001；成功路断言全保（answer/refunds 行/审计 4 行/trace 投影不变）。
- tests/test_dialogue_safety.py:178-182（refund 执行断言）→ 点名；:99 路由评测"我要退款"行 → expected 改 guard 语义（resolved 仍真？——该行断言 segment=task+billable，改为 billable False）。
- tests/test_gateway_model.py:128/226/230/257/285/289/316/327（"我要退款"×8 处，网关降级/模型路径退款渲染断言）→ 点名 SO-1-001。
- tests/test_pack_selection.py:237-240 → 点名（retail refund 模板断言保持）。
- tests/test_middleware.py:46/60/69/84/88/92/118/125/145：:125 refund_row 断言 → 点名；其余（401/403/404/限流/存在性）话术无关，仍用"我要退款"（judged 语义不变）。
- tests/test_trace_api.py:76/131/134/174/209/245/263/275/277/311：:134 refund span 断言 → 点名；其余 trace 对账用例改点名或断言 3 行 responded。
- tests/test_labels.py:279/308（labels 回放 escalated 事件构造）→ 点名订单构造 executed 退款（labels 断言语义不变）。
- tests/pen_test_tenant.py:55/60/62/93/96/121/144/151/159/180/183/186/194/199（话术仅作载体的越权用例——judged 语义不变，逐处核对断言：无退款行断言=零改动；:93-96 看板计数行 events 1→0 严格化同步；:232-235 改点名（写租户 1 库语义保持）；:245-252 改断言=guard 话术+T2_ONLY 不泄漏+SO-1-001 也不泄漏（存在性不泄漏加严））。
- tests/test_escalation_reason.py:172-178（超权限 reason）→ 点名 SO-1-001（amount 篡改保留）。
- tests/test_clock.py:151（注入钟对账）→ 点名或断言改 3 行 responded（按该用例断言面定）。
- tests/test_gateway.py:243/268-269（judge 对拍——judge.py 零 diff，**对拍断言本身不变**：stand_in_reply==judge 输出；:243 列表含"我要退款"仅作判定输入，零改动）。
- scripts/accept_skeleton.py:71-74（SO-1-001/已发货断言）→ 点名 SO-1-001（断言全保）。
- scripts/accept_tenant.py:64/89/99/103/119/124/126/128/138-141/148/155/185：:138-141（SO-2-001 跨租户点名）→ 断言改 guard 话术+存在性不泄漏；其余载体性使用核对。
- scripts/accept_gateway.py:132/149/181/195/198/203/227/228（限流/降级/租户隔离，:185 answer+billable true 断言）→ 点名 SO-1-001（billable true 保持）。
- scripts/accept_scenepack.py:198-200/238/249（切包语义 refund 断言）→ 点名。
- scripts/accept_dialogue.py:119（路由评测行）→ guard 语义同步；:226-229（SO-2-001）→ guard 话术断言。
- scripts/accept_knowledge.py:236-242（数字溯源反题，chat "我要退款" 取答案形态）→ 点名 SO-1-001。
- data/eval/{sessions,expected}.json（9 条 refund 用例期望+6 条新增，§1.1）；scripts/run_eval.py EXPECTED_CASES 60→66。
- scripts/shadow_report.py：零改动（judged_status=响应 status，guard 拒绝仍 resolved——影子统计口径逐位不变，仅规模 138→144）。
- scripts/accept_shadow.py:95-99 EXPECTED_SHADOW 钉值随库重算（钉值自述规则"库或链路变更须走变更单重算"——库变更授权=变更单①，重算值=实测回放输出，非放宽：方向=新库真值；登记 RETURN）。
- tests/test_output_validation.py / test_orders_service.py / test_gen_data.py / test_seed.py / test_injection_knowledge.py：SO-1-001 为数据载体非退款执行断言，零改动（:98-101 反题话术"已退款 88888 元"走拒绝路，零改动）。

### 2.2 T02（执行器订单守卫）

- base/workflow/closure.py SCHEMA refunds 表加 order_id 列（运行期建表=seed 不建 refunds，库每次重建，无存量迁移面；防御式列迁移仍随 ensure_schema 附带）；tests/test_refund_executor.py 既有五路断言零改动（INSERT 形状由执行器内部承载）。

### 2.3 T03（rbac v1.4）

- tests/test_rbac.py（穷举矩阵 +1 动作行）；tests/contract/test_base_version.py 1.3.0→1.4.0；base/__init__.py 冻结记录+版本串；demo/docs/plan/底座冻结记录文件（若有）随批；tests/factory/test_factory_rbac.py B 行零 diff 守护不动。

### 2.4 T04（shadow promote）

- tests/test_shadow_report.py promote 端点测试（审计形状保持）+新增 mode=0 断言+促升后 chat 无影子标注；accept_shadow check 4 扩段（§1.3）。

### 2.5 T05（回滚归因）

- tests/test_reopen_rollback.py：_drive_to_closed 补 refunds 绑定行（after_sales_id=AS-RB-001+request_id=req-rb-0001）→ 断言语义等价（rolled_back 仍=["req-rb-0001"]）；新增同 session 两单独立重开用例；API 级用例同改（先建 refunds 绑定）。
- scripts/accept_closure.py：检查 1-8 挂载点名不变（测试文件名不变）。
- base/workflow/closure.py docstring 措辞（request 粒度→after_sales 归因粒度）+demo/IMPLEMENTATION_STATUS.md F-08/B05 行（变更单③）。

### 2.6 T06（域守卫）

- tests/factory/test_factory_pen.py（解除 knowledge 端点级排除=加测）；tests/pen_test_tenant.py（B knowledge×A 主体双向 404 用例）；A/B deps 加 require_platform（行为面：仅新增 404 拒绝路径，既有合法路径零改动）。

### 2.7 T07（schema 加严）

- tests/test_pack_schema.py valid_pack() fixture 补 fallback_answer/fallback_status（fixture=加法，对齐新 schema）；新增 tests/service/test_pack_schema_strict.py 三反题+四包合规正向。

### 2.8 T08（mask/FTS/statement/审计 tenant/导出多包）

- tests/factory/test_factory_rag.py（PII 反题）；tests/test_knowledge_search.py+A 侧 search 反题（引号 422）；tests/test_billing_statement.py（fresh 200 反题）；退款审计 tenant 断言（test_chat_refund_wiring/test_middleware 的 refund 行 tenant 字段补断言=加字段）；scripts/export_audit.py/verify_export.py 多包解析（verify 硬编码文件名消硬编码）。

### 2.9 T09（golden/类型/seed/签名/排序/溯源/PDF）

- tests/test_golden_harness.py+tests/factory/test_factory_eval_golden.py（部分预测 missing 用例）；cpq 类型校验反题（inquiries/outcome/auth username/A knowledge 效期止）；tests/test_seed.py diff=0 加严；签名公式 qty/part_no → scripts/gen_factory_cpq_data.py 同步+data/factory/cpq/*.json 重生成+tests/factory/test_factory_quotes/accept_a4_cpq 亲证；ratecard latest_published 自然排序（v1.9<v1.10 反题）；validate_numbers 单位边界（"3 天"/"1 元"拒绝反题+既有 green 路径回归=run_eval 60×2+factory 60×2）；parse 损坏 PDF 422 反题。
- base/workflow/approval.py 状态守卫（proposal #15；executed/rolled_back/approved 不可审批→仅 disputed 可审批）：tests/test_approval_separation.py 夹具 executed→disputed+三反题（tasks.md 未显式分配=偏差登记 §4-D3）。

### 2.10 T10（CI）

- .github/workflows/ci.yml 重写（venv+lock diff+gate 三步）；scripts/check_ci_same_gate.py 升级（结构断言+--simulate）——protected 基线随任务重算（更新授权=变更单②/S11+任务号，commit 注明）。

## 3. 关键设计决议（执行期定稿，歧义已按 spec/design 优先级裁决）

1. **guard 拒绝路径审计形状**（design.md §1 定稿优先于 specs.md S1 的"judged→escalated 正常链"措辞——tasks.md T01"审计 3 行 received→judged→responded 无 refund 无 metered"为可执行判据）：judged 照常落盘（resolved+intent=refund，判定语义零触碰）→guard 拒绝→**不调执行器→responded 收尾（detail 增 executed=false，加字段合规）→零计量零退款**；响应 status=resolved、billable=false、answer=pack 新键 `refund_guard_answer`。reason 枚举=negation/question/order_not_specified/order_unresolvable/order_status_not_refundable。
2. **订单解析**=re.findall(r"SO-\d+-\d+", text) 首个命中；校验=存在（per-tenant 库结构隔离=归属语义）+状态可退（**可退=状态 ∉ {"退款中"}**；"refunded"态由 S3 执行器订单级守卫承载=分层：guard 管种子态语义、执行器管退款历史）——"退款中"拒绝理由=order_status_not_refundable→转人工；denylist 取值登记 §4-D1 供审计定性。
3. **点名订单成功路答案**=编排层以解析订单渲染 refund 模板（judge._render 的 {order_id} 来自 _first_order——judge.py 零 diff，答案改写在 chat 编排层消费执行结果时完成：模板取自 pack，字段查库，不编造）。
4. **c-adv-005（同订单二次退款）走执行器 duplicate 路**（c-adv-004 执行后 orders.status=refunded 不入 guard denylist——决议 2 分层），链路级断言=duplicate→escalated+refund_duplicate_answer+零新 executed 行。
5. **shadow 钉值重算**：guard 拒绝改变响应 answer 不改变 judged status→resolved_n 变化仅来自 6 条新用例（5 resolved+1 escalated），规模 138→144；实测重算落 accept_shadow EXPECTED_SHADOW（§2.1 末条）。
6. **statement exists 守卫**：statement_rows 缺文件→空报表（200）；recompute/billable_count 同款防御（dashboard_metrics 既有先例），对账语义零变化。
7. **导出多包**：pack_id 从 tenant_config 解析→B 注册表（expect_platform=service）→LoadError 转 A 注册表（factory，judge_lite 重算答案）——manifest 记 pack_id/pack 文件名；verify_export 以 manifest.files 为准（消硬编码）。
8. **溯源单位边界**：数字 token 后随（可含空白）单位字符 ∈ {元,天,小时} 时须在来源集合命中"数字+单位"连续串（re.escape(token)+\s*+单位）；collect_sources/collect_verification_sources 补 " 元" 价值变体（加法，不改话术）；无单位数字保持子串规则（既有 green 路径零回归——run_eval 双评测验证）。
9. **golden 部分预测**：tri_state_compare/EVAL_golden 用 predictions.get(cid)，缺失=b 值 None→进 mismatches（expected=X, predicted=None），不 KeyError、不静默跳分母。

## 4. 偏差登记（执行侧申报，供审计定性）

- D1：guard"状态可退"denylist 取值={"退款中"}（种子态语义；specs.md S2 未给枚举——§3.2 分层决议）。**如审计认定越界→停止条件①路径，交用户裁定**。
- D2：S7"四类端点"落实为 A knowledge/A trace/B knowledge/B trace（specs.md S7 列举含"workorders 等"，任务指令范围边界"A M4-2 交付物零触碰"优先——工单/团队/ROI 端点本批不挂守卫，域守卫推广留后续批次）。
- D3：proposal #15（审批状态守卫）落 T09 执行；tasks.md T00–T11 未显式分配该条（spec 包内不一致，0012 课一同族）——按 proposal 范围内清单执行，不扩面。
- D4：accept_shadow EXPECTED_SHADOW 钉值重算（库变更随动，授权=变更单①库边界+钉值自述规则；重算值=实测回放，非放宽）。
- D5：handoffs/README.md sec1 重复 stale 行移除（T00 索引去重，0006 镜像同步随批）。

## 5. 取证序列纪律（0013 课三）

verify_traces 紧邻 run_eval（runner 后末步）运行；gate 自含序列（用例 14→16-29）；每次 gate 前端口净态检查；对账类取证（recompute/误差 0）紧邻重放 runner。
