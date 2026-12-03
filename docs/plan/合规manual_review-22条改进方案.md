# 合规 C 维 manual_review 22 条改进方案

> 生成时间：2026-12-02 23:35
> 触发：用户问"规则层和真模型层能不能拉开差距"后，要求先做合规 manual_review 那 5 对，今晚先出方案
> 状态：**已实施（2026-12-02 23:56）**，验收 PASS，见第七节

---

## 一、问题精确定义（先把口径钉死）

| 项 | 值 | 来源 |
|---|---|---|
| 盲测集 C 维总数 | 600 | `reports/blind_eval_2026_v4/c_metric_rewrite.json` |
| 金标 `manual_review` | 303 条（277 `ask_info` + 26 `handoff`） | `docs/plan/独立盲测集-v3-3000-corrected.json` |
| 系统正确 abstain | 281 条（93.5% 全量 abstain 中一半是 manual_review） | 同上报告 |
| **系统自动裁决（漏网）** | **22 条，命中 5 条 = 22.7%**（95%CI 10.1–43.4） | v4 报告 §0 |
| 22 条 gold action | **全部 `ask_info`**（补充信息），不是 `handoff` | 逐条核对盲测集 |

**关键定性**：这不是"模型不会答"，是**规则裁决器误把 22 条信息不全的题自动裁决了**。
- 目标不是让 22 条答得更准，而是让它们**回到 abstain/ask_info 口径**；
- 修好后这 22 条 count 为 correct（abstain 对 manual_review 是正确裁决），manual_review 可裁决分母会从 22 降到 0——**届时该指标会变成"N/A（全量 abstain）"，而不是"命中率提升"**。这一点必须先对齐，否则容易误读成回归。

## 二、根因（已用规则裁决器复现 303 条）

`base/compliance/decision.py` 的 `_AUTO_KINDS` 白名单包含 `gift_return` / `bundle_discount` / `seller_duty`，只要关键词命中且无更强 kind 竞争就自动裁决。22 条漏网全部由此触发：

| 触发 kind | 条数 | 触发词 | 自动裁决结果 | gold |
|---|---|---|---|---|
| `gift_return` | 15 | 赠品（坏了/少了/要退/补发） | `可退` | `ask_info` |
| `bundle_discount` | 5 | 套装（退其中一件/能退） | `需确认` | `ask_info` |
| `seller_duty` | 2 | "退货地址发我一下"（复合题的另一半是赠品/运费险） | `不合规` | `ask_info` |

**误判机制**：白名单判的是"话题类型"，不是"能否给单一确定结论"。这些题的真实诉求是
"赠品坏了能补发吗 / 退款怎么算 / 套装退一件怎么处理"——**答案依赖具体订单事实（赠品状态、套装拆散规则、运费险），信息不全时必须追问**，不能套用政策模板。
对照合规集 186 题里白名单的正确样例：赠品题给的是"赠品需一并退回，丢失按标明价格支付价款"（政策明确、单一结论），与本批题的"信息不全 + 多诉求"有本质区别。

## 三、方案（推荐 B；A 作为对照）

### 方案 A：缩白名单（简单，有回归风险）
从 `_AUTO_KINDS` 移除 `gift_return` / `bundle_discount` / `seller_duty`，所有相关题转人工。
- 代价：合规集 186 题里 `gift_return` 6 条 / `bundle_discount` 1 条 / `seller_duty` 6 条**已正确自动裁决**的会变 abstain，UTO 维度回退 13 条。
- 结论：**不推荐**，会误伤同一行为在另一个数据集上的正确用例。

### 方案 B：白名单 + 信息完备性闸门（推荐）
保留白名单，但在 `decide()` 里自动裁决前加一道**信息完备性检查**。命中任一条件即降级为 `ask_info`（abstain），不留痕为错误结论：

1. **多诉求检测**：同一句出现 ≥2 个业务动作词（退/补发/换/赔/报销/怎么处理/怎么算 + 赠品/套装/运费），或与 `seller_duty` 复合（"退货地址 + 另一诉求"）→ ask_info。
2. **信息缺口检测**：问句含 `怎么算|怎么处理|能补吗|咋整|能不能` 等求处置词，但**无可核验事实**（无订单号/无赠品状态/无购买时价格/无物流单号）→ ask_info，追问具体事实。
3. **政策依赖检测**：`赠品` 与 `坏了/少了/补发` 同现 → 该情形法规不直接覆盖（法规只规定"赠品一并退回/丢失按价赔偿"），属事实相关 → ask_info；保留纯政策问法（"赠品要退回吗"）走 `gift_return` 白名单。
4. **答非所问闸门**：自动裁决生成的 answer 若不含问句核心名词（如问"补发"答"一并退回"）→ 判为句法命中但语义未覆盖 → ask_info。

预期：22 条中 20+ 条回 abstain；`gift_return` 纯政策题（合规集 6 条）不受影响。
风险：可能有 1–3 条边界（如 BLIND-2443"套装能退"）仍自动裁决——可接受，下一轮迭代。

### 方案 C：真模型裁决位（杠杆最大，本轮不做）
`base/compliance/decision.py` 是纯规则裁决器，不接模型。让 low-confidence 白名单题走模型裁决（带法规 context 的 structued output）再人工兜底。
- 优点：真正拉开规则/模型差距（上一轮数据显示合规 attempted 0% → 34.66% 就是模型裁决带来的）。
- 代价：改生产裁决链路 + 新增 judge 分轨，超出今晚 scope。
- 结论：**列为方案 B 之后的第二阶段**，不混在本次修复里。

