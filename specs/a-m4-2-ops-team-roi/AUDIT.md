# AUDIT — A M4-2 批次（设备工单 + 报价小组 + ROI 看板）

> ⚠️ 合成演示数据 —— 本审计对象为 Demo 交付物，全部数字为合成演示口径。
> 审计 agent 只读：未写任何代码、未修任何问题、未改任何测试。取证用 `env -u PYTHONPATH` 全程执行；取证后已将 `data/eval/.last_regression_state.json`（run_eval 步骤 0 快照副作用）git checkout 还原，终态 git 干净（HEAD=0e4d6b1）、端口 8000/8001/8002 无 LISTEN 进程。
> 审计指令：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/handoffs/审计指令-a-m4-2-ops-team-roi.md`。必读件（AGENTS/CONSTRAINTS/specs 四件/CHANGE-PLAN-A4-2-v1/RETURN/IMPLEMENTATION_STATUS）只读、不采信其结论，全部亲自取证。

## 取证环境说明（伪影定性，如实前置）

1. **PYTHONPATH shim**：自检发现 `PYTHONPATH=/Applications/WorkBuddy.app/.../sandbox-center-runtime-kit/shim`（agent 运行时注入；`.venv/bin/python` 3.15.2，带 shim 时 `sys.path` 含 shim 目录）。按指令全部取证命令以 `env -u PYTHONPATH` 去除 shim 后执行，自检 `env -u` 后 `sys.path` 为 CLEAN、pytest 9.2.0/httpx 0.28.1 可导入。**无 shim 影响。**
2. **代理环境伪影**：环境注入 `HTTP(S)_PROXY=http://127.0.0.1:62486`（NO_PROXY 含 loopback）。与 RETURN.md D-T00-1 登记的 clash 伪影同族（端口不同，属执行会话环境差异），demo 零出站、mock 端点仅 127.0.0.1，未触发出站；如实登记，不计发现。
3. **serial / 净态 / 取证序列**：串行独占，取证前 lsof 8000/8001/8002 全空、无 LISTEN 进程、无第三方占用；git 工作树干净（HEAD=0e4d6b1）。取证序列纪律：`run_eval_factory` 连跑两次后**紧邻**执行 `verify_traces`（中间未插入任何取证命令），符合 0013 课三 + A M4-1 建议 1 模板固化。
4. **verify_traces 无假红**：本轮按纪律紧邻 runnerB 执行 `verify_traces`，输出 `对账结论：OK（audit 240 行 / trace 60 行 / request_id 60 个，主 span 投影与审计序列逐元素相等）` rc=0，与 RETURN 一致，**不计发现**。

## 取证命令与输出（在 demo/ 执行，全部亲自跑）

| 命令 | 结果 |
|---|---|
| `pytest tests/ -q` | **877 passed in 405.28s，rc=0** |
| `bash scripts/gate.sh` | **ALL PASS（29 项用例），rc=0**；日志 242 行 PASS；唯一含 "FAIL" 字样为第 354 行反向红预期描述文本（`篡改副本→FAIL`），非真实失败 |
| `accept_a4_2.py`（连跑两次） | **两次均 rc=0，但 stdout/stderr 全空、无 `共 N 项检查` footer、无检查①–⑨输出**（详见 Critical-1；RETURN 声称的 9/9 ×2 未复现） |
| `run_eval_factory.py`（连跑 ×2） | 两次 rc=0，各 60/60；三指标两轮逐行一致：引用正确率 100% n=30 / 拒答率 100% n=30 / 误拒率 0% n=30（request_id 每轮随机生成，属 runner 正常行为） |
| `run_eval.py`（B 主口径） | rc=0，passed=60/60，PASS 行 60 / FAIL 行 0，零回归 |
| `accept_skeleton.py` | rc=0，**11/11 PASS（期望 11）** |
| `verify_traces.py` | rc=0，OK（audit 240 / trace 60 / rid 60，投影逐元素相等），紧邻 runnerB |
| S1–S7 专项测试 7 文件 | **55 passed in 41.15s**（maintenance_pack/workorder/workorder_api/team/team_model/team_guard/roi） |
| 跨租户 absence：`test_factory_pen.py` | 9 passed |

