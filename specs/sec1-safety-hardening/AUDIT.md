# AUDIT — SEC1 安全整固批（首轮审计）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 审计角色：只读。未写任何产品代码、未修任何问题、未改任何测试；唯一写入=本报告。

## 0. 取证环境说明（前置）

- **对象与基线**：项目根 `/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14`；取证在 `demo/` 执行；派发基线 tag=`a-m4-2-signoff`（`4cc8ca6`），当前 HEAD=`0a70857`（SEC1 T11）。
- **时间**：2026-11-21 18:46–19:31 CST。
- **环境纪律**：以 `env -u PYTHONPATH` 清除宿主 shim 后运行（Python 3.15.2，`.venv/bin/python`）；`lsof -nP -iTCP:8000 -iTCP:8001 -iTCP:8002 -sTCP:LISTEN` 取证前后均 0 命中；全部动态取证串行独占，无并发 seed/服务；取证前两仓库 `git status --short` 为空，取证后复原唯一的已跟踪生成物 `data/eval/.last_regression_state.json`（仅 `generated_at` 随 run_eval 变动），两仓库复归干净。
- **取证日志**：`/tmp/sec1_audit_pytest.log`、`/tmp/sec1_audit_gate_full.log`、`/tmp/sec1_audit_probes.log`、`/tmp/sec1_audit_evalB.log`、`/tmp/sec1_audit_verify.log`、`/tmp/sec1_audit_evalF.log`、`/tmp/sec1_audit_skeleton.log`、`/tmp/sec1_audit_health.log`、`/tmp/sec1_audit_simulate.log`、`/tmp/sec1_audit_crosstenant3.log`。独立探针脚本=/tmp/sec1_audit_probes_independent.py（仅审计工具，不进仓库）。
- **取证中断如实登记**：首次前台 `gate.sh` 在第 23 项后被会话时限 SIGTERM 终止（rc=137，日志 `/tmp/sec1_audit_gate.log`，非产品失败）；随后后台完整重跑 `GATE_RC=0`（29/29），以完整重跑为结论依据。

---

## 1. ① S1–S12 逐条核验 + 探针转绿清单

