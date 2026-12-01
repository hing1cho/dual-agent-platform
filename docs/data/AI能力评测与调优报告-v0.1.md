# AI+ 能力评测与调优报告 v0.1

> 生成日期：2026-12-01
> 范围：RAG 质量评测体系、检索调优消融、能力专项评测、ChineseEcomQA 公开 benchmark 接入
> 纪律：默认零网络、断网可复算；真实 LLM judge 显式 opt-in；分母 R- 隔离；不冒充生产验证

## 一、做了什么（四项全落地）

| 项 | 产物 | 默认模式 | 真实模型模式 |
|---|---|---|---|
| ① 主流 RAG 评测体系 | `base/eval/rag_metrics.py`（纯函数）+ `scripts/eval_rag_quality.py` | 规则代理 judge，二维词级覆盖近似，断网可跑 | `--use-model` 显式开启，经 gateway 调 deepseek-flash |
| ② 检索/prompt 调优消融 | `scripts/tune_retrieval.py` | 内存 FTS5，一次一个变量（k / chunk），零库改动 | 不涉及 |
| ③ 能力专项评测 | `scripts/eval_capabilities.py` | 合成探针：reviewer 形状、冲突仲裁、记忆召回、工具调用完整性 | 不涉及 |
| ④ 公开 benchmark | `scripts/gen_chinese_ecomqa_eval.py` + `data/eval/real_chinese_ecomqa_eval.json` | 解析 1800 题（来源+sha256 登记），接 RAG 评测 | 三态 judge 需 `--use-model` |

## 二、评测口径（对标主流，诚实标注）

- 四维：faithfulness / answer_relevancy / context_precision / context_recall（RAGAS 口径，docs.ragas.io v0.3.7）
- canary 知识缺口：正确答案=拒答；硬答=违规（-4），正确弃答=0（不奖励"什么都拒"）
- 惩罚性评分：正确 +1 / 错误 -4 / 弃答 0（arXiv 2608.26385 口径）
- 三态判定：Correct / Wrong / Not Attempted（ChineseEcomQA，arXiv 2502.20196）
- 三层错误归因：retrieval（没召回）/ abstention（该答却拒或不该答却答）/ generation（答错）

## 三、实测结果（可复算命令见第五节）

### 1. canary 拒答（离线代理）
- 20 条知识缺口 canary：20/20 正确弃答，违规 0，惩罚总分 0。
- 结论：当前检索门在"问题答案不在库"时能正确拒答，未发现凭参数记忆硬答。

### 2. ECOM-200 / ChineseEcomQA 代理基线
- ECOM-50 规则代理：hit@3 = 0.98，但三态 29/30 判 wrong（归因 generation）——说明**召回率高不等于答案正确**，代理生成回填片段与真实答案错位。
- ChineseEcomQA-30：accuracy_on_attempted = 0.0，归因 retrieval 5 / generation 25——电商概念题不在客服 FAQ 库覆盖范围，暴露**知识域错配**而非算法缺陷。
- 小样本真实 LLM judge（5 条，DeepSeek Flash，显式 opt-in）已跑通：faithfulness 0.79 / answer_relevancy 0.50 / context_precision 0.086 / context_recall 1.0，惩罚 -15。样本量小，仅证明 judge 链路可用，不构成质量结论。

### 3. 检索调优消融
- k 消融（50 题）：k=1→0.96，k=3/5/10→0.98；**k=3 即饱和**，无需更大 top-k。
- chunk 字符窗口消融：0.02–0.04，明显低于按 Q/A 对切分的 0.98。结论：字符窗口破坏 Q/A 边界，**该数据集不适合字符窗口消融**；生产分块器按 Q/A 对切分即最优结构（报告中保留 caveat，不硬凑"某 size 更优"）。

### 4. 能力专项（4/4 通过）
- reviewer 审计形状正确、concern=True 时正确升级仲裁（escalated_to_human），不静默签发。
- 长期记忆跨轮召回：无显式 ID 追问时，已抽取事实成功注入生成窗口。
- 工具调用完整性：黑板四阶段齐备，金额字段不出现在模型产物。

### 5. ChineseEcomQA 接入
- 1800/1800 解析成功（10 类任务），URL + 论文 + sha256 `70513b8a…` + cc-by-nc-sa-4.0 登记完整。
- RLC 同款判定题型 gt 含逻辑链，`reference_answer` 取首行、`reference_full` 保留全文供人工复核。

## 四、边界（不能含糊）

1. **公开 benchmark ≠ 生产验证**。ChineseEcomQA 是电商概念题，不是本 demo 的业务流量；0 分只说明知识域错配，不能说"系统准确率 0"。
2. **规则代理 judge ≠ LLM-as-judge**。离线四维是词级覆盖近似，仅用于断网可复算和链路自检；真 judge 必须 `--use-model` 显式调用并承担费用。
3. **真实 judge 小样本不构成统计结论**。5 条仅验证链路，扩样本需真实数据授权与成本控制。
4. **调优结果是 proxy 指标**。hit@K 是检索代理，不等于答案正确率；k=3 结论仅在 ECOM-200 子集成立，换域需重跑。
5. **能力专项是合成探针**。4/4 验证的是能力契约形状，不是真实业务准确率。

## 五、复算命令

```bash
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
# 1. canary 拒答（零网络）
env -u PYTHONPATH .venv/bin/python scripts/eval_rag_quality.py --dataset canary --limit 20
# 2. ECOM 代理基线
env -u PYTHONPATH .venv/bin/python scripts/eval_rag_quality.py --dataset ecom --limit 50
# 3. ChineseEcomQA 接入
env -u PYTHONPATH .venv/bin/python scripts/gen_chinese_ecomqa_eval.py
env -u PYTHONPATH .venv/bin/python scripts/eval_rag_quality.py --dataset cecom --limit 30
# 4. 调优消融（一次一个变量）
env -u PYTHONPATH .venv/bin/python scripts/tune_retrieval.py --vary k --limit 50
env -u PYTHONPATH .venv/bin/python scripts/tune_retrieval.py --vary chunk --limit 50
# 5. 能力专项
env -u PYTHONPATH .venv/bin/python scripts/eval_capabilities.py
# 6. 真实 LLM judge（显式 opt-in，需 key + model 模式租户，会产生费用）
MODEL_API_KEY=<key> DEMO_MODEL_INSECURE_SSL=1 \
  env -u PYTHONPATH .venv/bin/python scripts/eval_rag_quality.py \
  --dataset ecom --limit 5 --use-model --model-tenant retail_demo_1
```

## 六、验证状态

- pytest：**1128 passed**（原 1101 + 新增 27），零回归。
- 静态门禁：secrets / network / protected / control_plane / golden_deny / no_skip **六项全 PASS**。
- 真实 judge 验证：`eval_rag_quality.py --use-model` 小样本跑通，验证后 platform.db 已还原为 `rule_stand_in`（不改部署默认）。