## ① S1–S7 逐条核验

**S1 maintenance pack（F-13 异构再证）— PASS**。`.venv/bin/python` 亲测 `load_pack(maintenance.json, expect_platform=factory)` 返回 platform=factory / scenario=maintenance / pack_version=1.0.0 / synthetic=True / 设备 5 台 / 无 cost_model；E6 反题 `platform=service` 副本抛 `LoadError`（`tests/factory/test_factory_maintenance_pack.py:38/65/93` 强断言，含 `cost_model/rates/rate_card/params/pricing` 五词零命中）。控制面哈希由 gate 用例 10 `check_control_plane.py` 独立亲测 rc=0（不依赖空跑的 accept 检查①）；machining pack 对 `a-m4-1-signoff` 零 diff（git diff 空）。功能层无违反证据。

**S2 设备工单状态机（FR-A12）— PASS**。`apps/factory/workorder.py` 的 `transition_workorder` 纯函数穷举覆盖 4 状态×事件全组合（合法表+全部非法迁移抛 `IllegalTransition`），双步办结门反题（reported/diagnosed 直接 close_visit=IllegalTransition）与 MW- ID / 注入钟断言在场（`tests/factory/test_factory_workorder.py:42/64/66/71-78/83/115/185`）；API 六端点 + 拒答转补录 WO- 衔接见 workorder_api 测试；`grep -rn "datetime.now\|datetime.utcnow" apps/factory/ | wc -l`=**0**（时钟注入判据延续）。预测性维护经 maintenance 包 escalation 词转人工登记，未实现=spec 明示范围外。功能层无违反证据。

**S3 办结回填走治理（#4）— PASS**。`backfill`→`base.knowledge.store` 新版本 draft（metadata 含 equipment_id/fault_mode/source=workorder/wo_id）→既有 publish 端点治理链；路由面恰六端点无旁路 publish 路由；回填前检索不命中→publish 后命中双态由 `test_factory_workorder_api.py` 强断言承载。功能层无违反证据。（accept 检查③ 本应再亲测双态，但该脚本空跑——见 Critical-1；行为层仍由单测证明。）

**S4 报价小组编排（FR-A18）— PASS（功能层）**。四站顺序编排 + 难档 refused 终止（不给假数）+ draft 终点不签发 + 合规规则 pass/fail 权威 + TR- 前缀 run_id，经 `tests/factory/test_factory_team.py` 覆盖。`team_handover` 审计恰 3 行、五键恰集、session_id=null、trace 子 span `team:<role>`、主 span 投影==审计序列，经 team/team_guard 测试断言在场（契约 §6 第 12 例五键）。**铁律 7**：engineer token 调 issue=403（`test_team_draft_cannot_be_issued_by_engineer`），编排代码路径无 issue_quote 调用。**F-05**：`inspect.getsource(apps.factory.team.station_costing)` 实测核算段零 gateway/model_generate 引用（结构断言 + T09 反向红已验）。**双轨**：role prompt 在版本库 `apps/factory/roles/{analyzer,compliance}.md`（git ls-files 在册，非代码字符串）；`validate_features_json` / `validate_compliance` 规则校验器在场，model 输出经校验才入库；降级留痕 key_ref_unset / 402 / mock 200 三分支经 `test_factory_team_guard.py` + `test_factory_team_model.py` 12 用例全绿。真端点余额预检 401 key 无效→挂起登记降级 rule（变更单第 5 项授权范围，非缺陷）。功能层无违反证据。

