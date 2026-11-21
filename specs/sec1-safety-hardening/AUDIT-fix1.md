# AUDIT-fix1 — SEC1 Important-1 修复复审（扩范围口径，只读复审）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 复审角色：只读。未写任何产品代码、未改任何测试、未改任何判据；唯一写入=本报告。
> 复审对象：`fa4e3f7`（i1-fix1，cpq.py 405→396）+ `0a6545d`（i1-fix2，chat.py 478→351，五符号下沉 refund_guard.py）。
> 授权链：`specs/sec1-safety-hardening/AUDIT.md` §3 Important-1 + `docs/process/CHANGE-PLAN-SEC1-I1-EXT-v1.md`（用户 2026-11-21 拍板"扩范围"）+ `demo/specs/sec1-safety-hardening/RETURN.md` §8/§9。

## 0. 结论两态

**结论：签收（PASS，可进入 SEC1 签收流程）。**

- 门槛=Important 清零 + 全量回归全绿：**满足**。
  - Important-1（check_health files_over_400 硬判据回归 FAIL）已闭环：cpq.py 与 chat.py 双文件均 ≤400，files_over_400=0，check_health rc=0；100% 复跑取证见 §1。
  - 全量回归全绿：pytest 939 passed rc=0、gate 29/29 ALL PASS rc=0、run_eval 66/66、run_eval_factory 60/60、verify_traces OK、探针 13/13、连带复核 90+119 项 PASS。
- Critical=0（本轮无新发现，修复面未触及任何 Critical 相关路径）；Important=0（唯一 Important-1 已清零）。
- 注册事实（审计引用不完整、环境伪影）如实转录见 §4，不构成签收障碍。

---

## 1. 扩展范围逐条复跑证据

### 1.0 取证环境（前置）

| 项 | 实测 | 说明 |
|---|---|---|
| 系统代理 | `scutil --proxy`：HTTPProxy/HTTPSProxy/SOCKSProxy=127.0.0.1（开启） | 按取证口径统一 `NO_PROXY='*' no_proxy='*'` 前缀 + `env -u PYTHONPATH`，代码零改动，仅 shell 环境 |
| 端口净态 | 复跑前后 `lsof -nP -iTCP:8000/8001/8002 -sTCP:LISTEN` 均 0 命中 | 动态取证串行独占，无并发 seed/服务 |
| Python | `.venv/bin/python` = Python 3.15.2 | 与审计同版本 |
| 基线 | `demo` HEAD=`0a6545d`（i1-fix2），HEAD~1=`fa4e3f7`（i1-fix1）；派发基线 tag=`a-m4-2-signoff`（4cc8ca6） | 两 fix 均在位，git log 可证 |
| 工作树 | 复跑前两仓库 `git status --short` 空；复跑后仅 `data/eval/.last_regression_state.json` 随 run_eval 变 `generated_at`，已 `git checkout` 复原，两仓库复归干净 | 见 §4 生成物复原登记 |

### 1.1 Important-1（扩展范围：cpq.py + chat.py 双文件 ≤400）

```
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
env -u PYTHONPATH .venv/bin/python scripts/check_health.py
```

- 实测输出：`PASS health files_over_400=0（扫描 243 个 .py）` / `PASS health complexity≤15（REF1 拆分产出面 chat.py/chat_segments.py/main.py/deps.py 全函数）` / `NOTE 存量>15 共 76 处（报告制不 FAIL）`；**rc=0**。
- 双文件行数（`wc -l`）：`apps/factory/routers/cpq.py` = **396**（余量 4）、`apps/service/routers/chat.py` = **351**（余量 49），均 ≤400。
- **400 硬判据未改动**：`scripts/check_health.py:55` 原文 = `if n > 400:`（严格大于 400 才判 FAIL），与上轮 AUDIT.md §3 引用一致。
- **判据零 diff**：`git diff HEAD~1 -- scripts/check_health.py` = 空；`git diff a-m4-2-signoff HEAD -- scripts/check_health.py` = 空（两 fix 均未触碰判据）。
- 结论：Important-1 判据本身成立且两越限文件均已达标，返工项清零。

### 1.2 全量回归 pytest

```
NO_PROXY='*' no_proxy='*' env -u PYTHONPATH .venv/bin/python -m pytest tests/ -q
```