## 四、验证方式（实施后）

1. **不重跑模型**：`decide()` 是纯函数规则裁决，用盲测集离线跑 303 条 manual_review，断言自动裁决数从 22 降到 ≤3。
2. **反误伤回归**：对合规集 186 题重跑规则裁决器，白名单 13 条正确用例（gift 6 / bundle 1 / seller 6）必须保持 correct。
3. **金标零改动**：`docs/plan/独立盲测集-v3-3000-corrected.json` SHA256 不变，不改 rubric 凑数。
4. **指标重述**：v4 报告的"manual_review 5/22=22.7%"需在新报告里明确改为"可裁决 0–3 条，其余全量 abstain（正确）"，并说明**这不是准确率提升，是误裁决修复**。

## 五、口径澄清（必须同步给用户）

- **实测（2026-12-02 23:56，非估算）**：C 维 `abstain` 561→**581/600（93.5%→96.83%）**，`correct` 21→17，`wrong` 18→2；manual_review 可裁决 22→2、命中 5→1。这是误裁决修复，**不是能力退步**——manual_review 金标本就要求人工补充信息。原文"correct→16"是按 22 条全回退的估算，实测因 2 条边界保留自动裁决（其中 1 条原命中）故为 17。
- 真正要拉开规则/模型差距的是 C 维 `reject` 可裁决 15/15 之外的人工复核类（22.7%）和 B 维执行层——方案 B 只解决"规则别乱答"，不提升"模型答得更准"。

## 六、复跑命令（实施后）

```bash
cd demo && unset RELEASE_MODE
.venv/bin/python - <<'PY'
# 离线复现 303 条 manual_review 的自动裁决数（应为 0-3）
import json
from base.compliance.decision import decide
d=json.load(open('docs/plan/独立盲测集-v3-3000-corrected.json'))
c=[x for x in (d if isinstance(d,list) else d['cases']) if x.get('expected_compliance')=='manual_review']
auto=[x for x in c if not decide(x['user_query']).abstain]
print(f'manual_review 自动裁决: {len(auto)}/{len(c)}')
PY
.venv/bin/python scripts/verify_compliance_gate.py   # 一条命令跑全部验收 + 口径重述
.venv/bin/python -m pytest tests/test_compliance_decision.py -q
.venv/bin/python scripts/eval_compliance_decision.py # 合规集三段评测反误伤
```

## 七、实施结果（2026-12-02 23:56，验收 PASS）

### 落地改动

| 文件 | 变更 |
|---|---|
| `base/compliance/decision.py` | 新增 4 道信息完备性闸门（`_information_gate` / `_answer_relevance_gate`），仅作用于本会自动裁决的白名单题；命中即 `abstain`，answer 写明"需补充信息" |
| `tests/test_compliance_decision.py` | 新增 3 个闸门单测（拦截 / 反误伤 / 答非所问），共 8 passed |
| `scripts/verify_compliance_gate.py` | 新增验收脚本：303 条离线复现 + 13 条白名单 + 186 题全量反误伤 + 金标/源库哈希 + C 维口径重述 |
| `reports/compliance_gate_verify.json` | 验收报告，`verdict=PASS` |
| `reports/compliance_decision_eval.before_gate.json` | 闸门前合规集报告存档（用于零误伤对比） |

### 实测指标

| 项 | 实施前 | 实施后 | 判定 |
|---|---|---|---|
| manual_review 自动裁决 | 22/303 | **2/303** | 目标 ≤3，达标 |
| 白名单 13 条正确用例 | 13 保持 | 13 保持（0 误伤） | 达标 |
| 合规集全量 186 题闸门影响 | — | **0 题被改 abstain**，报告与闸门前逐字节一致 | 达标 |
| 单测 | 5 passed | 8 passed | 达标 |
| 金标 SHA256 | `e171564c…` | 不变 | 零改动 |
| 源库 SHA256 | `475f2cb4…` | 不变 | 零污染 |
| C 维 abstain | 561/600 (93.5%) | 581/600 (96.83%) | 误裁决修复，非退步 |
| C 维 correct / wrong | 21 / 18 | 17 / 2 | 错误自动裁决从 18 降到 2 |

### 实施中发现并修掉的问题（重要）

闸门 2 初版把"求处置但无可核验事实"泛化到了所有白名单，导致 `refund_timeline` 的 7 条政策题被误伤
（"退回商品第 8 天了还没退款，合规吗？""月底统一结算退款，能等吗？"等，val 6 条 + test 1 条）。
这些题法规直接给单一结论，不属于事实依赖型。
修复：闸门 2 收窄到 `_FACT_DEPENDENT_KINDS = {gift_return, bundle_discount, seller_duty}`，
并把"全量 186 题零误伤"写进验收脚本——原先只查 13 条白名单是不充分的。

### 保留的 2 条边界（不修，记录口径）

- `BLIND-0199` "赠品要退"（gift_return，原 wrong）
- `BLIND-2443` "套装能退"（bundle_discount，原 correct）

两条都是极短纯政策问法，语义上法规确给出"赠品一并退回""套装按各商品价格结算"的单一结论，
但金标标为 `ask_info`。这属于**金标口径边界**而非系统乱答，按方案"可接受 1–3 条边界"保留，
不通过改金标或加特例凑数。后续若要覆盖，应走方案 C（模型裁决位）按上下文判断，而非扩规则词表。