**S5 ROI 看板（FR-A08）— PASS**。`apps/factory/roi.py` 四指标全重算（INQ→Q 配对、未签发窗口上限截尾样本单列、签发率同屏、采纳率零 diff 口径、拒答率 runtime 口径、知识命中率恒挂起），口径文档每指标带 definition/denominator/window/source。`tests/factory/test_factory_roi.py` 强断言：`test_knowledge_hit_rate_suspended_no_estimate`（status=suspended 且无 value/estimate 键）、`test_definitions_documented_per_metric`（四键齐 + refusal_rate definition 含 "#19" 两口径并记注明）、截尾/独立 SQL 复算对账误差 0。HTML string.Template 薄层 + 页首合成标注（check_labels PASS）。功能层无违反证据。

**S6 base v1.3.0 — PASS**。`base/__init__.py:17 __version__="1.3.0"`；`git diff a-m4-1-signoff -- base/tenants/rbac.py` 实测仅 admin / knowledge_engineer 两行加 `workorder:manage`（D-T01-1 用户拍板两行加），B 三角色行 agent/viewer/approver 字面零 diff；`tests/contract/{test_base_version,test_base_metadata}.py` 在场且全量 pytest 绿；冻结记录 v1.3 条目在 CHANGE-PLAN-A4-2-v1 授权链内。B 全量 `run_eval.py` 60/60 零回归。

**S7 gate 29 与通用 — FAIL**（详见 Critical-1）。子项分解：
- pytest 全量 877 passed / gate 29 ALL PASS ×1 亲测（RETURN 称 ×2，本轮单次复跑 rc=0）/ run_eval_factory 60/60 ×2 / run_eval 60/60 / 十一验收 11/11 / grep 三条（①②③ 均 =0）/ judge_lite/pack/B 消费面零 diff（git diff 空；RETURN 已登记）/ check_deps 零新增（gate 用例 8 PASS）/ 合成标注（gate 用例 3 PASS）/ check_doc_numbers 真值 29（单独复跑 **PASS**，白名单 7 文档对账一致）——**以上均 PASS**。
- **`scripts/accept_a4_2.py`（EXPECTED_CHECKS=9）空跑：两次 rc=0 但零输出、0 项检查执行、gate 第 29 项假绿——S7 核心验收判据不成立，判 FAIL。**

## ② Critical

**Critical-1 — `scripts/accept_a4_2.py` 验收脚本空跑，gate 第 29 项假绿灯（假绿灯；S7 FAIL；铁律 6"检查不许被削弱"违反）**

- **违反条款**：specs.md S7（`scripts/accept_a4_2.py` EXPECTED_CHECKS=9 应执行检查①–⑨）；tasks.md T08/T09（accept_a4_2 9 检查为出口判据）；AGENTS 铁律 6（改测试/门禁/删断言必须批准，"为变绿而关检查=事故"）；gate.sh 用例 29。
- **可复现命令 + 实际输出**（亲自跑，排除环境伪影）：
  - `env -u PYTHONPATH .venv/bin/python scripts/accept_a4_2.py` → `rc=0`，**stdout/stderr 全空**，无 `共 9 项检查，9 项 PASS（期望 9）` footer、无检查①–⑨任何输出。连跑两次一致。
  - 带 shim 同命令（伪影假设复跑）→ 同样 `rc=0` 零输出，排除 PYTHONPATH 伪影。
  - 对照：`accept_a4_cpq.py` / `accept_skeleton.py` 正常输出 `共 N 项检查…验收结论：全部 PASS`，gate 日志第 424 行 show `共 9 项检查，9 项 PASS（期望 9）`（属第 28 项 cpq），而第 29 项紧随其后仅 `PASS 29 factory ops team roi acceptance` 一行、无任何检查体输出。
  - RETURN 引用的终态证据 `/tmp/am42_t09_accept_r1.log`、`_r2.log` 实测各 **1 行 `ACCEPT1_RC=0`**，无 9/9 检查输出——与 RETURN.md "9/9 检查①–⑨ ×2 一致"的陈述不符。
  - 显式调用取证：`importlib` 载入后 `hasattr(m,'main')=True`，`m.main()` 立即抛 `NameError: name '_flogin' is not defined`（`scripts/accept_a4_2.py:64`）。