- 实测：**939 passed in 431.97s，rc=0**（13×72 点阵 + 收尾 3 点，100%）。日志 `/tmp/sec1_fix1_pytest.log`，rc 记录 `/tmp/sec1_fix1_pytest.rc`。
- 代理伪影规避：本轮统一 NO_PROXY 净态，首跑即全绿，未复现上轮 8F+1E（T11 D9 / 本批 i1-fix2 §9 已登记同款）。

### 1.3 门禁 gate.sh（含用例 29 检查 9 = judge.py 零 diff）

```
NO_PROXY='*' no_proxy='*' env -u PYTHONPATH bash scripts/gate.sh
```

- 实测：**ALL PASS（29 项用例），rc=0**。日志 `/tmp/sec1_fix1_gate.log`（453 行），rc 记录 `/tmp/sec1_fix1_gate.rc`。
- 取证伪影登记：首次前台运行在会话时限内被 SIGTERM（rc=137，日志仅开头行，非产品失败；与上轮 AUDIT §0 同款）；改后台完整重跑 rc=0，以完整重跑为结论依据。
- **用例 29 检查 9 亲证**：日志 :428 `PASS 检查9 RBAC 四向 403 矩阵+judge_lite/pack 零 diff+judge.py 零 diff vs a-m4-2-signoff（SEC1 grep 判据）`；:447 用例 29 factory ops team roi 同含 `judge.py 零 diff vs ... a-m4-2-signoff`。判据本体在 `scripts/accept_a4_cpq.py:321-327`、`scripts/accept_a4_2.py:367-371`（`git_diff_empty("a-m4-2-signoff", "apps/service/judge.py")`）。
- 独立亲证（不依赖 gate）：`git diff a-m4-2-signoff HEAD -- apps/service/judge.py` = 0 行；基线/当前 judge.py SHA-256 逐字相同 = `9111ec9983c20a13402deb3a48b9a30689c80804cfae830c2a21056771405475`。

### 1.4 评测链（T11/0013 课三序列：run_eval → run_eval_factory → verify_traces 紧邻）

```
NO_PROXY='*' no_proxy='*' env -u PYTHONPATH .venv/bin/python scripts/run_eval.py
NO_PROXY='*' no_proxy='*' env -u PYTHONPATH .venv/bin/python scripts/run_eval_factory.py
NO_PROXY='*' no_proxy='*' env -u PYTHONPATH .venv/bin/python scripts/verify_traces.py
```

- `run_eval.py`：**passed=66/66**，J1 labels 21 全过，rc=0（`/tmp/sec1_fix1_evalB.log`）。
- `run_eval_factory.py`：**60/60**，三指标 = 引用正确率 100.00%（n=30）／拒答率 100.00%（n=30）／误拒率 0.00%（n=30），与基线逐值一致，rc=0（`/tmp/sec1_fix1_evalF.log`）。
- `verify_traces.py`（紧邻 runner）：**对账结论 OK（audit 240 行 / trace 60 行 / request_id 60 个，主 span 投影与审计序列逐元素相等）**，rc=0（`/tmp/sec1_fix1_verify.log`）。
- 三脚本串行紧邻执行，单一 rc 链记录 `/tmp/sec1_fix1_evalchain.rc` = EVALB_RC=0 / EVALF_RC=0 / VERIFY_RC=0。

### 1.5 守卫接线面探针快检

探针脚本为审计工具，不进仓库；路径 `/tmp/sec1_i1fix2_probes.py`（①②③）、`/tmp/sec1_i1fix1_probes.py`（⑨⑪），本轮原样复跑。

