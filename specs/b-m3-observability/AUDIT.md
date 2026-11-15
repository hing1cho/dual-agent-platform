# AUDIT.md — B M1 切片 3（B-S3 可观测真实化）审计

> 审计角色：只读审计 agent。不修改任何代码 / 不修任何问题 / 不改任何测试。
> 取证原则：结论基于对仓库的亲自取证，不采信 RETURN.md 任何结论。
> 取证时间：2026-11-15。
> 环境说明（重要）：本机 `Desktop` 目录受 macOS TCC 限制，sqlite 无法在仓库树内建库（`disk I/O error`，已实测 `/tmp` 与 `/Users/zuxing-mac/WorkBuddy/...` 可写、仓库树不可写），故需写库的验收脚本在仓库**字节一致副本**（`/tmp/audit_demo`：`git status` 干净、代码同源、未含任何交付物外改动）中运行；代码审阅直接读原始仓库。两者代码一致，结论等价。原始仓库只读、未被修改（仅清理了审计过程中我自建的 `__w*.db-journal` 污染文件，非交付物）。

---

## ① specs.md S1–S8 逐条核验（PASS/FAIL + 证据）

### S1 trace 记录生成（成功判定路径）
**PASS**
- 证据：
  - `cd demo && .venv/bin/python -m pytest tests/ -q` → `128 passed`。
  - 自写形状校验脚本对 `logs/trace.jsonl`（7 行）逐条核对：行级五键 `{ts,request_id,tenant_id,session_id,answer_source,spans}` 全部齐全；成功行恰 1 行；**主 span 投影 step 序列 == 审计 step 序列（7/7 request_id 全部逐元素相等）**；request_id 集合两侧相等（trace 7 == audit 7）。
  - `accept_observability` 检查1 PASS：`resolved 成功路径：恰 1 行 trace；主 span 投影=审计序列（received→judged→metered）`。
  - 422/404(E_TENANT_UNKNOWN) 不写 trace 亦不写审计（审计 0 行 / trace 0 行），见检查3。
- 代码位置：`apps/service/main.py`（chat 成功路径 Trace 构建与 flush 恰 1 行）、`base/audit/trace.py`。

### S2 判定依据回溯（judge 子 span）
**PASS**
- 证据：
  - 块对抗文本「我要退这个已拆封的商品」→ trace 含 `judge:block` 子 span `hit=true` `keyword="拆封"`、`judge:escalation` 子 span `hit=false`（不显示为命中）、`judged` 主 span `intent=null` + `pack_version`、末端 `responded`。
  - 单元测试 `tests/test_trace.py` 9/9 通过，含 `escalation_hit_stops` / `block_hit_keyword` / `intent_hit` / `fallback_terminal` / `escalation_beats_block`（四级顺序与命中即停均覆盖）。
  - **judge 判定逻辑零改动**：`git diff 6cd5b1b 476eb3b -- apps/service/judge.py` 仅新增 `hits` 返回字段，四级顺序 / `status` / `answer` 渲染语义逐字保留；`tests/test_judge.py` **不在** 27 个变更文件清单内（既有断言零改动）。
- 代码位置：`apps/service/judge.py`（hits 字段）、`apps/service/main.py`（span 映射）。

### S3 成本归因骨架（gateway span）
**PASS**
- 证据：形状校验脚本对全部成功行 gateway span 比对 C02 骨架：detail 逐字段 == `{mode:"rule_stand_in", model:null, degraded:false, degrade_reason:null, usage:{prompt_tokens:null, completion_tokens:null}, cost_cents:null}`（0 处偏差）；行级 `answer_source` 恒 `"rule_stand_in"`。
  - `accept_observability` 检查8 PASS。
- 代码位置：`apps/service/main.py`（`gateway:stand_in` span）。

### S4 denied 拒绝路径 trace
**PASS**
- 证据：`tests/test_trace_api.py::test_no_token_denied_trace_and_audit` 与 `::test_cross_tenant_session_denied_trace` PASS（401/403/E_CROSS_TENANT → 1 行 denied 审计 + 1 行 denied trace 单主 span，`tenant_id` 同步含 `null`）；成功路径无 denied span（`test_audit`/`test_middleware` 未改动仍全绿）。
  - `accept_observability` 检查4 PASS。
- 代码位置：`apps/service/main.py` `_log_denied`（旁并列 denied trace flush）。

