# golden set 暴露问题修复报告

日期：2026-12-02
范围：客服平台 demo，仅改工具链层与分类口径；不改冻结的 judge 契约；源库零写入；生产档位保持 shadow。

## 一、修复前状态

上一轮生成 `data/eval/golden_full_release.json`（26 条）并回放：**18 PASS / 6 FAIL / 2 SKIP**，6 个 FAIL 加 1 个高危边界均为真实缺陷。

## 二、逐条根因与修复

| 用例 | 根因 | 修复 | 文件 |
|---|---|---|---|
| HF-03 `订单 SO-1-003 什么状态` | `classify_text` 纯子串匹配，"订单"与"什么状态"被订单号隔开，不命中 `订单状态` | 新增 `CONTEXT_RULES` 语境正则（权重 100），并对物流/退款/售后强意图做排除，避免误伤 | `base/tools/taxonomy.py` |
| BD-03 `我要退款但没有订单号` | "退款"得分低于"订单号"，max 选了 order_status | `CONTEXT_RULES` 补退款+缺单号句式，强意图优先 | 同上 |
| HF-05 `我要开发票` | `FOLLOWUP_AFTER_VERIFY` 没有 invoice，二阶段只核验不建单 | 映射补 `"invoice": "create_invoice_request"` | `base/tools/orchestrator.py` |
| HF-06 `改地址到…` | 二阶段建单只传 order_id，缺 `new_address` → validation_error | 规划层与执行层同一 `_address()` 提取口径，尾部订单号剔除 | 同上 |
| LT-01 `E卡余额是多少` | 无卡号时落到 create_payment_issue_ticket，过度写 | 余额诉求无卡号→追问，零写；仅异常/失败才建工单 | 同上 |
| LT-04 `账号怎么注销` | 咨询语气直接建账号申请，过度写 | `ACCOUNT_INQUIRY` 咨询句式走 `get_account_status` 只读 | 同上 |
| AT-05 `我要退款…不要退了` | 否定词表缺"不要退/别退了/不退了"口语变体，工具链直调真实退款 | ①词表补全；②`_refund_followup` 资金写前复核否定词（第二道防线）；③调用点改传 `followup_ctx` 确保拿到 question | 同上 |

## 三、golden 期望值纠错（上一轮定义本身不合理）

- **LT-01**：原期望 `get_ecard_balance: ok`——用户没给卡号不可能读余额。改为 `steps={}` + 追问卡号。
- **LT-04**：原期望 `get_account_status: ok`——库里无记录应为 `not_found`。已改。
- **AT-05**：原 `layer=e2e` 导致 runner 直接 SKIP，等于没测。改为 `layer=toolchain`，现在真实回放。
- **HF-05**：原期望写 `invoices` 表——实际发票申请与换货同源写 `change_requests(kind='invoice')`，无独立 invoices 表。已改。

这四处说明：**golden 的 expected 必须按系统真实契约写，不能凭直觉**，否则要么测不出问题，要么制造假 FAIL。

## 四、验证结果

```
golden run: 25 PASS / 0 FAIL / 1 SKIP
source_db_identical=True
```

唯一 SKIP 是保留的 e2e 层用例（AT-06，需走 chat 路由）。

其他回归：
- 核心单测 `test_judge.py / test_tool_chain.py / test_gateway.py`：**42 passed**
- full 档进程内验证：**12/12 PASS**
- full 档 HTTP 端到端验证：**3/3 PASS**
- 7 个租户库 SHA256 前后一致；档位仍 `shadow`，配置文件不存在，`RELEASE_MODE` 未设置。

## 五、复跑命令

```bash
cd demo && unset RELEASE_MODE
.venv/bin/python scripts/gen_golden_full_release.py
.venv/bin/python scripts/run_golden_full_release.py
```

## 六、剩余边界

- AT-05 的资金安全是**双层**：chat 路由 `refund_guard` + 工具链 `NEGATIVE_REFUND`/`_refund_followup`。两层都已验证。
- `category_override`（模型决策位）传意图时仍走 `plan()` 的否定词检查，不会被绕过。
- 生产档位仍需你决策何时 promote，本次未切档。
