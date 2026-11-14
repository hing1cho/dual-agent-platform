# Design — 门禁批次 G1–G3 技术设计

> 执行者按本文件落地，不得自行变更契约；发现设计问题→停下报告（tasks.md 停止条件）。

## 1. 环境与前提

- 仓库=demo/（已存在，切片 1 已签收）；Python ≥3.10；依赖仍只有 fastapi/uvicorn/pytest（**本批次零新增第三方依赖**，全部标准库）。
- T-G0 先同步论证目录流程文件（AGENTS.md 铁律 1 新口径、当前阶段、总汇 §9 裁决版、契约 §6 denied、变更单与 INDEX）→ demo/ 对应位置，commit。**副本单向同步**：论证目录为权威源，整份覆盖（docs/solutions/0006）。
- G1 任务在切片 1 代码基线上执行；**G2/G3 任务的执行时点=切片 2 签收后**（proposal.md 执行顺序；T-G2-0/T-G3-0 各有前置确认步骤）。

## 2. gate.sh 结构（改造现有 C08 最小门禁，只增不减）

```
scripts/gate.sh
  第 1-4 步（现有，保留）：pytest 全量 / check_labels / check_secrets / accept_skeleton
  第 5 步：check_no_skip.py        # 用例 2：pytest 输出含 " skipped" 或 collected 0 条 → FAIL
  第 6 步：check_golden_deny.py    # 用例 5：.gitignore deny 规则 + 全仓 tracked 文件 0 命中
  第 7 步：check_pack_platform.py  # 用例 6：加载全部 packs 校验 platform（B 包必须 service）
  第 8 步：check_deps.py           # 用例 8：pip freeze diff + AST import 白名单扫描
  第 9 步：check_network.py        # 用例 9：出站调用点扫描（白名单外即 FAIL）
  第 10 步：check_control_plane.py # 用例 10：清单哈希重算
  第 11 步：check_ci_same_gate.py  # 用例 11：grep .github/workflows/ci.yml 必须调用 scripts/gate.sh
  第 12 步：check_protected.py     # 用例 12：受保护文件基线比对
  第 13 步：pytest tests/contract/ # 用例 13：消费者契约（并入 pytest 全量，单独打印用例号）
  第 14 步（G2 落地后）：run_eval.py # 第 14 检查项
  第 15 步（G3 落地后）：pytest tests/pen_test_tenant.py # 第 15 检查项
```

- 输出契约照《G1-gate用例清单》：`PASS/FAIL <用例号> <名称> <原因>`；结尾汇总；任一 FAIL → exit 1。
- 检查脚本全部只用标准库；check_labels 扫描范围扩展到全部 .md 交付物（C01）：仓库根 *.md + docs/**/*.md 首部/全文含「合成演示数据」的规则=**承载合成数据或演示口径的文档**（README.md、IMPLEMENTATION_STATUS.md 必查）；纯流程文档（PLAYBOOK/CONSTRAINTS/AGENTS/specs 四件等）不强制——规则与必查清单写在 check_labels.py 内并注释，防"全文档无差别 grep"误伤流程文件。
- **禁改既有 1-4 步语义**：T00 例外（pytest rc=5 视为 PASS）删除，改为 rc≠0 即 FAIL（A-2②）。

## 3. 反向验证机制（每用例必须能红）

- `scripts/negative_checks.sh`：按用例清单"反向验证"列，以**临时改动**喂坏样本（临时分支或改后还原，绝不 commit 坏样本），逐条记录输出到 RETURN.md。实现要点：坏样本注入后跑对应单条检查脚本，捕获 FAIL 退出码，然后 `git checkout -- <文件>` 还原；脚本最后 `git status --porcelain` 必须为空（还原完整性断言）。
- 用例 5 反向：在公开目录建 `data/eval_gold_private/seed.json`（假黄金集名）→ check_golden_deny FAIL → 删除。

## 4. CI 与 hook

- `.github/workflows/ci.yml`：`on: [push, pull_request]`；步骤=checkout → setup-python 3.12 → `pip install -r requirements.txt -r requirements-dev.txt` → `bash scripts/gate.sh`。**无第二套检查**。文件头注释注明：远端未配置前此 workflow 不运行；推送后自动生效。
- `scripts/hooks/pre-commit`：check_secrets + check_golden_deny（两脚本直接调用，秒级）；`git config core.hooksPath scripts/hooks` 写进 T-G1-8 与 README 说明；hook 头注释"本 hook 不替代 gate.sh，只做提交前快速拦截"。

## 5. 黄金集 deny（用例 6 前置：E4）

- deny 规则双保险：
  1. `.gitignore` 追加：`gold/`、`golden/`、`private-eval/`、`*黄金*`、`eval_gold_private/`（逐行，docs/solutions/0005 教训：列表型交付物必须逐行+领域工具验证生效）。
  2. `scripts/check_golden_deny.py`：对 `git ls-files` 全量比对 deny 模式（fnmatch），0 命中 PASS；同时校验 .gitignore 含 deny 行。
- 工具层 deny（agent 工具层拦截）在 Demo 无载体，登记为边界（不假装已做）。

## 6. 控制面哈希与防削弱基线（用例 10/12）

