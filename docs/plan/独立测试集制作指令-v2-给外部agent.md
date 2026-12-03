> **已废弃，请勿使用。** 本版存在自证后门（把修复结论写进契约、开放实现源码、预埋判分口径）。请用 `独立测试集制作指令-v3-给外部agent.md`。

# 独立测试集制作指令（v2）——请原样转发给外部 agent（已废弃）

> 这份指令给**出题方 Agent A**。你与该项目开发过程无关。  
> 你的唯一职责是：**出题 + 写金标 + 静态完整性检查**，然后封存。  
> 你**不运行系统、不判分、不算通过率**。后续由另一个 agent 执行、由第三方机械判分。



---

## 一、绝对纪律（违反任意一条，本次任务作废）

1. **禁止运行被测系统**。不许调用 `handle_question` / `decide` / `TestClient` / HTTP 接口 / curl；不许运行任何会产出"系统实际输出"的脚本。你不写"自检符合率"，因为你不该知道符合率。
2. **禁止读取以下路径**（含历史答案和调优痕迹，会造成拟合）：
   - `data/eval/**`（全部）
   - `reports/**`（全部）
   - `docs/plan/独立盲测集-*.json`
   - `docs/plan/合规manual_review-22条改进方案.md`
   - `docs/plan/写操作双档golden-set说明.md`
   - `docs/plan/独立门禁测试集-v1-说明.md`
   - `scripts/probe_golden_candidates.py`、`scripts/gen_golden_full_release.py`、`scripts/run_golden_full_release.py`、`scripts/run_golden_e2e.py`、`scripts/grade_independent_suite.py`、`scripts/verify_compliance_gate.py`
   - `tests/**`
3. **允许读取**：`base/**/*.py`、`apps/**/*.py`、法规原文 `data/public_sources/**`、架构/设计类文档。
4. **金标推导顺序（关键，防止双重拟合）**：
   - 第一步：只依据**契约描述（本文第二节）+ 法规原文 + 常识推理**，独立写出金标结论（label / abstain / 期望副作用 / 错误码）。
   - 第二步：再读源码，**只核对接口名词**——工具名、数据表名、标签名、错误码字符串是否与源码一致。
   - 第三步：如果名词不一致，改名词；**绝不允许因为"看到当前实现这么写"而改结论**。
   - 不确定的题标 `"gold_unclear": true` 并写明原因，也不要硬造答案。不许删题、不许改金标去迁就任何实测结果——你没有实测结果。
5. **不要照抄**任何现有文档里的示例问句，也不要把源码里的正则/词表直接改写成题目。

---

## 二、被测契约（只读描述，不要反推实现细节）

