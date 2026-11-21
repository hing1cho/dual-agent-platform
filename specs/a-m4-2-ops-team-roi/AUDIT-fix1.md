# AUDIT-fix1 — A M4-2 批次复审（Critical-1 定向修复后）

> ⚠️ 合成演示数据 —— 本复审对象为 Demo 交付物，全部数字为合成演示口径。
> 复审 agent 只读：未写任何代码、未修任何问题、未改任何测试。全部取证以 `env -u PYTHONPATH` 执行；取证后已将 `data/eval/.last_regression_state.json`（run_eval 步骤 0 快照副作用，`generated_at` 时间戳）git checkout 还原，终态 git 干净（HEAD=4cc8ca6）、端口 8000/8001/8002 无 LISTEN 进程。
> 复审指令：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/handoffs/审计指令-a-m4-2-ops-team-roi.md` 复审段。必读件（上轮 AUDIT.md + 修复 commit 清单 + RETURN.md 修复段）已读；按复审段只核验上轮 Critical/Important 逐条 + 全量回归，不重新全量审计；新发现仅 Critical 且三要素齐全才受理。

## 1. 复审范围与取证环境说明（伪影定性，如实前置）

1. **PYTHONPATH shim**：自检 `PYTHONPATH=/Applications/WorkBuddy.app/.../sandbox-center-runtime-kit/shim`（agent 运行时注入；`.venv/bin/python` 3.15.2，带 shim 时 sys.path 含 shim 目录）。全部取证以 `env -u PYTHONPATH` 去除 shim 后执行，自检 `env -u` 后 sys.path 无 shim/sandbox 目录。**无 shim 影响**（与上轮审计一致）。
2. **代理环境伪影**：环境注入 `HTTP_PROXY/HTTPS_PROXY=http://127.0.0.1:55771`（端口与上轮的 62486 不同，属会话环境差异），`NO_PROXY=127.0.0.1,localhost,::1` 含 loopback。demo 零出站、mock 端点仅 127.0.0.1，未触发出站；如实登记，不计发现。
3. **serial / 净态 / 取证序列**：串行独占；取证前 lsof 8000/8001/8002 全空；git 工作树干净（HEAD=4cc8ca6=c1-fix1 修复 commit，父=0e4d6b1=上轮审计 HEAD）。取证序列纪律：`run_eval_factory` 连跑两次后**紧邻**执行 `verify_traces`（单条命令链，中间未插入任何其他取证命令），符合 0013 课三 + A M4-1 建议 1 模板固化。
4. **verify_traces 无假红**：按纪律紧邻 runnerB 执行，输出 `对账结论：OK（audit 240 行 / trace 60 行 / request_id 60 个，主 span 投影与审计序列逐元素相等）` rc=0，与上轮一致，不计发现。
5. **超时伪影**：首次前台跑 gate.sh 命中执行工具超时被 SIGTERM（Exit 137，日志仅 1 行起始行）——属工具超时伪影，非脚本失败；改后台任务重跑，10m29s 正常完成 rc=0。按 0009 伪影定性纪律先假设环境、净态复跑取证。

## 2. 上轮 Critical-1 逐条核验

**Critical-1（上轮：accept_a4_2.py 空跑、gate 第 29 项假绿灯）— 已解除（三要素逐条复跑通过）**

上轮三要素与复审实测对照：

| 上轮三要素 | 上轮实测（AUDIT.md） | 本轮复审实测 | 结论 |
|---|---|---|---|
| 违反条款 | specs.md S7 / tasks T08/T09 / 铁律 6 / gate 用例 29 | 同左（未变；复审不重新全量审计） | 条款面不变 |
| 可复现命令+输出 | `accept_a4_2.py` 两次 rc=0 但 stdout/stderr 全空、无 footer、无检查①–⑨；显式 `m.main()` 抛 `NameError: _flogin` | `env -u PYTHONPATH .venv/bin/python scripts/accept_a4_2.py` 连跑两次 **rc=0×2，各 18 行输出，检查①–⑨全 PASS，footer `共 9 项检查，9 项 PASS（期望 9）` + `验收结论：全部 PASS`**（`/tmp/am42_fix1_accept_1.log`、`_2.log`，两轮逐行一致） | 修复后真实执行，空跑假绿不复现 |
| 代码位置 | `scripts/accept_a4_2.py:371` 末尾缺 `__main__` 入口；七符号顶层零 import | `git show 4cc8ca6 -- scripts/accept_a4_2.py`：+11 行——第 50 行新增 `from scripts.accept_a4_2_lib import (_conn,_denied_count,_flogin,_handovers_of,_steps_of,_trace_row,git_diff_empty)`（对照 accept_a4_cpq.py:37 先例，符号实名=lib.py:30-70）；末尾 379-382 行新增 `if __name__ == "__main__": main()`（对照 accept_a4_cpq.py:332）。`git diff 1d32601 HEAD -- scripts/accept_a4_2.py` 现为 +11 行（上轮为空=缺陷在，现非空=已修复） | 两处 diff 与修复指令严格一致 |