- **代码位置**：`scripts/accept_a4_2.py:371`（文件末尾 `finish()` 后**缺失** `if __name__ == "__main__": main()` 入口；对照 `scripts/accept_a4_cpq.py:332` 有该入口）；`scripts/accept_a4_2.py:64/65/94/200/203/206/227/230/249/279/349/355/358` 等处引用的 `_flogin`、`_handovers_of`、`_trace_row`、`_steps_of`、`_denied_count`、`_conn`、`git_diff_empty` 七个符号**顶层零 import**（均定义在 `scripts/accept_a4_2_lib.py`，主脚本未 `from scripts.accept_a4_2_lib import …`）。`git diff 1d32601 HEAD -- scripts/accept_a4_2.py` 为空——缺陷自 T08 引入 commit 即存在，T09a/b/T09 三次提交未修复。
- **定性**：`gate.sh:12-24` 的 `run()` 仅以 `rc==0` 判 PASS，脚本不执行任何 `check()`、`RESULTS` 为空也不触发 `finish()` 的 `assert len(RESULTS)==EXPECTED_CHECKS`，故空跑 rc=0 被判为 PASS。本批最核心的新验收门禁（S7 ①–⑨）从未真正执行，**假绿灯成立**。功能实现本身经 55 专项单测 + 877 全量单测证明无违反 S1–S6 的证据，但验收证据链断裂，按分级"Critical = S 任一 FAIL / 假绿灯"→ 阻塞必修。

## ③ Important

无。（未发现"有证据的真实缺陷但不违反 S/铁律"项。）

## ④ Minor

- M-1（一行登记，不修）：`scripts/accept_a4_2_lib.py` 末尾有 `if __name__ == "__main__": main()` 但模块未定义 `main()`（直接运行 NameError）；辅助库死入口，不影响 import 使用，与 Critical-1 同源（T08 拆分遗留）。

## ⑤ 建议区（spec 外，不计发现）

1. 工作区权威源 `docs/plan/阈值基线表-v0.1.md` 未含 #20/#21 行、`AGENTS.md` 文档地图第 119 行仍写 "gate.sh 现行 28 项"（工作区副本为 29）。按 0011 课二"工作区权威源不动 + 签收批回写义务"与 RETURN.md §4 登记，属计划会话签收批义务，非本批 spec 违反；建议签收时统一回写。
2. `RETURN.md` §1 出口判据表第 5 项（accept_a4_2 连跑两次 9/9）与终态日志实际内容（仅 rc 行）不符，建议修复批同步更正 RETURN 的证据陈述口径，避免后续审计误信。
3. 建议在 gate.sh `run()` 增加"验收脚本必须有 `共 N 项检查` footer"的输出非空哨兵（仅建议；本次不审门禁架构，且改动门禁须走变更单+用户批准）。

## ⑥ 结论

**Critical=1（假绿灯：accept_a4_2.py 空跑、S7 FAIL），未达签字门槛（要求 Critical=0 且 Important=0）——阻塞必修，不可提交用户签字。** 功能实现层（S1–S6）经全量 pytest 877 passed、55 专项单测、三条 grep 全 0、base v1.3.0 契约与 B 侧零回归、verify_traces OK 亲测无违反证据；但本批核心验收脚本空跑致 gate 第 29 项假绿，须按 Critical-1 修复（恢复 `from scripts.accept_a4_2_lib import …` 与 `__main__` 入口）并重跑 accept_a4_2 确认 9/9 真实输出后，另开会话走复审段（AUDIT-fix1.md）。审计到此停止，不修复、不复审。