### S5 trace ↔ 审计对账（verify_traces.py）
**PASS**
- 证据：`accept_observability` 检查6 PASS（exit 0，对账 `OK（audit 13 行 / trace 7 行 / request_id 7 个，主 span 投影与审计序列逐元素相等）`）；检查7 **篡改反向红亲自取证**：复制 `trace.jsonl`→删 1 行→`verify_traces --trace 副本` → `FAIL <req> trace 缺行`、退出码 1、定位被删 request_id。`scripts/verify_traces.py` 仅标准库、不 import 业务模块。
- 代码位置：`scripts/verify_traces.py`。

### S6 trace 查询端点
**PASS**
- 证据：`tests/test_trace_api.py` 末 4 项 PASS（`admin_1` 本租户 200 全 spans；`viewer_1` 本租户 200；`tenant2` 与不存在均 404 `E_CROSS_TENANT` 且响应体逐字节一致；`svc` 403）；跨租户/不存在均写 1 行 denied 审计。
  - `accept_observability` 检查5 PASS（`own=200 cross=404 missing=404 svc=403`）。
- 代码位置：`apps/service/main.py` `GET /api/trace/{request_id}`。

### S7 既有检查迁移（不削弱）
**PASS**
- 证据：全量 `pytest` 128 passed（`test_audit`/`test_judge`/`test_meter`/`test_middleware`/`pen_test_tenant` **只增不减，均未被修改，不在 27 个变更文件内**）；`accept_skeleton` 11/11、`accept_tenant` 8/8、`run_eval` 60/60 连跑两次全绿；`gate.sh` **16 项 ALL PASS**；`export_audit.py`/`verify_export.py` 未改动；审计 3 行不变式 / denied 1 行规则 / recompute 逻辑零改动；`check_network.py` 仅向 `ALLOWLIST_FILES` 集合 **+1 文件**（`accept_observability.py`），`SCAN_GLOB`/`MARKERS`/扫描语义未变（只增不减，铁律 6 不违反）。
- 代码位置：`scripts/gate.sh`（用例16）、`scripts/control_plane_manifest.txt`、`scripts/protected_baseline.txt`、`scripts/check_network.py`（白名单 +1）。

### S8 诚实矩阵与标注
**PASS**
- 证据：`IMPLEMENTATION_STATUS.md` 标题切片 3；F-06 行「已实现（Demo 薄层）」且边界逐条标注：无 Langfuse（C01 改判仅生产参考）/ 无哈希链（Demo 口径=append-only+对账）/ 无告警 /「检索片段+模型调用」回溯：检索待 F-03、模型调用待 B-S4；F-02 行「真实化于」改 B-S4；G3 行不变。矩阵 ≥5 行（F-01..F-13 共 13 行 + 平台 B/A + G1–G3）。抽查 F-06 行与代码实况一致（`base/audit/trace.py` / `scripts/verify_traces.py` / `scripts/accept_observability.py` / `base/audit/log.py` 均存在）。`README.md` 与 `IMPLEMENTATION_STATUS.md` 首部均含「合成演示数据 · 规则替身（非模型判定）· 只计量不收费」标注（铁律 1）。
- 代码位置：`IMPLEMENTATION_STATUS.md`、`README.md`。

---

## ② Critical 清单（三要素齐全）
无。

## ③ Important 清单（三要素齐全）
无。

## ④ Minor（一行一条）
- M1：`docs/process/G1-gate用例清单.md` 仍只记载用例 1–13，未增补用例 14/15/16（G2/G3/B-S3 新增）。`gate.sh` 已运行 16 项 ALL PASS，属计划会话文档登记职责的历史遗留（对应 RETURN D3），非检查语义问题；**不阻塞、不要求本切片修、不进复审**。

## ⑤ 建议区（不阻塞、本切片不修）
无。C01 已裁决 Langfuse 仅生产参考、不引入 Demo；哈希链 / 告警属范围外桩，诚实矩阵已如实标注。本切片范围外的新功能 / 换依赖 / 重构建议一律不收。

## ⑥ 结论
**Critical=0 且 Important=0，可提交用户签字。**

签字门槛满足：无 S 项 FAIL、无铁律（1–9）违反、无假绿灯（`judge` 判定逻辑与既有断言零改动、trace 形状严格符合 C02、verify_traces 篡改反向已亲自取证为红）。Minor = M1（文档登记类，不阻塞）。建议区为空。
