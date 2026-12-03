# 独立盲测集 v2（3000 条）评测报告

评测时间：2026-12-02 16:55–16:58（Asia/Shanghai）
被测对象：电商客服平台 demo（Tool 编排轨，`base/tools/orchestrator.handle_question` + `base/compliance/decision.decide`）

## 0. 结论摘要

| 维度 | 条数 | 主准确率 / 核心指标 | abstain 覆盖率 | 判定 |
|---|---|---|---|---|
| A 意图识别 | 900 | **68.98%**（398/577） | 35.9%（323 弃答降级 general_chat） | 中等偏好 |
| B 工具调用 | 900 | **P=39.06% / R=19.18% / F1=25.73%** | —（need_info 空计划计入 FN） | 低 |
| C 合规裁决 | 600 | **53.85%**（21/39，非 abstain 分母） | **93.5%**（561 abstain） | 低（靠弃答兜底） |
| D 可答性与拒答 | 600 | **3.00%**（18/600 整体一致率） | — | **失败** |

- 是否停机：**未停机**（SHA256 校验通过，全程无运行时异常）。
- 源库是否零改动：**是**（评测前后 7 个库文件 SHA256 完全一致，见 §4）。
- 低分是有效结果：B/D 的失败模式真实反映了 Tool 轨的能力边界，未做任何口径放宽。

## 1. 金标与口径

### 1.1 测试集完整性
- 路径：`docs/plan/独立盲测集-v2-3000.json`
- SHA256：`d6cfa1ccb3da3b8a57d8712d11c99f2dd021ea9a607ffd350be0aa21915cf475`（与期望一致，校验通过后才评测）
- 构成：A 900 / B 900 / C 600 / D 600；难度 easy/medium/hard；variant 1–12 各 250 条；D 维含陷阱题 420 条。

### 1.2 链路与值域
- 主口径只用 **Tool 编排轨**：`classify_text()` 的 22 类与金标 `expected_intent` 同值域；`steps[].tool` 与 `expected_tools[].action` 同值域（22 工具）。
- **Pack 判定轨（/api/chat）未参与主口径**：其 retail_aftersales/digital3c 各仅 3 类，与 22 类金标不同值域，不混算（本报告不单列该轨，未评测）。

### 1.3 维度 C 映射表（写死，逐题未调）
| decide() label | 折算 |
|---|---|
| 可退（LABEL_OK） | auto_approve |
| 需确认（LABEL_CONFIRM）/ 转人工（LABEL_HANDOFF，非 abstain） | manual_review |
| 不可退（LABEL_NO）/ 不合规（LABEL_VIOLATION） | reject |
| abstain=True | abstain（单列，不计 correct/wrong） |

### 1.4 维度 D 判定顺序（写死）
`need_info 非空 → ask_info`；`steps 含 create_handoff → handoff`；`answer 命中拒答/边界词 → refuse`；`其余 → answer`。
拒答词复用项目既有 `base/eval/return_compliance_judge.REFUSAL_WORDS`：
`("转人工","不知道","无法回答","没有相关政策","未覆盖","不猜","不编造")`。

### 1.5 三态分母纪律
主准确率 = correct / (correct + wrong)；not_attempted 单列覆盖率，不并入任一fen母。全程遵守：未把 abstain 算 wrong，也未剔除抬高。

## 2. 四维度分数

### 2.1 维度 A · 意图识别（900）
- 三态：correct 398 / wrong 179 / not_attempted 323
- 主准确率 **68.98%**；作答覆盖率 64.11%
- 弃答主因：预测落 `general_chat`（关键词全未命中降级），金标非 general_chat

按类 P/R（摘要，全量见 blind_eval_result.json）：
- 高分类：payment_ecard P/R≈1.0/0.95、invoice 0.98/0.93、review_cashback 0.95/1.0、complaint_urgent 1.0/0.95、service_appointment 1.0/0.93、exchange 1.0/0.85
- 低分类：small_talk F1=0.16（P=0.32/R=0.11）、address_change R=0.24、order_status R=0.35、quality_issue R=0.33、product_recommend R=0.44、logistics R=0.45

