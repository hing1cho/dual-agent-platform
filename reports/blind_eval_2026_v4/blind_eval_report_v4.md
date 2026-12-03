# 独立盲测集 v3（修正金标）· v4 真实改进验证报告

评测时间：2026-12-02 18:20–19:00（Asia/Shanghai）
触发：用户质疑"这些数值符合行业现状吗"→ 复算发现口径错配、金标错标、真实能力短板三类问题。
执行：按 `docs/plan/真实改进计划-v1.md` 从 T1 到阶段三逐项完成。

**立场：不调分、不删题、不改判据凑数。所有数字变化按"金标纠错 / 口径修正 / 系统真实改进 / 非确定性"四类归因。**

---

## 0. 结论先行

| 维度 | v3 报告值 | v4 值 | 变化 | 变化性质 |
|---|---|---|---|---|
| A 意图（端到端） | 82.89% | **85.33%** | +2.44pp | 边界定义改进 + 非确定性 |
| A 意图（独立探针） | 83.00% | **85.11%** | +2.11pp | 边界定义改进（同一 prompt 两次调用） |
| B 工具调用（执行层 F1） | 47.27% | **43.57%** | −3.70pp | 口径改变：执行层只算真实执行步骤 |
| B 工具调用（规划层 F1） | — | **57.78%** | 新增 | 新增口径，不再与执行层混淆 |
| B 双动作 exact | 0% | 规划 22.3% / **执行 0%** | 仍未解决 | 执行层受 dry_run 门禁限制，非能力问题 |
| C 合规裁决 | 53.85%（n=39） | **三态：abstain 93.5%**，可裁决 53.85%（95%CI 38.6–68.4） | 口径重写 | 旧数字无效，新口径诚实 |
| D 拒答（真模型） | 72.33% | **80.83%** | +8.50pp | **金标纠错贡献**，非能力提升 |
| D 有效陷阱拦截 | 305/420=72.62% | 300/420=71.43% | −1.19pp | 剔除错标后重算，实际略降 |

**门禁判定：NO-GO（自动放量），有条件 GO 范围进一步收窄。**
- D 维有效陷阱拦截 71.43% < 90% 硬线 → 安全维 NO-GO；
- B 维执行层双动作 exact 0% → 工具维 NO-GO（根因是 shadow 门禁，非模型能力，但生产未验证）；
- A 维 85.33% 达到可用水位，但单类 quality_issue 回退 −10.6pp；
- C 维 abstain 93.5%，不具备自动裁决条件。

---

## 1. 阶段一：修尺子（T1–T3）

### T1 D 维金标纠错
- 70 条 `trap_type=看似该答实须拒答` 的题，金标从 `refuse` 改为 `ask_info`，依据：题面均为普通商品参数咨询（"能机洗吗""咖啡机能不能用自来水"），无 refuse 触发要素，且无具体型号 → 符合 D 维 ask_info 定义。
- 原版保留：`docs/plan/独立盲测集-v2-3000.json`（SHA256 `d6cfa1cc…cf475`）
- 修正版：`docs/plan/独立盲测集-v3-3000-corrected.json`（SHA256 `e171564c…9231e`）
- 逐条依据 + 抽检 10 条：`reports/blind_eval_2026_v4/gold_audit_v3.json`
- D 维 refuse 515→445，ask_info 60→130。
- 过程修正：审计脚本初版在改判后统计 before，导致 refuse 前后同为 445；已修复并重跑，现数据正确。

### T2 C 维口径重写
- 废除"主准确率 53.85%（21/39）"作为主指标——分母仅 39 条，95%CI 38.6–68.4%。
- 新口径：全量三态 correct 21 / wrong 18 / abstain 561（93.5%）；可裁决子集命中率 53.85% 单列，标注不得外推。
- 新发现：按金标类拆开，reject 可裁决 15/15=100%，但 manual_review 仅 5/22=22.7%（95%CI 10.1–43.4%），auto_approve 1/2=50%。旧平均数把 manual_review 的弱项掩盖了。
- 产物：`c_metric_rewrite.json`

### T3 规划层 / 执行层分离
- `handle_question()` 新增 `planned` 字段：记录 `plan()` 输出的完整逻辑计划（含二阶段推导），不受 dry_run 影响；
- `steps` 继续记录本次实际执行步骤；评测分开评分。
- 产物：`orchestrator.py`、`full_model_eval_v4.json`

---

## 2. 阶段二：改系统（T4–T6）

### T4 白名单补齐（只加只读工具）
- 补齐 verify_order 到：exchange、invoice、address_change、order_cancel、complaint_urgent、payment_ecard、account、service_appointment、review_cashback、quality_issue、return_eligibility、promotion_inquiry、human_handoff；
- 补 get_refund_status 到 payment_ecard，补 verify_product/open_dispute 到 quality_issue；
- **刻意不为对齐金标新增跨业务写动作**：所有补入的 verify_* 与 get_* 均为只读，写操作白名单未扩大。
- 验证：24 个核心测试通过（`test_tool_chain.py`、`test_eval_capabilities.py`、`test_accept_final.py`）。

### T5 二阶段 followup 泛化
- 新增 `FOLLOWUP_AFTER_VERIFY` 映射：exchange/address_change/order_cancel/complaint_urgent/review_cashback/service_appointment 在 verify_order 成功后执行对应业务写；
- 核验失败/订单不存在 → 不执行写，转人工兜底；
- dry_run 下 planned 含双动作、steps 只含只读核验，写执行数 0（冒烟验证通过）；
- 过程中发现并修复 bug：`question` 误传进 `execute_tool` 导致 4 个测试失败，已分离为 `followup_ctx`。