| 条款 | 结论 | 取证（命令 → 输出摘要） | 代码位置 |
|---|---|---|---|
| S1 退款执行守卫 | 通过（措辞偏差见 Minor-1） | 独立探针①：`"我不要退款"/"能退吗？"/"后退一步"` 均 200、`billable=false`、审计步序 `received→judged→responded`、无 refund 步、answer 含「转人工」；refunds 0→0。`pytest tests/test_refund_guard.py` 14 测绿 | `apps/service/refund_guard.py:28-41`；`apps/service/routers/chat.py:450`；`apps/service/packs/retail_aftersales.json:53-54` |
| S2 订单号解析口径 | 通过 | 探针②：点名 `SO-1-005` → refund detail `order_id=SO-1-005`；run_eval 66/66 含 `c-adv-004`（点名）、`c-adv-006`（不存在订单）；`git diff a-m4-2-signoff -- apps/service/judge.py`=0 行 | `apps/service/refund_guard.py:17-25`（`SO-\d+-\d+`，未命中 None）；`chat.py` 接线 |
| S3 订单级退款唯一守卫 | 通过 | 探针③：二次退款 `status=escalated`、answer「已登记」、`SO-1-005` executed 行 1→1；`test_refund_executor_order.py` 8 测绿 | `base/orders/refund_executor.py:64-69`（request 级 ∧ 订单级查重）、`95-105`（orders.status=refunded + after_sales 绑定） |
| S4 服务账号禁签发 | 通过 | 探针⑨：`authorize(service+quote:approve)`=`False`；admin 非 approver 端点 403；base 版本与冻结记录一致 | `base/tenants/rbac.py:65-68`（硬拒三动作）；`base/__init__.py:21`（`1.4.0`）；`docs/plan/底座v1.0冻结记录.md:103-106` |
| S5 shadow promote 真实化 | 通过（措辞见建议区 1） | 探针⑦：promote 200 且 `shadow_mode=1→0`，促升后 chat 无 shadow 键、`billable=true`；accept_shadow 6/6 PASS（gate 用例 24） | `apps/service/routers/shadow.py:66-73`；`scripts/accept_shadow.py:162-205`（断言真实库态，非手工置 0 伪造） |
| S6 重开回滚粒度归因 | 通过（行号引用见 Minor-2） | 探针⑧：同 session 两单独立 reopen，`rolled_back` 分别=`[req-audit-p8a]` / `[req-audit-p8b]`；`test_closure_attribution.py` 3 测 + `test_reopen_rollback.py` 全绿，对账误差 0 | `base/workflow/closure.py:146-179`（按 `refunds.after_sales_id` 归因，非 session 全删） |
| S7 域守卫 | 通过 | 探针④：B admin→A knowledge 404、A KE→B knowledge 404、双向 trace 404（4/4）；gate 用例 15 越权套件 17 passed | `apps/factory/deps.py:132` / `apps/service/deps.py:159`；A knowledge 六端点 + `apps/factory/routers/factory.py:298` trace；B knowledge 七端点 + `apps/service/routers/observability.py:36` |
| S8 pack schema 加严 | 通过 | 探针⑪：缺 `fallback_answer`／`fallback_status=resolved`／空 `keywords` 三反题均拒载，四包（retail/digital3c/machining/maintenance）全合规；`test_pack_schema_strict.py` 5 测绿 | `base/packs/schema.py:24-25,86-104,141-142` |
| S9 A RAG 出口脱敏 | 通过 | 探针⑥：双文档答出（`conf=0.55`），答案含 `***`、不含 `13800138000` | `apps/factory/rag.py:26,117`（`mask_pii` 复用 base 同款语义） |
| S10 健壮性组 | 通过 | 探针⑤（B/A search + A chat 引号全 422）、⑩（fresh 对账单 200）、⑫（seed 两次 `knowledge_docs` 时间戳 diff=0，37 行恒 `2026-11-14T00:00:00`）、⑬（`3 天`/`1 元` 拒绝，`24.00 元` 通过）、⑭（损坏 PDF 422）、⑮（golden 部分预测 `predicted=None` 非 KeyError）；`test_sec1_t08` 9 测 + `test_sec1_t09` 14 测绿 | `base/knowledge/search.py:26,59,67`；`apps/factory/search.py:109,124`；`apps/service/recompute.py:21,68,120`；`data/synthetic/seed.py:53,118-130`；`base/security/validate.py:14-16,66`；`apps/factory/parse.py:114-125`；`base/eval/golden.py`；`scripts/export_audit.py:68-92` |
| S11 CI 修 | 通过 | `check_ci_same_gate.py --simulate` rc=0：venv 在位→install→lock 79 项一致→`gate.sh` 29/29；`.github/workflows/ci.yml` 三步语义在位（python 3.12）；gate 用例 11 PASS | `.github/workflows/ci.yml`；`scripts/check_ci_same_gate.py:84-141` |
| S12 对抗测试与只增不减 | 通过 | 对抗测试逐 ID 24/24 函数存在（RETURN §2 全量核对）；测试/脚本 `assert|check` 计数 960→1146（净增 186，零文件减少）；expected 变更 9 改+6 增（见下）；gate 29/29、run_eval 66/66、run_eval_factory 60/60 全绿 | `tests/test_refund_guard.py`、`tests/test_sec1_t08.py`、`tests/test_sec1_t09.py` 等新增族；`scripts/protected_baseline.txt`（gate 用例 12 PASS） |

**期望库逐 ID 对账（`git show a-m4-2-signoff:data/eval/expected.json` vs 当前）**：修改 9 条=`c-ref-001..006`、`c-edg-004`、`c-sam-001/002`（全部 `expected_intent=refund`，话术/审计步序/`expected_billable=false`）；新增 6 条=`c-adv-001..006`（≤12 边界内）；删除 0 条；两类之外 0 条。`sessions.json` 仅新增同 6 条对抗输入，既有 60 条输入逐 ID 零改动。`EXPECTED_CASES` 60→66。

