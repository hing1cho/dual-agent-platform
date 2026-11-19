# AUDIT — A M2 切片（知识管道行业化）

> ⚠️ 合成演示数据 —— 本审计属 Demo 交付物审计记录，被审对象为合成演示口径，不声称生产效果。
> 审计派发：用户亲自（`handoffs/审计指令-a-m2-knowledge.md`，A M2 排他窗口）。审计 agent 只读：不写代码、不修问题、不改测试。
> 项目根目录：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14`；产品仓库 `demo/`（审计期串行独占、端口净态）。
> 被审版本：`demo` HEAD=`4edae32`（T10 终态），基线 tag=`am1-signoff`（`c44c100`）。审计时间：2026-11-19。
> 审计范围白名单：① specs.md S1–S9；② AGENTS.md 铁律 1–9；③ tasks.md T00–T10 出口（含依赖白名单、commit 粒度、变更单义务）。发现资格三要素：a) 违反条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN.md 结论）；c) 代码位置（文件:行）。缺一→建议区。

## 0. 取证环境说明（诚实披露）

审计取证严格按指令"无沙箱隔离（PYTHONPATH 无 shim）+ 串行独占 + 净态"执行：

- **PYTHONPATH shim**：自检发现 `PYTHONPATH=/Applications/WorkBuddy.app/.../sandbox-center-runtime-kit/shim`（注入沙箱 shim）。依指令，`env | grep PYTHONPATH` 自检后，**全部取证命令一律 `env -u PYTHONPATH` 去除 shim 执行**（=无沙箱隔离），日志落 `/tmp/am2_audit_*.log`。此项为指令预期的环境伪影风险，已按规处置，**不计发现**。
- **首次 pytest 超时**：首跑 `pytest tests/ -q` 在工具默认 120s 超时被 SIGTERM（Exit 137），输出因管道缓冲丢失；非代码 FAIL。确认端口净态后以 600s 时限 + 日志落盘重跑 → `666 passed in 276.41s rc=0`。定性=取证工具时限伪影，**不计发现**。
- **串行独占与净态**：取证前 `lsof` 8000/8001/8002 三端口全 clean；五条基础命令与所有专项命令逐条串行执行，无并发；全程无残留服务进程。
- **一处 CLI 导入测试偶发 FAIL**：`test_factory_import.py::test_cli_import_end_to_end` 首跑 FAIL（`len(reports)==2`，期望 1），根因为报告文件名秒级时间戳的双写时序边界（见 §5 Minor M-3）。依"环境 FAIL 先按伪影假设净态复跑定性"纪律，串行复跑 4 次（单测 ×3 + 测试族 ×3）全绿；该项按分级规则归 Minor，详见 §5，**不阻塞**。

> 除 M-3 一行登记外，下文所有 PASS 证据均为无 shim、串行独占、净态复跑所得。

## 1. S1–S9 逐条审计（① 输出项）

### S1 底座 v1.1.0 升级（只加字段）— **PASS**
- 证据 a（版本）：`grep -n '"1.1.0"' base/__init__.py` → `9:__version__ = "1.1.0"`。
- 证据 b（契约测试）：`pytest tests/contract/ -q` → `15 passed rc=0`（9 既有 + 6 新 metadata 契约测）。
- 证据 c（只加字段）：`git diff am1-signoff HEAD -- base/knowledge/store.py` 实测仅新增 `metadata TEXT DEFAULT NULL` 列 + `_chunk_metadata()` json 序列化透传（非 dict/缺省=NULL）；`git diff am1-signoff HEAD -- base/judge.py apps/service/judge.py` → 空（判定主干零 diff）；B 侧测试文件（`test_knowledge.py`/`test_chunk.py`/`test_knowledge_search.py`/`test_injection_knowledge.py`/`test_consumer_a/b.py`/`accept_knowledge.py`/B 路由）diff --stat → 空（B 侧零改动）。
- 证据 d（冻结记录/变更单义务）：`docs/plan/底座v1.0冻结记录.md:62` v1.1.0 追加条目在场；变更单四项回归义务（两侧契约测试/全量 pytest/gate×2/run_eval×2）证据在 RETURN §3 与本审计 §2。
- 说明：`store.py` diff 另含 LEGAL 加 `process_card`（D-T06-1），单独定性见 §7，不构成本条 FAIL（S1 只约束"只加字段"的 metadata 槽位部分与 B 零回归，均满足）。

### S2 解析层（pdfplumber 单引擎）— **PASS**
- 证据：`pytest tests/factory/test_factory_parse.py -q` 随全量 666 passed 内，专项族退出 rc=0；`apps/factory/parse.py` 实现三件套（行锚定 `^键[：:]` + 标题排除清单 + 表格列头定位/同行换行取值）、`text_layer=False` 分支不抛不编造、效期止 ISO 校验缺失+warn；`grep` apps/factory 零网络字面量（check_network PASS，16 白名单文件内）。
- 字段集与 sources 溯源：`- sources 逐字段 page/line`，IMPLEMENTATION_STATUS.md:66 在场。

### S3 冻结样本集 — **PASS**
- 证据：目录 `data/factory/parse_samples/` 30 PDF + truth.json + manifest.json 在场；`manifest.json` 实测 `seed=20261119, total=30, fields_per_doc=7, layouts={kv:10,table:10,drawing:10}, synthetic:true, 标注=合成演示数据`；pdfplumber 抽取 `kv_00.pdf` 文本层实测含「合成演示数据」标注行；样本 diff=0 由 `accept_factory` 检查1 实测（两次生成逐字节一致）；子串碰撞对抗样本 kv_03=TK-2026-1538 登记于 EXECUTION-NOTES。

### S4 解析达标（≥90%，反向红亲测）— **PASS**
- 证据 a（达标断言）：`pytest tests/factory/test_factory_parse_acceptance.py -q` → `2 passed rc=0`；`accept_factory` 检查2 报告 `kv 70/70, table 70/70, drawing 70/70, 合计 210/210=100%`（各带 n 与耗时），阈值 ≥90%/分版式 ≥80% 双线，分母 210。
- 证据 b（反向红亲测，审计方独立执行）：进程内 `monkeypatch` 削弱 `_KV_LINE_RE` + 禁用 `_extract_from_table` → 实测 `accuracy=0.7143, drawing=10/70 → RED`；`importlib.reload` 还原后 `accuracy=1.0000 → GREEN`。`shasum -a 256 apps/factory/parse.py` 取证前后一致（`f90ff762...`），`git status --short apps/factory/parse.py` 空——判据非空转、工作树零改动。
- 阈值登记：阈值基线表 #18 provisional 在场（RETURN T05b）。

### S5 行业分块与元数据 — **PASS**
- 证据：`pytest tests/factory/test_factory_knowledge_ext.py -q` → `16 passed rc=0`（工序段切分/metadata 注入/缺省字段如实缺省/版本链回溯）；`doc_type=process_card` 合法化有判据（T06a 测试 14 测之一）。D-T06-1 定性见 §7。

### S6 工艺效期与工序级发布态（谓词下推）— **PASS**
- 证据 a（单语句结构）：`apps/factory/search.py:31-46` 的 `_SEARCH_SQL` 为单条 SELECT，WHERE 子句同句含 `knowledge_fts MATCH ?`（39 行）+ `d.status='published'`（39 行）+ `d.tenant_id=?`（40 行）+ `(e.valid_to IS NULL OR e.valid_to>=?)`（41 行）+ `json_extract(c.metadata,'$.process') IN (SELECT ... json_each(e.published_processes))`（42-44 行）——五类谓词全下推，无检索后过滤（F-03 硬验收）。
- 证据 b（行为级）：`test_factory_knowledge_ext.py` 16/16 含效期双边界时钟注入（止当日可见/次日零召回/恢复重见）、工序白名单子集过滤、缺省全工序、废止零召回、跨租户零泄漏；`accept_factory` 检查3/4/5 实测通过。

### S7 A 知识 API（RBAC=A M1 矩阵）— **PASS**
- 证据：`pytest tests/factory/test_factory_knowledge_api.py -q` → `13 passed rc=0`（JSON 直存/base64 上传解析/422 逐字段缺失报告/版本链/publish 带 published_processes/废止/检索引用/越权矩阵）；越权端点级穷举 `tests/...:309-343` 逐项断言 403 E_FORBIDDEN + denied 行数（approver manage/search/publish + 匿名，测试内恰 5 行；`accept_factory` 检查7 端点级 denied+3 实测）；404/422 零 denied（:172/:288），知识操作零审计常规行（:356）。D-T07-1 定性见 §7。

### S8 ERP/MES 导入 — **PASS**
- 证据：`pytest tests/factory/test_factory_import.py -q` 净态复跑 `10 passed rc=0`；`apps/factory/importers.py:36` `validate_row()` 单函数，`_read_csv`(:125) 与 `_read_xlsx`(:141) 双格式共用（:88 调用）；脏数据零入库 + per-row 行号报告 + stderr 告警（:118 前后）、dup skipped、dry-run 零入库；`accept_factory` 检查6 实测全过。报告文件秒级时间戳双写的 flaky 边界见 §5 M-3（Minor，不违反本条逐字要求）。

### S9 通用 — **PASS**
- 全量回归：`pytest tests/ -q` → `666 passed rc=0`（276.41s）。
- gate 26：`bash scripts/gate.sh` → `ALL PASS（26 项用例）rc=0`；`grep -c '^run ' scripts/gate.sh`=25 行 + 1 内联 pytest=26 项；G1 清单第 26 行在场、计数演进链末值=26；`check_doc_numbers` gate 内 PASS（真值 specs=15/变更单=13/复利=11/test=57/gate=26，白名单 7 文档对账一致）。
- 主口径：`run_eval.py` → `passed=60/60 rc=0`；十一验收 `accept_skeleton.py` → `11/11 rc=0`；`accept_factory.py` 连跑两次 → 各 `9/9 rc=0`（输出仅一处 jieba 加载耗时 0.477/0.478s 计时噪声，非语义差异）。
- 三条 grep 判据（A M1 建议区 1 修正落地，分三条扫描）：①`grep -rn "datetime.now\|datetime.utcnow" apps/factory/ | wc -l`=**0**；②`grep -rn "apps\.service" apps/factory/ | wc -l`=**0**；③`grep -rn "import apps\|from apps" base/ | wc -l`=**0**。
- check_* 家族：`check_secrets`/`check_network`/`check_deps`/`check_labels`/`check_no_skip`/`check_health` 逐条 rc=0，全 PASS；`check_health files_over_400=0`（185 个 .py）。

## 2. 基础取证命令汇总（亲自跑）

| 命令（demo/，`env -u PYTHONPATH`） | 实际输出 | rc |
|---|---|---|
| `.venv/bin/python -m pytest tests/ -q` | 666 passed in 276.41s | 0 |
| `bash scripts/gate.sh` | ALL PASS（26 项用例） | 0 |
| `.venv/bin/python scripts/accept_factory.py` ×2 | 各 9/9（计时行 1 处噪声） | 0 / 0 |
| `.venv/bin/python scripts/run_eval.py` | passed=60/60 | 0 |
| `.venv/bin/python scripts/accept_skeleton.py` | 11/11（共 11 项，期望 11） | 0 |

## 3. Critical 清单（②）

**无（Critical=0）。**

## 4. Important 清单（③）

**无（Important=0）。**

## 5. Minor（④，一行一条）

- **M-1** `base/knowledge/store.py:41` LEGAL 加 `process_card` 枚举值——S5 逐字授权（用户随 spec 批准）+0007 判定式四要件（同类先例 A M1 D-T05-2 ∧ 只增不减 ∧ 一行可回滚 ∧ RETURN §4 D-T06-1 申报），B 侧路由自有字面校验不变=隔离保持、零回归；仅变更单 CHANGE-PLAN-A2-BASE-v1「变更内容」四项未逐字列此项=口径账实不一致，登记不修（定性详见 §7）。
- **M-2** `specs/a-m2-knowledge/specs.md:67` S7 括注「knowledge:search=knowledge_engineer/approver/admin_f1」与 A M1 签收矩阵事实（approver 无 knowledge:search，见 `rbac.py`/`test_factory_rbac` EXPECTED_A 逐字）冲突——执行侧按 S7 正文控制口径「RBAC=A M1 矩阵」执行、矩阵行为零改动；spec 文本括注需用户裁决修订（定性详见 §7）。
- **M-3** `apps/factory/importers.py:70` `_write_report` 秒级时间戳 + `:118`/`:206` 单次 CLI 双写报告——跨秒边界时 `tests/factory/test_factory_import.py:186` 报告计数断言偶发 FAIL（首跑 `len(reports)==2`），净态复跑 4/4 绿、产品行为（报告在场/脏数据零入库）始终正确；属测试时序脆弱性，不违反 S8 逐字要求，登记不修。

## 6. 建议区（⑤，不阻塞、本切片不修、不构成发现）

- 建议 1（对应 M-1）：在 `CHANGE-PLAN-A2-BASE-v1`「变更内容」补登第 5 项（LEGAL 加 process_card），或在 RETURN 冻结记录中明示该行=变更单清单遗漏补记，保持口径账实一致；本切片不修。
- 建议 2（对应 M-2）：由用户在 spec 文本层裁决——二选一：①将 S7 括注改为「knowledge_engineer/admin_f1」（与 A M1 矩阵一致）；②若确需授予 approver `knowledge:search`，则走变更单授权并同步 `rbac.py`/`test_factory_rbac` 矩阵。执行侧选择①的行为口径，矩阵零改动。
- 建议 3（对应 M-3）：将报告文件名时间戳提升至毫秒（或在 CLI 聚合路径只保留一份最终报告），并把 `test_cli_import_end_to_end` 断言改为「≥1 份且含聚合报告」以消除秒边界 flaky；属测试稳健性优化，spec 未规定报告文件数。
- 建议 4（`accept_factory.py` 两次输出）：jieba 加载耗时行（0.477/0.478s）为非确定性字段，如需逐字节幂等可在报告中省略耗时行；纯建议、不构成发现。

## 7. 偏差/设计裁定逐条定性（响应 RETURN §4「审计逐条定性」）

### D-T06-1（base store LEGAL 加 `process_card`）— **定性：不违反授权，降为 Minor（M-1）**

- 三要素核验：a) 违反条款编号——无。S5 逐字要求 `doc_type=process_card`，本实现**满足** S5；CHANGE-PLAN-A2-BASE-v1 的 stop_condition ②（"发现需删/改既有列语义才能实现→停机"）实测不触发：LEGAL 为**只增不减**的枚举集合，未删改任何既有值（faq/policy 保留），B 路由 `apps/service/routers/knowledge.py` 自有 `("faq","policy")` 字面校验未变，B 域 API 不收 process_card，隔离保持；契约测试 15/15 + 全量 666 + gate 26 + run_eval 60/60 全绿=B 侧零回归有据。
- b/c) 代码位置 `base/knowledge/store.py:41`（`LEGAL = {"faq", "policy", "process_card"}`），diff 实测只增一行。
- 授权链：用户随 spec 批准的 S5 逐字 + 0007 判定式四要件（同类先例 A M1 D-T05-2 ∧ 只增不减 ∧ 一行回滚 ∧ RETURN §4 申报）齐备。缺的仅是变更单「变更内容」四项的逐字登记——属口径账实不一致，非越权、非铁律违反。
- 结论：不构成 Critical（无 S FAIL/铁律违反/假绿灯/B 侧破坏），不构成 Important（无功能缺陷、无回归）；定为 Minor M-1 + 建议 1。

### D-T07-1（S7 括注 RBAC 与 A M1 矩阵文本冲突）— **定性：spec 内部文本冲突，降为 Minor（M-2），行为口径正确**

- 三要素核验：a) 违反条款编号——无。S7 标题括注写 search=三角色（含 approver），但 S7 同条正文明确「RBAC=A M1 矩阵」，且 proposal「矩阵已在 A M1 授予」与 A M1 签收事实（`rbac.py`/`test_factory_rbac` EXPECTED_A：approver 无 knowledge:search）冲突。执行侧选择**正文控制口径**（矩阵= A M1 事实），approver search/publish=403+denied，矩阵行为零改动。
- b/c) 可复现：`pytest tests/factory/test_factory_knowledge_api.py::test_rbac_matrix_endpoint_exhaustive -q` 通过（该族 13/13 内端点级穷举）；代码位置 `specs/a-m2-knowledge/specs.md:67`（括注）、`base/tenants/rbac.py`（矩阵真值）。
- 判断：这是 spec 文本内部矛盾，无论执行侧选哪个口径都无法同时满足两处表述；选正文（=A M1 已签收矩阵）避免了改动已签收矩阵的更严重后果（那才会触发"改检查需用户批准"铁律 6）。行为与 A M1 矩阵一致、与 S7 正文一致，无功能缺陷、无越权。
- 结论：不构成 Critical/Important；定为 Minor M-2 + 建议 2（需用户裁决改哪处文本）。

### 其余偏差登记（RETURN §4 D-B1/D-T01-1…D-T09-3 共 15 项）— **定性：接受，不构成发现**

- 逐项核对均属执行侧自家新测/新脚本修正、事实集合口径、0013 课授权严格化同步、探针取证后修正，无一项违反 S1–S9/铁律 1–9/tasks 出口；与 A M1 审计「9 偏差全接受」同口径处理。其中 D-T09-1（docstring 判据字面量指代化×4）为 A M1 总汇 §8 教训②的再次自纠，方向正确。

## 8. 结论（⑥，两态之一）

**Critical=0 且 Important=0，可提交用户签字。**

- 三处 Minor（M-1/M-2/M-3）均一行登记，不展开、不修、不进复审；M-1/M-2 的用户裁决项已在建议区给出二选一方案。
- 审计写作完成即停止，不修复、不复审。若用户采纳建议 1/2 产生代码或 spec 文本变更，另开复审会话按审计指令「复审段」执行。