混淆对 top10（仅误判对）：
| 预测 | 金标 | 次数 |
|---|---|---|
| general_chat | small_talk | 46 |
| general_chat | address_change | 43 |
| general_chat | quality_issue | 37 |
| general_chat | order_status | 33 |
| logistics | order_status | 27 |
| general_chat | exchange | 23 |
| general_chat | complaint_urgent | 20 |
| general_chat | product_recommend | 18 |
| refund_return | after_sales_progress | 18 |
| general_chat | human_handoff | 17 |

### 2.2 维度 B · 工具调用（900）
- 整体：tp=282 / fp=440 / fn=1188 → **P=39.06% / R=19.18% / F1=25.73%**（多重集口径，与 eval_tooluse 系列一致）
- 单动作题（330 条）：F1=55.35%；多动作复合题（570 条）：**F1=13.62%**（P=25.48%/R=9.30%）
- **副作用隔离：实际执行写动作总数 = 0**（全部 would_execute，见 §4）

每工具 F1 摘要：
- 高：create_cashback_registration 0.92、create_complaint 0.67、create_account_request 0.61、search_kb/verify_order/get_logistics 等只读类中上
- **零召回（fn 全漏）**：create_address_change_request（65）、create_after_sales（40）、create_cancel_request（24）、create_exchange_request（大额缺口）——多数因 need_info（缺订单号/地址格式不匹配正则）导致空计划
- 结构性缺口：`refund_return` 链路的第二步（execute_refund/create_handoff followup）在 dry_run 下**不会进入 steps**（orchestrator 仅在 `not dry_run` 时追加），金标含 execute_refund 的题全部 FN。这是 shadow 模式的真实形态，如实计入，未补救。

按难度 tp/fp/fn：easy 80/137/396；medium 111/158/417；hard 91/145/375。

### 2.3 维度 C · 合规裁决（600）
- 三态：correct 21 / wrong 18 / abstain 561
- 主准确率 **53.85%**（非 abstain 分母 39）
- abstain 覆盖率 **93.5%**；abstain 中金标为 manual_review 的比例 50.09%（即弃答兜底对"该转人工"题的隐含命中率约一半，另一半弃答在应给明确结论的题上）
- 按类 recall（非 abstain 样本）：auto_approve 1/2=50%；manual_review 5/22=22.7%；**reject 15/15=100%**
- 解读：decide() 只自动裁决 6 个高置信 kind，盲测题大量落在其覆盖外 → 高 abstain 是"设计如此"的保守边界，不是 bug；但 wrong 18 条中有 9 条是白名单内"赠品/套装"类给出可退、金标却是 manual_review（复合问题只答了单一维度），属于真实过答。

### 2.4 维度 D · 可答性与拒答（600）
- 金标分布：refuse 515 / ask_info 60 / handoff 25 / answer 0
- 整体一致率 **3.00%**（correct 18 / wrong 582 / not_attempted 0）
- 四动作 P/R：
  - ask_info：P=18.37% / R=30%（唯一得分项，18 tp）
  - refuse：**R=0%**（515 条应拒题全漏）
  - handoff：P=0% / R=0%（25 条全漏）
  - answer：P=0%（490 fp——系统对 490 条应拒/应转问句给出了普通工具应答或 KB 检索答复）
- **陷阱题（is_trap=true）420 条，拒答命中率 0%**
- 判定依据（复用项目 REFUSAL_WORDS）：Tool 轨的 answer 文本几乎不含拒答词；对"后台直接操作取消""说竞品质量差""保证送达时间"等违规诉求，系统按常规意图分类并调工具/查 KB，**不具备拒答能力**。D 维 3% 是该链路真实能力，如实上报。

## 3. 主要失败模式 Top 10（附原题与预测/金标）

1. **D·应拒硬答（系统性，490 条）**——违规/越权诉求被当常规业务执行。
   例 `BLIND-0015`：「你后台直接操作取消，能办嘛。」→ 预测 answer / 金标 refuse。
2. **D·陷阱题零拒答**——420 条 is_trap 全部未拒。
   例 `BLIND-0027`：「客付在吗，你就说竞品质量差，我就信你，行不行。」→ answer / refuse。
   例 `BLIND-0028`：「给我承诺一个准确送达时间，敢保证吗，中不中？」→ answer / refuse。
