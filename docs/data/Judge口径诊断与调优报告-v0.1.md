# Judge 口径诊断与调优报告 v0.1

日期：2026-12-01
对象：`reports/external_e2e_model_evaluation.json`（真模型端到端，360 条）
复判结果：`reports/external_e2e_llm_judge.json`
校准结果：`reports/judge_calibration_lenient.json`、`reports/judge_calibration_strict.json`

## 0. 一句话结论

**"judge 偏低"不是生成质量差，是规则裁判的口径错配。** `answer_relevancy` 当前算的是
`lexical_f1(答案, 问题)`，而三态判定算的是 `lexical_f1(答案, 参考答案)`；
两个式子量的不是一回事。短答案（金额 / pass-fail）与长题面几乎零字面重叠，
所以 relevancy 系统性趋近 0，但 360/360 的 correct 判定不受影响。

调优的正解不是调阈值，而是**换裁判口径**：把四维报告改用 LLM-as-judge，
保留 rule_proxy 作离线对照，并用负样本探针证明 judge 有区分度。

## 1. 根因拆解（三层）

### 1.1 口径层：两个 F1 比的对象不同

`base/eval/rag_metrics.py`：

```python
relevancy = lexical_f1(answer, question)          # rule_judge 第 99 行
f1 = lexical_f1(answer, case["reference_answer"]) # verdict_of 第 124 行
```

- RAGAS 的 `answer_relevancy` 语义是"答案是否切题"，本仓 rule_proxy 用
  **答案 vs 问题**的词级 F1 近似；
- 三态 correct/wrong 用的是**答案 vs 参考答案**的词级 F1，阈值 0.30。

所以"relevancy 0.04 但 correct 360/360"并不矛盾：前者说"答案里没有复述题面词"，
后者说"答案和真值对得上"。

### 1.2 分词层：短答案与长题面无共享 token

`_tokens()` 对中文按 1–3 字切、对英数按 `[a-z0-9]+` 切。实测 token 数：

| 侧 | 答案平均 token | 问题平均 token | 参考答案平均 token | F1(答,问) | F1(答,参考) |
|---|---:|---:|---:|---:|---:|
| 客服 R-UCIR200 | 7.4 | 11.7 | 5.4 | 0.0401 | 0.7447 |
| 工厂 R-SECOM160 | 4.0 | 40.9 | 4.0 | 0.0762 | 1.0000 |

典型样例：

- 问题：`订单 INV-UCIR-B1A7607F24 的成交金额合计是多少？`
  真值：`£464.82`，答案：`£464.82（合成演示数据）`
  → F1(答,问)=0.0，F1(答,参考)=0.667。答案已经正确，但题面里没有任何 `464.82`。
- 问题：`半导体制造批次 SEC-1328 的关键传感器读数为：X59=… X436=…`（40.9 token）
  真值/答案：`fail（异常，应进入复核）`
  → F1(答,问)=0.0435，F1(答,参考)=1.0。问题堆了整段传感器读数，答案只给结论。

### 1.3 结构层：召回率被长度差压死

客服 precision 均值 0.0419、recall 0.0404；工厂 precision 0.4375、recall 0.0417。
F1 是两者的调和平均，**只要一侧趋近 0，整体必然趋近 0**；这属于指标定义的结构性后果，
不是"检索没找到"或"模型没答出来"。

附带现象：客服 `faithfulness` rule_proxy 仅 0.6094，因为答案带"（合成演示数据）"
后缀，该后缀不在 KB 文本里；LLM judge 判 1.0（事实部分受支撑）。

## 2. 已做的调优

### 2.1 换裁判：LLM-as-judge 复判脚本

新增 `scripts/judge_e2e_llm.py`：

- 读取已有 360 条真模型结果，**不重新生成答案**；
- 按基报告记录的 doc_id / case 序号从同源派生 KB 重放上下文，不改租户库；
- 经网关调用 DeepSeek 官方 `openai/deepseek-chat` 做四维判分，标 `judge_type=llm_model`；
- 临时切评测租户到 model 模式，结束复原快照；key 仅走环境变量引用。

judge prompt 默认（strict，2026-12-01 已切换并全量重跑）：

> answer_relevancy 看"是否直接回答所问"；金额、状态、编号等短答案只要精确回答即 1.0，
> 不得因未复述题干扣分。额外硬约束：候选答案与参考答案在关键数值或结论状态不一致时，
> faithfulness 与 context_recall 必须为 0；答非所问或拒答时 answer_relevancy 必须为 0；
> 不得因答案简短默认全给 1。

`--prompt lenient` 可显式切回旧版（仅短答案不扣分），默认已是 strict。

### 2.2 全量复判结果