**审计探针转绿清单（独立脚本逐条复跑，22/22 PASS；日志 `/tmp/sec1_audit_probes.log`）**：

| 探针 | 结果摘要 |
|---|---|
| ① 否定/疑问/后退一步 | 3/3 零 refunds 新行、零 refund 审计步、转人工话术、`billable=false` |
| ② 点名 SO-1-005 | 退 `SO-1-005`，executed detail 绑定 `AS-7780b80b1b69` |
| ③ 同订单二次退款 | `escalated`+「已登记」，executed 1→1 |
| ④ 跨产品 knowledge/trace | 4/4 = 404 |
| ⑤ 引号 FTS | B search / A search / A chat = 422 / 422 / 422 |
| ⑥ A RAG PII | `resolved`，手机号脱敏为 `***` |
| ⑦ promote | `shadow_mode=0` 真实生效；促升后 chat 零 shadow 标注、正常计量 |
| ⑧ reopen 归因 | 同 session 两单分别只回滚各自 request |
| ⑨ service `quote:approve` | 直调 `False`；端点非 approver 403 |
| ⑩ fresh 对账单 | 200（空报表，CSV 合成标注头） |
| ⑪ pack schema | 三反题全拒载 + 四包全合规 |
| ⑫ seed 两次 | 37 行 `created_at/updated_at` 全等且恒 `FIXED_TS` |
| ⑬ 数字溯源单位边界 | `3 天`/`1 元` → ok=false；`24.00 元` → ok=true |
| ⑭ 损坏 PDF | 422 E_VALIDATION |
| ⑮ golden 部分预测 | `predicted=None` 进 mismatches，无 KeyError |

**其他全量取证**：`pytest tests/ -q` = **939 passed**；`gate.sh` = **ALL PASS（29 项，rc=0）**；`run_eval.py` = **66/66**（J1 labels 21 全过）；紧邻 `verify_traces.py` = **OK（audit 181 行/trace 64 行/request_id 64 个，主 span 投影逐元素相等）**；`run_eval_factory.py` = **60/60**（引用正确率 100% n=30／拒答率 100% n=30／误拒率 0% n=30）；`accept_skeleton.py` = **11/11**。跨租户独立抽查（`/tmp/sec1_audit_crosstenant3.log`）：本租户 trace 200，跨租户与不存在均 404，归一 `request_id` 后逐字节一致（原始响应差异仅为每次请求生成的 `request_id`，符合既有归一判据）。grep 三条：`apps/factory` 零 `datetime.now`（0）／零宿主域 import（0）／`base` 零 `apps` import（0）。

---

## 2. Critical（阻塞必修）

**0 条。** 逐项核销：探针 22/22 全绿；`judge.py` 对派发基线 diff=0 行；expected 变更 9+6 全在变更单①两类边界内（≤12 条）；`assert|check` 净增 186、无删减，`check_protected` 基线 119 文件哈希一致（gate 用例 12 PASS）；铁律抽查（合成标注 11/11、无 key 落盘、黄金集 deny、跨产品/跨租户 404、人类审批 403、规则替身标注）未见违反。

---

## 3. Important（本批必修）

**Important-1：`check_health` 硬判据回归 FAIL，T11 终态回归声明不成立**

- **违反条款**：`specs/sec1-safety-hardening/tasks.md` T11 出口定义（终态回归含 `check_health`）；本审计指令「必查通用项：check_* 家族全 PASS」；`demo/specs/sec1-safety-hardening/RETURN.md` §5 声称「check_health files_over_400=0」与实测不符。
- **可复现命令与输出**（亲自跑，日志 `/tmp/sec1_audit_health.log`）：
  ```
  cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
  env -u PYTHONPATH .venv/bin/python scripts/check_health.py
  FAIL health files_over_400: 405 行 apps/factory/routers/cpq.py
  PASS health complexity≤15（拆分产出面）
  NOTE health 存量函数复杂度>15 共 76 处（报告制）
  rc=1
  ```