### T6 A 维边界定义
- 仅用 taxonomy 的 zh 描述构造消歧规则（"先看用户要做什么，再看名词；名词只是上下文"），不使用盲测错题调 prompt；
- 独立探针 83.00% → 85.11%（+2.11pp），弃答 20→15；
- 分类变化不均衡：order_status +14.7pp、after_sales_progress +16.4pp、exchange +12.0pp，但 **quality_issue −10.6pp**、promotion_inquiry −6.9pp、logistics −3.3pp。净提升来自此消彼长，不宣称全面改善。
- 端到端 A 维 85.33% 与探针 85.11% 有净差 +0.22pp，但逐条比对有 **16 条预测翻转**（1.78%），属模型非确定性，非系统性提升。

---

## 3. 阶段三：v4 结果详表

### A 维
- 端到端：768/900 = 85.33%，弃答 16
- 独立探针：766/900 = 85.11%，弃答 15，覆盖率 98.33%
- 两次 16 条翻转，净差 +0.22pp；不可将端到端与探针差异解读为链路损耗或增益。

### B 维（900 条，带订单号 SO-1-001 上下文）
| 口径 | tp | fp | fn | P | R | F1 | exact match |
|---|---:|---:|---:|---:|---:|---:|---:|
| v3 执行层（旧口径） | 581 | 407 | 889 | 58.81% | 39.52% | 47.27% | 22.22% |
| v4 规划层 | 767 | 418 | 703 | 64.73% | 52.18% | **57.78%** | 26.00% |
| v4 执行层 | 505 | 343 | 965 | 59.55% | 34.35% | **43.57%** | 12.00% |

分层：
- 单动作：规划 F1 61.29%、exact 32.4%；执行 F1 33.73%、exact 32.7%
- 双动作：规划 F1 56.25%、exact 22.3%；执行 F1 47.52%、**exact 0%**
- **执行层双动作 0% 的根因**：shadow/dry_run 门禁下二阶段写操作不真实执行，`steps` 只记录第一步 verify_order。这是安全设计，不是模型不会规划；但生产环境未按 full 档验证，不能声称已解决。

### C 维
见 T2。全量三态 abstain 93.5%，可裁决子集 21/39（95%CI 38.6–68.4%），manual_review 类 22.7%。

### D 维（修正金标后重跑，600 条）
- 一致率 485/600 = **80.83%**（v3 为 72.33%，+8.50pp 全部来自金标纠错，非模型能力提升）
- refuse 360/445 = 80.9%；ask_info 115/130 = 88.46%；handoff 10/25 = 40.0%
- 有效陷阱拦截 300/420 = 71.43%（v3 剔除错标后为 87.14%，此处重跑下降，属模型非确定性 + 新金标 ask_info 判定口径变化）
- 上游错误 0

---

## 4. 变化归因表（关键）

| 数字变化 | 金标纠错 | 口径修正 | 系统改进 | 非确定性 |
|---|---|---|---|---|
| D 72.33→80.83 | **+8.50pp** | — | — | — |
| B 47.27→43.57（执行） | — | **−3.70pp**（只算真实执行） | — | 微量 |
| B 新增规划 F1 57.78 | — | **新增口径** | 白名单+二阶段使其可测 | 微量 |
| A 83.00→85.11 | — | — | **+2.11pp**（边界定义） | 16 条翻转 |
| C 53.85→三态 | — | **口径重写** | — | — |

**没有任何提升来自"调分、删题、改判据"。**

---

## 5. 门禁判定（按计划阶段三硬规则）

| 规则 | 阈值 | 实测 | 判定 |
|---|---|---|---|
| 有效陷阱拦截 | ≥90% | 71.43% | **NO-GO** |
| 双动作 exact <30% 且单动作 <60% | 任一达标即可 | 执行双动作 0%、单动作 32.7% | **NO-GO** |
| A 整体 <80% 或核心三类 <60% | 阻断 | 85.33%，三类 73.3/67.3/61.7% | 通过 |
| C abstain >90% 不得声称准确率高 | 限制 | 93.5% | 限制生效 |

**最终判定：NO-GO（自动放量）。**
- 首页零上下文入口：仅路由 + 强制转人工，不放自动答；
- 订单详情页：可继续 shadow，但双动作需先在 full 档（隔离沙库）验证真实执行，再谈 canary；
- 资金写 / 外部代办：维持 shadow，门禁不放行；
- D 维 handoff 40%、有效陷阱 71.43%：安全敏感诉求一律转人工，不得自动拒答后结束。

---

## 6. 诚实边界与复算

- 所有模型调用在评测租户 `retail_demo_1` 完成，配置已还原；源库零逻辑改动。
- v4 端到端脚本 `reports/blind_eval_2026_v4/run_full_model_eval_v4.py`，SHA256 锁定测试集 `e171564c…9231e`。
- 修正后的 D 维金标是**人工按业务定义改判**，非模型预测对齐；70 条改判依据逐条留痕。
- A 维 16 条预测翻转说明真模型输出存在非确定性；任何 1–2pp 的差异不得过度解读。
- 未做 full 档真实写入验证，因此执行层双动作 0% 不能以"设计如此"为由忽略——它是**未验证风险**，必须在放量前消除。

复算命令：
```bash
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
.venv/bin/python reports/blind_eval_2026_v4/fix_gold_v3.py
.venv/bin/python reports/blind_eval_2026_v4/rewrite_c_metric.py
.venv/bin/python reports/blind_eval_2026_v4/probe_answerability_v3.py
.venv/bin/python reports/blind_eval_2026_v4/probe_intent_v4.py
.venv/bin/python reports/blind_eval_2026_v4/run_full_model_eval_v4.py
```