- `scripts/control_plane_manifest.txt`：每行 `<sha256>  <相对路径>`，初始清单=base/**/*.py、apps/service/main.py、apps/service/judge.py、apps/service/recompute.py、apps/service/packs/*.json（G1 执行时点登记）。**更新规则**：仅限对应切片 tasks 明确授权的任务（切片 2 会改 main/judge → 其 tasks 含"更新清单"任务）；更新 commit 信息必须含任务号。
- `scripts/protected_baseline.txt`：受保护文件清单+hash：tests/**、scripts/gate.sh、scripts/check_*.py、scripts/negative_checks.sh、scripts/control_plane_manifest.txt、scripts/protected_baseline.txt、docs/process/G1-gate用例清单.md、docs/process/G1-gate用例清单.md 引用的门禁阈值文档。更新规则同上（E8：改检查=口径变更，必须用户批准走变更单）。
- 两个 check 脚本逻辑：重算 sha256 比对；文件缺失=FAIL（不许静默跳过）。

## 7. 消费者契约（用例 13）

```
tests/contract/base_schema.py      # 契约 schema 常量（唯一口径）：审计五例 step→detail 键集、错误包络键集与 E_* 码、包 schema 必填槽位、判定四级顺序枚举
tests/contract/test_consumer_a.py  # 假消费者 A（制造）：用 config-only 薄包 fixture 断言包 schema + platform 字段校验拒绝 service 包 + 事件/错误 schema
tests/contract/test_consumer_b.py  # 假消费者 B（零售）：用 retail_aftersales.json 断言同一 schema + 四级判定顺序用例（复用现网 pack）
```

- fixture 的 A 侧薄包放 `tests/contract/fixtures/pack-service-thin.json`（platform="service"? A 产品 platform 应为独立值——底座 F-13 platform 字段按产品隔离；切片 1 只有 "service"。薄包 platform 取 `"manufacturing_config_only"`，仅用于契约测试断言 platform 校验机制，**不构成 A 产品代码**）。load_pack 校验只认 "service" → 该包被拒（E6 反向用例顺势覆盖）。

## 8. G2 仿真回归库

```
data/eval/gen_eval_set.py     # 固定 seed 生成 60 条 → data/eval/sessions.json（数组）；重跑逐字节一致（确定性）
data/eval/expected.json       # 期望快照：case_id → {status, answer_key_fragments, billable}；answer 断言用"关键片段+不含字段"（与 accept 检查 3b 同风格），不整串比对（模板渲染含 DB 字段，快照按种子库可整串比对——**取整串比对**，种子固定故完全确定）
data/eval/README.md           # 数据分层规则（S5）+ 合成口径 + 生成方法
scripts/run_eval.py           # 执行规则复用 accept_skeleton.py §9（步骤 0 重建种子+清空审计；自起自停；端口占用报错；try/finally；仅标准库）；重放/比对/报告（失败=case_id+request_id+diff）；EXPECTED_CASES=60 断言
```

- 60 条构成（gen_eval_set 内逐字表，生成器只做模板填充不得改变覆盖矩阵）：resolved(退款/物流/商品)×18、escalation×10、包级 block×10、unresolved×8、跨租户越权尝试×6（期望 404、不写审计——denied 生效后按切片 2 口径改期望）、空/超长文本×4、同文本异租户×4。**切片 2 未落地时越权用例期望=404**；G2 在切片 2 之后执行，期望按切片 2 契约（E_CROSS_TENANT 404 + denied 审计 1 行）编写。
- 失败定位：报告逐条 `FAIL case_id=<id> request_id=<rid> 期望... 实际...`；汇总打印 `passed=xx/60`。

## 9. G3 审计包导出与越权闸

- `scripts/export_audit.py`：标准库；输入 --tenant（必填）/--session（可选）；读 logs/audit.jsonl 过滤 tenant_id、读租户库 messages/sessions/billable_events、复制场景包文件、写 manifest（控制面哈希取自 control_plane_manifest.txt、pack semver 取 pack 文件 `version` 字段、`contract_version: "横切技术契约 v0.1 + CHANGE-PLAN-S2-ADJ-v1"`、coverage 如 S6）、recompute 复用 apps/service/recompute 逻辑（**允许 import 仓库模块；verify 脚本不允许**）。
- `scripts/verify_export.py`：只依赖标准库+导出包自身；四项校验（S6）；输出逐项 PASS/FAIL。
- `exports/` 加入 .gitignore（运行期产物）。
- `docs/retention-policy.md`：S7 内容，首部「合成演示数据」标注。
- gate.sh 第 15 项=pytest tests/pen_test_tenant.py（切片 2 交付的越权套件）；G3 任务含"确认套件存在且全绿，纳入 gate"。

## 10. 测试策略与依赖

- 本批次检查脚本本身不强制 TDD，但**反向验证（§3）是硬验收**——没有坏样本能红的门禁=未完成。
- 依赖白名单：零新增（标准库 + 既有 fastapi/uvicorn/pytest）。需要新依赖=停止条件⑤。

## 11. 桩替换/边界登记（诚实矩阵用）

| 边界 | 如实标注 |
|---|---|
| CI 实际运行 | 未运行（无远端），结构落地；推送后生效 |
| 工具层黄金集 deny（agent 工具层） | 未做（无载体），仅有 git 层双保险 |
| 审计包哈希链 | 未做（Demo 口径=append-only+对账，底座 F-06 行） |
| 审计包工具调用/人工覆写字段 | Demo 无此数据，manifest 显式标 not_present_in_demo |
| G2"变更触发" | Demo 形态=门禁常跑全量；文件级增量触发器不做 |
| 留存 6 个月 | 策略文档+手动清理承诺，无自动执行 |