- **代码位置**：`apps/factory/routers/cpq.py:132`（`requirements` 类型校验 +2 行）与 `:381-384`（`actual_minutes` 类型校验 +4 行）；基线 `a-m4-2-signoff` 该文件 399 行，SEC1 T09 加 6 行后 405 行，越过 `scripts/check_health.py:55` 的 400 行硬判据。
- **判定**：真实回归证据完整，但不属于「探针未转绿／judge diff／期望越界／检查削弱／铁律违反」Critical 枚举，故按 Important 处置；**签字门槛 Important=0 未满足**。
- **修复方向**：优先拆分/压缩 `cpq.py` 至 ≤400 行（不删断言、不放宽校验）；若拟改 400 行阈值本身，属检查口径变更，须用户批准并走变更单，禁止为绿而改。修后须复跑 `check_health` + 全量 gate + 探针并开新会话复审。

---

## 4. Minor（一行登记，不修不进复审）

- **Minor-1｜S1 审计形状措辞不一致**：`specs.md:8` 写「转人工（escalated+escalation_reason）」，而 `design.md:10` 定稿与 `tasks.md` T01 为「judged 落盘后拦截，`received→judged→responded` 恰 3 行，status 仍 resolved(intent=refund)」；RETURN D10 已申报该偏差。实测探针①：`status=resolved`、`billable=false`、answer 含转人工、零退款写路径，安全与计费语义成立；仅措辞冲突需统一（一行登记）。
- **Minor-2｜S6/变更单③ 行号引用错位**：`specs.md:45` 与 `CHANGE-PLAN-SEC1-v1.md:10` 指定更正「F-08/B05 行」，实测基线中「request_id 粒度」仅出现在 `IMPLEMENTATION_STATUS.md:17` 的 **F-07** 行；本次已在该唯一出现处更正为「after_sales 归因粒度」（`git diff a-m4-2-signoff HEAD -- IMPLEMENTATION_STATUS.md` 可复现），F-08(`:18`)/FR-B05(`:33`) 零改动。实质口径已修正，仅 spec 行号引用需对齐。

---

## 5. 建议区（无发现资格，不阻塞）

1. **S5「同事务」字面与实现差异**：`apps/service/routers/shadow.py:66-73` 在 `_platform_conn` 单连接内 `UPDATE`+`commit`，随后 `log_step` 以文件 append 写 `shadow_promoted`；审计文件不参与 DB 事务，故「同事务」字面未严格成立。探针与端点行为全绿、未见失败复现，建议后续将 spec 措辞改为「同一端点顺序写+可审计」，或补审计写失败注入测试。
2. **`accept_shadow` 字面 grep 假阳性**：`scripts/accept_shadow.py:137`（夹具置 `shadow_mode=1`）与 `:211`（`finally` 复原 0）仍含 `UPDATE tenant_config` 字面；二者均在 promote 断言之前/之后，不构成伪造绿灯。建议给这两处加显式 helper 名或注释标签，便于后续「无手工 UPDATE」机器 grep 精确判定。
3. **体检未进门禁**：`scripts/check_health.py:13-14` 自述「独立体检，不入 gate」，导致 Important-1 在 gate 29/29 全绿下仍可漏过。建议将 `files_over_400` 纳入 gate 或 `check_protected` 基线（属检查覆盖建议，不属本次 S 范围）。

---

## 6. 结论两态

**结论：FAIL（不通过，需修复后复审）。**

- Critical = **0**，Important = **1**，Minor = **2**。
- 签字门槛要求 Critical=0 且 Important=0；当前 Important-1 未清零，**不得签收**；SEC1 签收前「退款/影子切正式不可演示」的约束继续有效。
- 复审触发：修复 Important-1 后开新会话，按交接文件复审段执行；仅核验 Important-1 复跑 + 全量回归（pytest/gate/run_eval N/N/run_eval_factory），新发现仅 Critical 且三要素齐全才受理，复审结论写入 `specs/sec1-safety-hardening/AUDIT-fix1.md`。

**审计到此停止。**