- **①否定/疑问/后退一步**：`"我不要退款"`/`"能退吗？"`/`"后退一步"` 三条均 http=200、`status=resolved`、`billable=False`、审计步序 `['received','judged','responded']`（零 refund 步）、answer 含转人工；`refunds before=0 after=0`（零写路径）。
- **②点名 SO-1-005**：http=200，answer 含 `SO-1-005`，refund 审计行 `detail.order_id=SO-1-005`、`status=executed`、`after_sales_id=AS-ebbb6e3ad2ec`。
- **③同单二次退款**：http=200、`status=escalated`、answer 含「已登记」、`executed=1→1`（零新 executed 行，duplicate 守卫生效）。
- → **①②③ PROBES=ALL_PASS（6/6）**，rc=0（`/tmp/sec1_fix1_probes_123.log`）。
- **⑨ svc quote:approve 硬拒**：svc 直调 `authorize(...,"quote:approve")=False`、混合白名单误配=False、approver 用户对照=True（不误伤）。
- **⑪ pack 三反题拒载 + 四包合规**：缺 `fallback_answer`／`fallback_status=resolved`／空 `keywords` 均拒载且报错含对应字段；四包 retail/digital3c/machining/maintenance 全合规。
- → **⑨⑪ PROBES=ALL_PASS（7/7）**，rc=0（`/tmp/sec1_fix1_probes_9_11.log`；脱离管道复核 rc=0）。

### 1.6 连带重算复核

```
NO_PROXY='*' no_proxy='*' env -u PYTHONPATH .venv/bin/python scripts/check_control_plane.py
NO_PROXY='*' no_proxy='*' env -u PYTHONPATH .venv/bin/python scripts/check_protected.py
```

- `check_control_plane.py`：`PASS control_plane 清单 90 个文件哈希全部一致`，rc=0。
- `check_protected.py`：`PASS protected 基线 119 个文件哈希一致；覆盖校验无漏登`，rc=0。
- 与 RETURN §8/§9 的"manifest/protected 连带重算"预期（90+119 PASS）一致；哈希类测试红信号经重算后转绿，符合取证环境说明。

### 1.7 移动纯度抽查（fa4e3f7 ↔ 0a6545d 逐段比对）

以 AST 提取符号定义块（`ast.FunctionDef`/`ast.Assign` 的 `lineno..end_lineno` 原文）做 SHA-256 逐字对拍：

| 符号 | fa4e3f7 chat.py | 0a6545d refund_guard.py | 逐字一致 |
|---|---|---|---|
| `_chat_refund_wiring` | 行 75-105（31 行） | 行 61-91（31 行） | ✅ sha `ea79151068bc6a6e` 相同 |
| `_refund_answer_for_order` | 行 203-219（17 行） | 行 94-110（17 行） | ✅ sha `c959d6fc2fc518e7` 相同 |
| `REFUND_BLOCKED_ORDER_STATUSES` | 行 224（1 行） | 行 115（1 行） | ✅ sha `04bbd21c3d0c913a` 相同 |
| `_refund_over_limit_precheck` | 行 227-268（42 行） | 行 118-159（42 行） | ✅ sha `1a18f84319322ea8` 相同 |
| `_refund_execute` | 行 307-336（30 行） | 行 162-191（30 行） | ✅ sha `7f1b230f4fe9bfd4` 相同 |

- **五符号合计 121 行剪切粘贴逐字零 diff**（纯移动，零逻辑变更）。
- **chat() 路由主体原位未动**：fa4e3f7 行 411-478 与 0a6545d 行 284-351 均 68 行，SHA-256 `47b8b00f4af0e362` 逐字相同；守卫调用链（`_refund_over_limit_precheck`/judged 落盘/S1 守卫复核/`_refund_execute`/`_meter_or_respond`/finalize）留在 chat.py，请求处理流程零改动。
- **顶层定义面对拍**：fa4e3f7 chat.py 顶层 17 个函数 → 0a6545d 仅少上述 4 个函数 + 1 个常量（下移），其余 12 函数 + chat() 原位保留；chat.py 回 import `_chat_refund_wiring`（供 `tests/test_chat_refund_wiring.py` 直调兼容，is 同对象由 pytest 覆盖）。
- **tests/ 零触碰**：`git show --name-only fa4e3f7` 与 `git show --name-only 0a6545d` 两份改动文件清单均不含 `tests/`；工作树 `apps/service/routers/chat.py`、`apps/service/refund_guard.py` 与 HEAD 零 diff。
- **cpq.py 断言保留**（i1-fix1）：T09 两组类型校验断言在场——`requirements` 非串写库前 422（cpq.py:123）、`actual_minutes` 非整数或 bool 422（cpq.py:373）；fa4e3f7 自身 diff 仅移除 `_QUICK_REFUSED`/`SEASON_MONTHS` 定义与遮蔽重复 `cpq_event`、改为 import，零断言删除。
- **红线核验**：`git diff a-m4-2-signoff HEAD -- scripts/check_health.py` = 空（阈值不动）、`-- apps/service/judge.py` = 空（judge 零 diff）、两 fix 零触碰 tests/ 与判据。

