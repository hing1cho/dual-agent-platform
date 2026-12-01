# A 侧客服能力矩阵：三个公开数据集基线评测（v0.1）

## 1. 这份报告回答什么

把上一轮落地的三个客服公开数据集，各自接入 A 侧一个**能力维度**，用离线纯函数基线量化"起点在哪、缺口在哪"。三个维度口径隔离、分母独立，**不合并平均**——因为测的是不同能力，混进一个分母会污染数据。

| 维度 | 数据集 | 能力含义 | 基线方法 | 结果 |
|---|---|---|---|---|
| 意图识别 | Bitext 27K（26,872 条） | 能否把用户问法归到正确意图 | intent token 关键词规则分类器，零命中/并列则弃答 | attempted 准确率 **78.5%**，全量 28.85%（弃答率 63.3%） |
| 工具调用 | ECom-Bench（53 任务 / 115 动作） | 能否从用户目标推出应调用的工具动作集 | 固定触发词表预测动作**多重集**，对照 gold 算 P/R/F1（保留重复调用） | P **71.4%** / R **73.9%** / F1 **72.65%** |
| 答案可答性 | Mix-ECom（299 题） | 答案关键事实能否在数据源定位（检索可答性代理） | key_answer 数值/id/实词在 database_gt 的可定位率 | 可定位率 **48.66%**（适用 187 题），售中 100 题方法不适用已剔除 |

第四个维度是仓库里已有的**电商退换货合规裁决**（`r_compliance_splits.json`，186 题，四标签 + 条款依据），判据是五层规则 judge，与上面三个不同源、不可混算。

## 2. 三个维度逐个说明

### 2.1 意图识别（Bitext Customer Support 27K）

- **数据**：26,872 条英文客服训练样本，27 意图 / 11 类（ACCOUNT 5,986、ORDER 3,988、REFUND 2,992、INVOICE/CONTACT/PAYMENT 各约 2,000）；含口语、拼写错误、冒犯性语言变体标签。Bitext 自有授权条款（非标准开源，LICENSE 在库）。
- **方法**：把每个 intent 标签拆成词（如 `cancel_order` → cancel/order），加少量固定同义词，看问题 token 命中哪些意图；唯一最高命中才作答，零命中或并列一律 `not_attempted`（不猜）。
- **结果**：作答 9,877 题中 7,753 正确 → attempted 准确率 **78.5%**；但 16,995 题（63.3%）因关键词不足弃答。全量准确率 28.85%。
- **怎么读**：这个数字说明"纯关键词规则能覆盖约 1/3 意图识别，且作答后 4/5 正确"，但 2/3 场景它不敢答——这正是**意图识别需要语义模型/训练数据**的量化证据。分意图 recall 差异极大（`track_order` 56.9%、`set_up_shipping_address` 46.9%，而 `track_refund` 仅 0.5%），因为它们的标签词和问法重合度不同。
- **不是**：真模型意图分类准确率。这是规则基线，用来定位"哪里需要语义能力"。

### 2.2 工具调用（ECom-Bench, EMNLP 2025 Industry）

- **数据**：53 个真实电商客服多步任务 / **115 个 gold 动作**（AST 只读解析 `envs_story_tasks.py`，不执行源码）。8 类动作：`manage_ecard` 30、`manage_order` 27、`schedule_service` 17、`manage_urgent` 12、`manage_return` 10 等。Apache-2.0。
- **方法**：为中文 instruction 建固定触发词表（退货/换货/发票/加急/取消订单/预约安装/充值/返现 → 8 类动作），预测动作**多重集**与 gold 多重集算 P/R/F1。
- **结果**：TP 85 / FP 34 / FN 30 → P **71.4%** / R **73.9%** / F1 **72.65%**。
- **已修复的口径 bug**：初版用 `set` 去重，把同任务内重复调用（如取消两个订单→两次 `manage_order`）丢掉 14 个动作，gold 从 115 缩到 101，F1 虚高到 77.3%。现改多重集口径，重复调用保留并计入缺口（FN 16→30，F1 降到 72.65%）。基线每类动作至多预测一次，天然无法预测重复调用——这是量化的能力缺口。
- **怎么读**：精确略高于召回，规则倾向"少调工具"。论文里 GPT-4o 在该基准 pass^3 仅 10–20%，说明**真实多步工具任务比单轮问答难一个量级**；本基线的 72.65% F1 是"动作类型对齐"这一粗粒度，不等于任务完成成功率。
- **不是**：端到端任务成功率。动作口径是平台 API（jd/shop_id/order_id），与 RAG 问答判据不同，禁止混算。