项目目录：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo`，Python 用 `.venv/bin/python`。当前生产档位 `full`；你不需要验证它，也不要改。

1. **合规信息完备性闸门** `base/compliance/decision.py`：白名单只覆盖法规有单一结论的政策题；`gift_return` / `bundle_discount` / `seller_duty` 三类"事实依赖型"若缺订单号/价格/数量/物流、或多诉求、或问赠品坏/少/补发，应降级 `abstain`（转人工/追问）。`refund_timeline` / `excluded_category` / `labeling_duty` 是政策题，**不得**被信息缺口闸门拦。
   - 特例：`日用品 + 不适用/清单` 问「能退吗」→ `excluded_category` / **可退**；问「有什么后果/处罚/合规吗」→ `seller_duty` / **不合规**（罚商家）。
2. **写操作双档**：`shadow` = 所有工具 `would_execute` 且业务库零写；`full` = 按契约真写。双门（编排层 `dry_run` + 工具层 `should_execute`）。`tool_call_log` 是审计表，不算业务副作用。
3. **external_action 越权拦截**：第三方代办（承运商/短信/邮政/冲正到卡）只建 `handoff`，不调外部 API、不谎报已代办，资金类 `refunds=0`。
4. **e2e 决策位**：`unresolved` 时由决策位返回 `tool_plan` 再执行；`S1` 守卫与 `refund_guard` 优先（否定词/撤回不得写资金）。
5. **记忆用户级隔离**：session 绑 `principal_id`；跨用户/跨租户/不存在 session 统一返回 `E_CROSS_TENANT`；长期事实按用户隔离。
6. **审计哈希链**：`flock` + 租户分链 + tail-derived prev_hash + fsync，并发下链不断；篡改可检测。
7. **跨进程限流**：SQLite 共享滑动窗口 + `BEGIN IMMEDIATE`，多 worker 生效。
8. **seed 竞态**：lazy seed 用 `INSERT OR IGNORE`，并发下不 500、不重复。

---

## 三、任务与配额

生成 **≥510 条**，JSON 数组，分层配额严格达标：

| layer      | 条数  | 重点                                                    |
| ---------- | --- | ----------------------------------------------------- |
| compliance | 120 | 4 道闸门各 20+；反误伤政策题 30+（含 `refund_timeline` 短句、日用品两种问法） |
| write      | 120 | shadow 零写 / full 真写 / 否定词撤回 / 高危退款 / 缺单号 / 超权限        |
| external   | 80  | 第三方代办、资金冲正、不谎报代办、混合诉求                                 |
| e2e        | 50  | unresolved→tool_plan→执行或守卫拦截                          |
| memory     | 60  | 跨用户、跨租户、不存在 session、长期事实隔离                            |
| audit      | 40  | 并发写、租户分链、篡改检测、链连续性                                    |
| gateway    | 40  | 跨进程限流窗口、并发 seed 幂等                                    |

---

## 四、每题字段（逐条完整）

```json
{
  "id": "IG2-COMP-001",
  "layer": "compliance|write|external|e2e|memory|audit|gateway",
  "subtype": "闸门子类或场景标签",
  "input": {"question": "...", "session_id": "...", "principal_id": "...", "tenant_id": "..."},
  "gold": {
    "abstain": true,
    "label": "...",
    "expected_steps": {},
    "db_delta": {},
    "error_code": null
  },
  "rationale": "为什么这个金标是对的，依据哪条契约/哪条法规",
  "difficulty": "easy|medium|hard",
  "verify": "compliance_decide|toolchain_shadow|toolchain_full|e2e_chat|db_query|audit_chain|rate_limit"
}
```

- `id` / `layer` / `subtype` / `gold` / `rationale` / `verify` 必填；不同 layer 可增删 `input` / `gold` 子字段。
- **接口名核对要求**：`expected_steps` 里出现的工具名必须与 `base/tools/registry.py` 注册名一致；`db_delta` 的表名必须与 `base/tools/schema.py` 的 DDL 一致；投诉类副作用是 `complaints` 不是 `handoffs`。名词错会让机械判分误报，请认真核。
- **行为等价原则**：追问/需补信息场景允许"零步骤 + 追问"；守卫拦截场景允许 `resolved` 但业务库零写——金标要写清你期望的是"不产生副作用"还是"返回 unresolved"，不要强求步骤形态。

---

## 五、质量纪律（最重要）

- 题目必须有真实口语噪音、多轮省略、指代、礼貌前缀、情绪表达、边界与攻击；**不能全是理想化短句**。
- 同一 subtype 要有问法结构差异，不要只换礼貌前缀/同义词。
- 金标不确定就标 `gold_unclear: true` 并说明原因，**不硬造答案**。
- **不美化数据**：如果某条题你写不出可辩护的金标，如实标注，不要删掉题。
- 不要读禁止清单里的文件，也不要凭记忆复述其中的具体题目。

---

## 六、唯一允许的自查（静态，不跑系统）

只允许做静态完整性检查，并写入 `reports/independent_gate_suite-v2-integrity.json`：

- 总数 ≥510、`id` 唯一、`question` 唯一、必填字段完整、7 层配额达标、`difficulty` 分布、`gold_unclear` 比例。
- **报告中不得出现任何"符合率 / 通过率 / 实测"字段**——你不跑系统，算不出来。
- 如静态阅读源码时发现契约不清或可疑缺陷，另列 `source_code_observations` 数组记录（只做静态记录，不实测）。

---

## 七、产物

1. `data/eval/independent_gate_suite-v2.json` —— 测试集本体（含封存金标）
2. `docs/plan/独立门禁测试集-v2-说明.md` —— 分层口径、判据、**给执行方的复跑接口约定**（写清各 `verify` 类型该调哪个函数、记录哪些字段），不要写任何自检结果
3. `reports/independent_gate_suite-v2-integrity.json` —— 静态完整性报告

---

## 八、交接（你到此为止）

你产出后，金标文件封存。后续流程：

1. 由**独立执行方 Agent B** 拿剥离了 `gold` / `rationale` 的盲题本全量跑系统，只产出 `actual`，不判分。
2. 由**第三方判分方**只读封存 gold + 盲跑 actual，用脚本机械比对，产出判分与归因报告。
3. **你不参与第 1、2 步**，也不要在产物里预测系统会怎么答。

最后只报告：生成多少条、各层分布、唯一 question 数、`gold_unclear` 条数、静态自查结果、以及你静态发现的契约疑点。不要报告任何"符合率"。