**gate 第 29 项假绿同步解除**：`env -u PYTHONPATH bash scripts/gate.sh` rc=0，`ALL PASS（29 项用例）`，零 FAIL；第 29 项 `PASS 29 factory ops team roi acceptance`（日志第 444 行）之前含完整检查体——第 432–440 行检查①–⑨ 全 PASS，第 442 行 footer `共 9 项检查，9 项 PASS（期望 9）`、`验收结论：全部 PASS`（`/tmp/am42_fix1_gate.log`）。上轮"第 29 项仅一行 PASS 无检查体"的假绿形态不再成立。

**修复边界核验（零逻辑改动）**：`git show 4cc8ca6 --stat` = 2 文件（`scripts/accept_a4_2.py` +11、`specs/a-m4-2-ops-team-roi/RETURN.md` +16/-1），无第三文件；两处 diff 仅 import + 入口，检查①–⑨断言/期望值零触碰；M-1 lib 死入口保持未修（`git diff 0e4d6b1 HEAD -- scripts/accept_a4_2_lib.py` 空，符合 Minor 只登记不修纪律）。RETURN.md §1 第 5 项证据陈述已更正为真实口径（修复前空跑 rc=0 零输出=审计事实；修复后 9/9 真实输出为准），§9 修复段已建档——上轮建议区第 2 项已被修复批采纳。

## 3. 上轮 Important 逐条核验

上轮 AUDIT.md §③ Important = 无。本轮无 Important 项需核验。

## 4. 全量回归（零回归核验）

| 命令 | 本轮复审结果 |
|---|---|
| `.venv/bin/python -m pytest tests/ -q`（独立） | **877 passed in 412.93s，rc=0**（`/tmp/am42_fix1_pytest.log`）；gate 用例 1 内置另跑一次 877 passed in 418.68s |
| `bash scripts/gate.sh` | **ALL PASS（29 项用例），rc=0**（`/tmp/am42_fix1_gate.log`），零 FAIL，第 29 项含完整检查体 |
| `scripts/run_eval_factory.py`（连跑 ×2） | **两次 rc=0，各 60/60；三指标两轮逐行一致**：引用正确率 100% n=30 / 拒答率 100% n=30 / 误拒率 0% n=30（`/tmp/am42_fix1_factory_1.log`、`_2.log`） |
| `scripts/verify_traces.py`（紧邻 runnerB） | **rc=0，OK（audit 240 / trace 60 / rid 60，投影逐元素相等）**（`/tmp/am42_fix1_verify_traces.log`） |
| `scripts/run_eval.py`（B 主口径） | **rc=0，passed=60/60，eval 回归结论：全部 PASS**（`/tmp/am42_fix1_evalB.log`） |

全量回归与上轮审计口径一致，无回归。

## 5. 新发现（仅 Critical 且三要素齐全才受理）

按复审段"不重新全量审计；新发现仅 Critical 且三要素齐全才受理"——本轮定点核验范围内**无新 Critical**。上轮 Minor M-1 按纪律不进复审（只登记不修，已确认未触碰）。

## 6. 结论

**两态判定：PASS（复审通过）。** 上轮唯一 Critical-1（accept_a4_2.py 空跑假绿、S7 FAIL）经三要素逐条复跑已解除：accept 脚本真实执行 9/9 输出、gate 第 29 项检查体在场、两处 diff 严格限于 import + 入口（零逻辑改动）；Important 上轮即无、本轮无新增；全量回归（pytest 877 / gate 29 / run_eval_factory 60×2 / run_eval B 60 / verify_traces OK）零回归。签字门槛（Critical=0 且 Important=0）达成，可提请用户签字（tag `a-m4-2-signoff`）。

复审到此停止，不修复、不签字。
