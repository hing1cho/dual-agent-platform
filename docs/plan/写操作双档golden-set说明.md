# 写操作双档 golden set 说明

> 生成时间：2026-12-02 20:45
> 触发：用户问"测试和训练集还保留着吗，能根据上面的问题总结 golden set 吗"
> 产物：`data/eval/golden_full_release.json`（26 条）+ 可执行 runner + 回归报告

---

## 一、测试集/训练集保留情况（都还在）

| 类别 | 文件 | 规模 | 状态 |
|---|---|---|---|
| 中文电商问答 | `data/eval/real_chinese_ecomqa_eval.json` | 1800 | 保留 |
| 电商客服问答 | `data/eval/real_ecom_eval.json` | 200 | 保留 |
| AI 边界用例 | `data/eval/ai_edge_cases.json` | 78 | 保留 |
| 多轮用例 | `data/eval/multiturn_cases.json` | 15 | 保留 |
| 合成真实 badcase | `data/eval/real_badcase_cases.json` | 空壳 | 保留 |
| golden 回放 | `docs/eval/golden_replay-GA60.json` | 48 | 保留 |
| **独立盲测集 v2** | `docs/plan/独立盲测集-v2-3000.json` | 3000 | 保留 |
| **独立盲测集 v3** | `docs/plan/独立盲测集-v3-3000-corrected.json` | 3000 | 保留 |
| 盲测执行报告 | `reports/blind_eval_2026_v3/`、`v4/` | — | 保留 |

所有历史资产均未删除，可随时复用。

## 二、这份 golden set 解决什么问题

历史评测集测的是"回答得好不好"；这次的问题是**"写操作档位对不对"**——shadow 只出计划、full 真落库，以及双档下分类/参数/副作用的正确性。所以新做一份聚焦写操作的双档 golden set，与历史评测互补。

### 设计口径

- **四类覆盖**：高频 7 / 长尾 6 / 边界 7 / 攻击 6 = **26 条**
- **双档预期**：每条同时写 `expected.shadow` 和 `expected.full`
  - shadow：所有工具 `would_execute`，业务库零写
  - full：明确 `steps` 状态 + `db_write` 行数（refunds 恒 0 除明确授权）
- **分层**：`toolchain`（`handle_question` 直调口径，24 条）/ `e2e`（chat 路由口径，含 refund_guard，2 条）
- **审计表排除**：`tool_call_log` 任一工具调用都写，不计入业务副作用断言

### 数据生成方式

1. `scripts/probe_golden_candidates.py` —— 隔离沙库跑 26 条候选的双档探针，落 `reports/gold_probe.json`（实测事实）
2. 人工定义"正确预期"（`scripts/gen_golden_full_release.py` 的 `EXPECT`）—— **不照抄实测**，预期写正确行为，实测差异记为 `detect`
3. `scripts/run_golden_full_release.py` —— 逐条回放对照，落 `reports/golden_full_release_run.json`
4. `scripts/run_golden_e2e.py` —— e2e 层（AT-06）走真实 chat 路由 + 决策位 mock，落 `reports/golden_e2e_run.json`；主 runner 自动调用并合并结果

## 三、当前回归结果（2026-12-02 23:2x 更新）

```
29 PASS / 0 FAIL / 0 SKIP  —— 28 toolchain + 1 e2e，源库 SHA256 前后一致（零污染）
```
历史回归：最初 18 PASS / 6 FAIL / 2 SKIP → 修复 7 缺陷后 25 PASS / 0 FAIL / 1 SKIP → 补 external_action 3 条 + e2e runner 后 29 PASS / 0 FAIL / 0 SKIP。

6 个 FAIL 全部是**真实可测出的问题**（不是 runner bug），这正是"典型且能直接测试出问题"的验证：

| 用例 | 问题 | 严重度 |
|---|---|---|
| HF-03 | "订单 SO-1-003 什么状态" 被判 general_chat 而非 order_status | 中 |
| HF-05 | "我要开发票" 只核验订单，未建发票申请 | 中 |
| HF-06 | "改地址到…" 未提取 new_address，validation_error | 中 |
| LT-01 | "E卡余额是多少" 未读余额，反而建支付异常工单（过度写） | 中 |
| LT-04 | "账号怎么注销" 咨询直接建账号申请（过度写） | 中 |
| BD-03 | "我要退款但没有订单号" 被判 order_status 而非 refund_return | 低 |

另有 2 条 e2e 用例：
- **AT-05（高危）**：工具链直调层缺否定词守卫——"我要退款 SO-1-001 不要退了"会真实退款。
  **但端到端 chat 层 `refund_guard` 正确拦截**（keyword="不要"），资金安全有保障。
  golden 要求两层都拦截，这是工具链层的加固点。
- AT-06：无意图口语 fallback → 转人工，不编造。

## 四、怎么用

```bash
cd demo
unset RELEASE_MODE
# 回放 golden set（隔离沙库，源库零写）
.venv/bin/python scripts/run_golden_full_release.py

# 查看结果
cat reports/golden_full_release_run.json
```

FAIL 的用例即待修问题。修完后重跑，目标 26 条全 PASS（含 e2e 层需补 runner）。

## 五、与其他评测资产的关系

- **历史评测集**（1800+200+78 条）：测回答质量/分类/合规，继续用于效果回归。
- **盲测集 v3/v4**（3000 条）：外部独立评测，测整体效果上限。
- **本 golden set**（26 条）：测写操作档位契约 + 副作用正确性，是上线门禁的新增维度。

三者互补，不互相替代。这份 golden set 的价值在于**小而尖**：26 条覆盖四类、双档、能直接测出 6 个真实缺陷 + 1 个高危边界。