---

## 2. 残余风险（不阻塞，如实登记）

1. **check_health 未进 gate**（承接上轮 AUDIT §5 建议 3）：本轮 check_health rc=0 已闭环，但 `scripts/check_health.py:13-14` 自述"独立体检，不入 gate"，故 files_over_400 越限在 gate 29/29 全绿下仍需单独复跑才能发现（本次 Important-1 即因此漏过一轮）。属检查覆盖建议，不影响本次签收结论，建议后续纳入 gate 或 check_protected 基线。
2. **代理环境伪影依赖环境前缀**（承接 §0）：本机系统代理开启时 litellm 栈对 loopback 8001 黑洞导致模型轨 mock 超时（T11 D9 同款，非代码回归）。本次统一 NO_PROXY 净态取证；后续在代理开启环境直接复跑 pytest 首跑仍可能出现同类红，须以净态复跑或环境前缀为准，判定前先重算。
3. **生成物时间戳漂移**：`data/eval/.last_regression_state.json` 的 `generated_at` 随每次 run_eval 变动（本轮 `2026-11-21T18:29:45`→`2026-11-21T23:54:38`，其余哈希/thresholds/packs/cases/result 字段逐字未变），已复原；属预期生成物，非代码改动。
4. **话术/行号 Minor 两项**（承接上轮 AUDIT §4）：Minor-1（S1 审计形状措辞不一致）、Minor-2（S6 行号引用错位）为上轮一行登记项，不在 Important-1 修复范围，本轮未复现为回归，保持登记不修。

## 3. 签收门槛核对

| 门槛 | 要求 | 实测 | 判定 |
|---|---|---|---|
| Important 清零 | Important-1 双文件 ≤400 + files_over_400=0 | 396 / 351，rc=0，判据零 diff | ✅ |
| 全量回归全绿 | pytest + gate + run_eval + run_eval_factory + verify_traces | 939 passed / 29-29 / 66-66 / 60-60 / OK | ✅ |
| 红线 | 零断言删除、零行为变更、400 阈值不动、judge.py 零 diff | 断言保留、五符号逐字移动、判据/judge diff=0、tests 零触碰 | ✅ |
| 守卫接线面 | ①②③⑨⑪ | 6/6 + 7/7 ALL PASS | ✅ |
| 连带重算 | control_plane + protected | 90 + 119 PASS | ✅ |

**门槛全满足 → 结论：签收。**

---

## 4. 登记事实转录（不构成复审障碍）

1. **审计引用不完整**（CHANGE-PLAN-SEC1-I1-EXT-v1 ② / RETURN §8-§9 已登记）：上轮 `AUDIT.md` §3 Important-1 复现块仅引 `cpq.py` FAIL 行（405 行），原始日志 `/tmp/sec1_audit_health.log` 中 `chat.py` 478 行 FAIL 并存但未被引用。本复审据实转录该事实：引用遗漏属取证引用不完整，Important-1 判据本身（files_over_400>400 即 FAIL）成立，结论不受影响；复审已按扩展范围核验 cpq.py + chat.py 双文件 ≤400，均已达标。
2. **前台 gate SIGTERM 伪影**：本次 gate 首次前台运行在会话时限内被 SIGTERM（rc=137），后台完整重跑 rc=0，与上轮 AUDIT §0 同款；非产品失败，已以完整重跑取证。
3. **环境伪影与代理口径**：本机系统代理开启（`scutil --proxy` 三项 127.0.0.1）+ litellm 对 loopback 8001 黑洞 = 模型轨 mock 超时伪影（T11 D9 / 本批 i1-fix2 §9 已登记）；复跑统一 `NO_PROXY='*' no_proxy='*'` 前缀，代码零改动。
4. **生成物复原**：复跑前两仓库 git 干净；复跑后仅 `.last_regression_state.json` 的 `generated_at` 随 run_eval 变动，已 `git checkout --` 复原，两仓库复归干净、端口 0 监听。

---

**复审到此停止。结论：签收（PASS）。**