### 2.3 答案可答性（Mix-ECom, arXiv 2509.23836）

- **数据**：299 题中文电商客服（售后 91 / 售中 100 / 物流 108），每题含用户画像、首轮问法、完整工具轨迹、key_answer、database_gt。CC BY 4.0。图片/视频（808MB）未下载，只用文本与数据库真值。
- **方法**：key_answer 里的数值、订单/商品 id、中文实词，能否在 database_gt 中定位——作为"检索可答性"代理。
- **结果**：299 题中 112 题 `database_gt` 为空（售中 100 题 + 物流 12 题），是真值在商品库而非 database_gt，**方法不适用，已从分母剔除，不报 0%**。适用 187 题中 91 题可定位 → **48.66%**（售后 42.86%、物流 54.17%）。售中 100 题另报"答案具体性"100%（key_answer 均给出具体商品推荐），这是描述指标，不与可定位率合并。
- **怎么读**：可定位率约一半，说明现有数据库真值只覆盖部分答案要点——缺的部分要走商品库检索或外部知识。`label` 字段售中/物流为 None，不是三态判定，未冒充 correct/wrong。
- **不是**：答案正确性。是"答案要点是否有数据源可依"的检索侧诊断。

## 3. 边界与纪律（面试时要讲清）

1. **前三维是离线基线（rule_proxy）**：零网络、不调用任何模型、不写生产库。分数是"规则基线可达性 / 检索可答性"诊断，**不是真模型准确率，更不是生产流量准确率**。
2. **合规维度已有真模型轨**：`scripts/eval_compliance_model.py` 用 DeepSeek + 法规 RAG 跑 186 题，`scripts/judge_compliance_llm.py` 做语义复判；五层词面判据 32.8% 与 LLM 复判 70.4% 并列报告、口径不同禁止混算。详见 `docs/data/合规model轨与四维度提升空间分析-v0.1.md`。
3. **分母隔离**：三个维度 case_id 分别用 `R-BTX-*` / `R-ECB-*` / `R-MXE-*`，与 S-/G- 及现有 R-UCIR/R-SECOM/R-CMP 各集隔离；`validate_denominator` 硬校验。
4. **不混算**：意图识别 / 工具调用 / 答案可答性 / 合规裁决是四个能力维度，分数不可平均成一个"客服准确率"。
5. **真模型不冒充**：合规 model 轨逐条记录 model 归属与 degraded 状态，`calls.jsonl` 可核；前三维仍为纯函数基线，二者不跨轨比较。
6. **公开派生**：数据集是公开来源派生的评测集，问题是数据集本身的表述，不是真实企业生产会话。

## 4. 复算命令

```bash
cd demo
python3 scripts/eval_service_capability_matrix.py --dataset bitext  --out reports/service_capability_bitext.json
python3 scripts/eval_service_capability_matrix.py --dataset ecomb   --out reports/service_capability_ecomb.json
python3 scripts/eval_service_capability_matrix.py --dataset mixecom --out reports/service_capability_mixecom.json

# 合规维度真模型轨（需 key 文件，默认 data/tenants/deepseek_key.cred）
.venv/bin/python scripts/eval_compliance_model.py  --out reports/compliance_splits_evaluation_model.json
.venv/bin/python scripts/judge_compliance_llm.py   --out reports/compliance_splits_llm_judge.json
```

原始数据 sha256 登记在各报告 `sha256` 字段；前三维脚本不改原始文件、不联网；合规 model 轨显式调真模型并复原网关配置。

## 5. 与求职展示的连接

这四个维度合起来，能回答面试官"你这个客服系统到底验证过什么能力"：

- **意图识别**：Bitext 27K 基线指出语义意图识别的缺口（63% 弃答）。
- **工具调用**：ECom-Bench 多步任务对齐 F1 72.65%（修掉重复动作被去重 bug 后的诚实值），并引用论文说明真实任务难度。
- **答案可答性**：Mix-ECom 指出答案要点的检索可依率 48.66%，暴露知识缺口。
- **合规裁决**：自建 186 题法规裁决集，真模型 + 法规 RAG 跑出 70.4% 语义复判准确率；并诊断出判据口径错配（词面 32.8% vs 语义 70.4%）与标注体系缺陷（"需确认/转人工"标签与法规明确规则矛盾）——这是最有说服力的评测深度证据。

诚实结论：这是**平台能力矩阵 + 公开数据基线诊断**，不是"客服准确率 100%"的表演。每个数字的口径、方法、边界都能复算、能讲清。