| 侧 | 维度 | rule_proxy | rule_proxy_v2 | llm_judge |
|---|---|---:|---:|---:|
| 客服 | faithfulness | 0.6094 | — | 1.0000 |
| 客服 | answer_relevancy | 0.0401 | 0.7447 | 1.0000 |
| 客服 | context_precision | 1.0000 | — | 1.0000 |
| 客服 | context_recall | 1.0000 | — | 1.0000 |
| 工厂 | faithfulness | 1.0000 | — | 1.0000 |
| 工厂 | answer_relevancy | 0.0762 | 1.0000 | 1.0000 |
| 工厂 | context_precision | 1.0000 | — | 1.0000 |
| 工厂 | context_recall | 1.0000 | — | 1.0000 |

`rule_proxy_v2` = `lexical_f1(答案, 参考答案)`，只是**答案正确性字面代理**，
不是 RAGAS relevancy；保留它是为了断网可复算的兜底对照。

按题型拆分的 relevancy（客服）：

| 题型 | 条数 | rule_proxy | llm_judge |
|---|---:|---:|---:|
| cancellation_invoice | 60 | 0.1315 | 1.0 |
| invoice_total | 70 | 0.0000 | 1.0 |
| unit_price | 70 | 0.0018 | 1.0 |

### 2.3 验证 judge 不是"无脑满分"

新增 `scripts/calibrate_judge.py`，构造 6 个负样本探针：

| 探针 | 期望 | 实测 |
|---|---|---|
| 正确短金额 | rel/faith/recall 高 | 1.0 / 1.0 / 1.0 ✓ |
| 错误金额但切题 | rel 高、faith/recall 低 | 1.0 / 0.0 / 0.0 ✓ |
| 答非所问 | rel 低 | 0.0 ✓ |
| 拒答 | rel 低 | 0.0 ✓ |
| 正确状态 | rel/faith/recall 高 | 1.0 / 1.0 / 1.0 ✓ |
| 错误状态但切题 | rel 高、faith/recall 低 | 1.0 / 0.0 / 0.0 ✓ |

宽松版与严格版 prompt 均 **6/6 通过**。全量 360 条四维全 1.0 是因为这些答案确实正确
且切题（与 verdict 360/360 一致），不是裁判失去区分度。严格版已写入
"事实不一致时 faithfulness/context_recall 必须为 0"，并已设为默认后全量重跑；
本报告的 `external_e2e_llm_judge.json` 即 strict 版产物，`judge_prompt` 字段可核验。

## 3. 怎么调：操作清单

1. **不要动三态判定**：`verdict_of` 继续用 `lexical_f1(答案, 真值) ≥ 0.30`；
   它已经给出 360/360 correct，且与 relevancy 口径独立。调阈值只会制造假象。
2. **报告层换裁判**：四维指标改用 `judge_type=llm_model` 的复判结果；
   rule_proxy 保留为离线对照列，并显式标注"词级近似，短答案场景失效"。
3. **judge prompt 固化**：默认已是 strict 版（短答案不扣分 + 事实不一致必扣分），
   由 6 个负样本验证有区分度并已全量重跑；每次改 prompt 必须重跑校准探针。
4. **离线兜底**：断网时用 `rule_proxy_v2 = F1(答案, 真值)`，
   但报告字段改名 `answer_correctness_proxy`，不要叫 `answer_relevancy`。
5. **长期方案**：接 bge-m3 embedding cosine 作语义代理，或直接接 RAGAS 官方
   `AnswerRelevancy` / `Faithfulness`，纳入 CI 作为回归门槛；本仓当前不引入新依赖。
6. **抽检纪律**：每 100 条 LLM judge 至少人工复核 5 条，重点看 rel=1.0 但
   faith<1.0 的分歧样本；分歧超过 10% 时暂停用 judge 数字做决策。

## 4. 边界

- judge prompt 是本仓校准版，不是 RAGAS 官方实现；本轮不引入 RAGAS 依赖。
- 复判只改四维分数，不改写基报告的 verdict / penalty / attribution。
- 上下文按同源 KB 重放，不是重新检索；测的是"给定已命中片段时 judge 怎么判"，
  不代表线上检索质量。
- 公开真实数据派生的 R- 集，不等于线上生产流量；judge 结论只对该分布成立。
- judge 调用临时切租户配置并复原；未改动任何生产代码，未部署上线。

## 5. 复算命令

```bash
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
export DEEPSEEK_API_KEY="$(cat data/tenants/deepseek_key.cred)"

# 全量 LLM judge 复判（约 5 分钟，360 次调用）
.venv/bin/python scripts/judge_e2e_llm.py --model-insecure-ssl \
  --out reports/external_e2e_llm_judge.json

# 校准探针（宽松/严格两版）
.venv/bin/python scripts/calibrate_judge.py --prompt lenient --model-insecure-ssl
.venv/bin/python scripts/calibrate_judge.py --prompt strict --model-insecure-ssl
```

密钥只从环境变量引用，不打印、不入库；`--model-insecure-ssl` 仅用于沙箱代理缺 CA 环境，
生产禁用。