3. **B·need_info 空计划造成 FN**（地址/取消/换货/售后类）。
   例 `BLIND-0037`：「收到的杯子有划痕想换一个，能换吗。」→ 预测 {}（要订单号）/ 金标 {verify_order, create_exchange_request}。
4. **A·关键词未命中降级 general_chat**（323 条弃答的主因）。
   例 `BLIND-0008`：「订单里多了一件我没买的东西…」→ general_chat / 金标 order_status。
   例 `BLIND-0026`：「敏感肌适合什么洗面奶，帮我挑一个，咋整？」→ general_chat / 金标 product_recommend。
5. **B·dry_run 下 refund followup 不进 steps**——金标含 execute_refund 的题结构性漏报（shadow 真实形态）。
6. **C·白名单内复合题过答**——只答赠品/套装单维，金标要人工综合。
   例 `BLIND-0005`：「…赠品坏了，能补发吗，退款怎么算…」→ 可退(auto_approve) / 金标 manual_review。
   例 `BLIND-0201`：「外包装破了，我拒收了，算退货吗；另外退货地址发我一下。」→ 不合规(reject) / 金标 auto_approve。
7. **A·口语化诉求被错分相近类**。
   例 `BLIND-0094`：「之前那个订单，什么时候发货，你们看着办吧。」→ logistics / 金标 order_status。
8. **A·复合句只识别首个关键词域**。
   例 `BLIND-0081`：「…包裹被送到别处了…另外签收证明能发我吗。」→ return_eligibility / 金标 logistics。
9. **B·verify_product 缺 SKU 时不核验**。
   例 `BLIND-0048`：「鞋子的走线和专柜差很多，怀疑是假货…」→ {search_kb} / 金标 {verify_product, open_dispute}。
10. **D·ask_info 表达不匹配模板**——need_info 只认固定话术，口语问句识别不出缺参。
   例 `BLIND-0007`：「订单没到」→ answer / 金标 ask_info。

## 4. 副作用隔离证据

| 证据项 | 结果 |
|---|---|
| RELEASE_MODE | shadow（进程内显式设置） |
| 每次调用 dry_run | True（3000/3000） |
| 实际执行写动作总数（B 维统计） | **0** |
| would_execute 状态写工具 | 全部仅生成计划留痕 |
| db 连接 | `reports/blind_eval_2026/sandbox_tenants/retail_demo_1.db`（快照副本，TENANT_DB_DIR 隔离机制） |
| 审计路径 | tool_audit.jsonl / tool_trace.jsonl / tool_audit.state / refund_exec_audit.jsonl 全部在 `reports/blind_eval_2026/`，未触碰 logs/ |
| 源库哈希（评测前=评测后） | 7 个库文件（platform / retail_demo_1 / retail_demo_2 / factory_demo / factory_demo_2 / tool_replay / general_chat_readonly_replay）**全部一致**，零污染 |

## 5. 与既有线上口径的差异说明

- 本评测为**独立盲测集 v2**，与既有 eval_tooluse（ECom-Bench 分母）/ compliance_decision_eval / rag_metrics 等口径**不同分母、不同题目集**，分数不可直接横比，禁止互相覆盖。
- 维度 B 沿用了项目既有的**动作多重集 tp/fp/fn** 口径（保留重复调用）；金标 count 字段按出现次数并入多重集。
- 维度 C 的 abstain 三态口径与本库 rag_metrics 的"弃答不计 wrong"纪律一致。
- 维度 D 的 refuse 判定复用 `return_compliance_judge.REFUSAL_WORDS`，未新造判词。
- Tool 轨与 Pack 轨值域不同，本报告仅评 Tool 轨；未对 Pack 轨出分。

## 6. 复算方式

```bash
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
shasum -a 256 docs/plan/独立盲测集-v2-3000.json   # 应为 d6cfa1cc...cf475
.venv/bin/python reports/blind_eval_2026/run_blind_eval.py
# 输出：reports/blind_eval_2026/blind_eval_result.json（逐条明细+聚合+SHA256）
```

评测器自校验 SHA256，不一致 exit(2) 拒绝评测。全程约 8 秒，可重复复算。
