# Tasks — 门禁批次 G1–G3 任务清单（初级工程师标准）

> 执行纪律：按序执行，每任务一 commit（信息格式 `TGx: 标题`）。
> **执行时点**：T-G0 与 T-G1-* 在切片 1 签收后立即执行；**T-G2-* 与 T-G3-* 在切片 2 签收后执行**（specs/gates-g1-g3/proposal.md 执行顺序）。分两次派发，RETURN 分两份：`demo/specs/gates-g1-g3/RETURN-g1.md`、`demo/specs/gates-g1-g3/RETURN-g2g3.md`。
> **停止条件（任一触发即停，写报告交回，不许即兴发挥）**：① Python<3.10 或依赖装不上；② spec/design 歧义或矛盾；③ 需要改契约/阈值/检查期望才能继续；④ 反向验证喂坏样本后对应检查不红；⑤ 发现必须引入清单外依赖。
> **范围纪律**：只做本清单。不新增第三方依赖、不做切片 2 的身份模型、不动 spike-m0。
> 路径约定：`仓库`=论证目录/demo；任务内相对路径一律相对仓库根，命令从仓库根执行。

---

## T-G0 文档同步（副本单向同步，docs/solutions/0006）

1. 从论证目录整份覆盖到仓库：`AGENTS.md`、`docs/process/注意事项与技巧总汇.md`、`docs/process/CHANGE-PLAN-S2-ADJ-v1.md`、`docs/process/CHANGE-INDEX.md`、`docs/plan/横切技术契约-v0.1.md`、`docs/process/G1-gate用例清单.md`、`docs/solutions/0006-副本漂移回同步.md`、`specs/gates-g1-g3/` 四件、`handoffs/`（本批次一对指令）。**覆盖后 diff 论证目录副本=0**。
2. 仓库 `AGENTS.md` 仅改两处：①「当前阶段」段替换为："**已开工（2026-11-14）。切片 1 已签收（2026-11-15）。当前：门禁批次 G1 执行中（specs/gates-g1-g3/）；G1 未落地前切片 2 不得派发执行；G2/G3 排切片 2 签收后（顺序理由见 specs/gates-g1-g3/proposal.md）。**"；②「命令」段追加：`bash scripts/gate.sh`（统一门禁 13 项）。其余一字不改。
3. 验证：`diff /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/docs/process/注意事项与技巧总汇.md docs/process/注意事项与技巧总汇.md` → 空。
4. commit `TG0: 流程文档同步（G1 批次基线）`。

## T-G1-1 gate.sh 改造 + 无 skip/空收集检查（用例 1/2）

1. 写 `scripts/check_no_skip.py`（标准库）：参数接收 pytest 输出或自行调 `.venv/bin/python -m pytest tests/ -q --collect-only`；`collected 0 items` 或输出含 " skipped" → print FAIL + exit 1；否则 PASS exit 0。
2. 改 `scripts/gate.sh`：在既有第 1-4 步后追加第 5 步 check_no_skip；**删除 T00 例外**（pytest rc=5 视为 PASS 的分支），pytest rc≠0 即 FAIL；输出格式统一 `PASS/FAIL <用例号> <名称>`（用例 1=pytest、用例 2=no-skip、用例 3=labels、用例 4=secrets、用例 7=accept——既有四步补齐用例号）。
3. 验证：`bash scripts/gate.sh` → 既有 5 步全 PASS exit 0；临时给任一测试加 `@pytest.mark.skip` → 用例 2 FAIL → 还原后 PASS（还原后 `git status --porcelain` 干净）。
4. commit `TG1-1: gate.sh 统一编号+无skip检查（用例1/2）`。

## T-G1-2 黄金集 deny（用例 5）

1. `.gitignore` **逐行追加**：`gold/`、`golden/`、`private-eval/`、`eval_gold_private/`、`*黄金*`（solutions/0005：列表型交付物逐行+工具验证）。
2. 写 `scripts/check_golden_deny.py`（fnmatch + subprocess 调 `git ls-files`）：tracked 文件命中任一 deny 模式 → FAIL（列出文件）；`.gitignore` 缺 deny 行 → FAIL；否则 PASS。
3. 验证：`mkdir -p data/eval_gold_private && echo x > data/eval_gold_private/seed.json && git add -f data/eval_gold_private/seed.json` → check FAIL → `git rm -f --cached` + 删目录 → PASS；`git check-ignore -v data/eval_gold_private/seed.json` 命中。
4. commit `TG1-2: 黄金集deny规则+检查（用例5）`。

## T-G1-3 合成标注扩展 .md（用例 3，C01）

1. `README.md` 第 1 行标题后加一行：`> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费`；`IMPLEMENTATION_STATUS.md` 顶部同样加标注行。
2. 改 `scripts/check_labels.py`：扫描范围扩展——必查 `README.md`、`IMPLEMENTATION_STATUS.md`；流程类文档（PLAYBOOK/CONSTRAINTS/AGENTS/specs/handoffs/docs/plan|process|product 等）**不进扫描清单**（在脚本内以显式排除清单注释说明，防误伤）；目标缺失 → PASS 注明"尚未生成"。
3. 验证：gate 用例 3 PASS；临时删 README 标注行 → FAIL → 还原。
4. commit `TG1-3: 合成标注扩展.md交付物（用例3，C01）`。

## T-G1-4 包混装校验（用例 6）

1. 写 `scripts/check_pack_platform.py`：遍历 `apps/service/packs/*.json`，逐个 `json.load` 后断言 `platform=="service"`（与 judge.load_pack 同规则），全过 PASS；发现非 service platform 或缺 platform 字段 → FAIL。
2. 验证：PASS；临时把 retail_aftersales.json 的 platform 改 "manufacturing" → FAIL → 还原。
3. commit `TG1-4: 包platform校验（用例6）`。

## T-G1-5 依赖锁定 + 出站扫描（用例 8/9）

1. 写 `scripts/check_deps.py`：`.venv/bin/pip freeze` 与 `requirements.lock.txt` diff≠0 → FAIL；AST 扫描 `apps/ base/ tests/ scripts/` 全部 .py 的顶层 import，白名单=标准库+fastapi+uvicorn+pytest，白名单外 import → FAIL（列出文件:行）。
2. 写 `scripts/check_network.py`：文本扫描上述目录 .py 中 `requests`、`httpx`、`socket.`、`urllib.request`、`http.client` 调用点；白名单文件=`scripts/accept_skeleton.py`（127.0.0.1 自起自停）与 `scripts/run_eval.py`（G2 前不存在，白名单先行登记）【prose 同步 2026-11-15：实际白名单 4 文件，切片 2 T13 授权增登记 `scripts/accept_tenant.py`、`tests/helpers.py`（同类 127.0.0.1 探针/重放），见 SIGNOFF-g2g3 Minor#1】；白名单外出站点 → FAIL。
3. 验证：双 PASS；临时建 `import requests` 的文件 → 各自 FAIL → 还原。
4. commit `TG1-5: 依赖锁定+出站扫描（用例8/9）`。

## T-G1-6 控制面哈希清单（用例 10）

1. 生成 `scripts/control_plane_manifest.txt`：对 `base/`（递归 .py）、`apps/service/main.py`、`apps/service/judge.py`、`apps/service/recompute.py`、`apps/service/packs/*.json` 逐文件 `sha256sum`（macOS 用 `shasum -a 256`），格式 `<hash>  <相对路径>`。
2. 写 `scripts/check_control_plane.py`：重算比对，全部一致 PASS；不一致/文件缺失 → FAIL（列出差异）。
3. 验证：PASS；临时改 judge.py 一行 → FAIL → 还原 PASS。**更新规则**写进脚本 docstring：仅限切片 tasks 明确授权的任务更新清单。
4. commit `TG1-6: 控制面哈希清单（用例10）`。

## T-G1-7 检查文件防削弱基线（用例 12）

1. 生成 `scripts/protected_baseline.txt`：受保护清单=`tests/**`、`scripts/gate.sh`、`scripts/check_*.py`、`scripts/negative_checks.sh`、`scripts/control_plane_manifest.txt`、`scripts/protected_baseline.txt`、`docs/process/G1-gate用例清单.md`，逐文件 sha256。
2. 写 `scripts/check_protected.py`：比对 blob hash，不一致/缺失 → FAIL；docstring 注明更新规则（E8：改检查=口径变更，用户批准走变更单后方可更新基线）。
3. 验证：PASS；临时改 tests/test_judge.py 一行 → FAIL → 还原。
4. commit `TG1-7: 防削弱基线（用例12）`。

## T-G1-8 CI 同脚本 + pre-commit hook（用例 11 + E3）

1. 写 `.github/workflows/ci.yml`：`on: [push, pull_request]`；python 3.12；`pip install -r requirements.txt -r requirements-dev.txt`；`bash scripts/gate.sh`。头注释："与本地同一门禁脚本（E8）；远端未配置前不运行"。
2. 写 `scripts/hooks/pre-commit`（chmod +x）：调 check_secrets.py + check_golden_deny.py，任一 FAIL → 拒绝 commit；头注释"快速拦截，不替代 gate.sh"。执行 `git config core.hooksPath scripts/hooks`。
3. 写 `scripts/check_ci_same_gate.py`：grep ci.yml 含 `scripts/gate.sh` → PASS，否则 FAIL。
4. 验证：`echo "api_key=test" > /tmp/x.py && git add -f /tmp/x.py 不可行（仓外）——改在仓库根建临时文件 `zz_tmp_key.py` 内容 `api_key="test"`，`git add zz_tmp_key.py && git commit -m "t"` → 被拒 → `git reset` + 删文件；`bash scripts/gate.sh` 用例 11 PASS。
5. commit `TG1-8: CI同脚本+pre-commit hook（用例11）`。

## T-G1-9 消费者契约最小形态（用例 13，D3）

1. 写 `tests/contract/base_schema.py`：契约常量（唯一口径，禁止两处复制）——AUDIT_STEPS 五例及各 detail 键集（denied=error_code/reason，含 CHANGE-PLAN-S2-ADJ-v1 C02）、ERROR_ENVELOPE 键集与 E_* 码表（契约 §2 八码）、PACK_REQUIRED_KEYS（platform/scenario/escalation_keywords/escalation_answer/block_keywords/block_answer/intents[].name|keywords|answer_template/fallback_status/fallback_answer）、JUDGE_ORDER=["escalation","block","intent","fallback"]。
2. 写 `tests/contract/test_consumer_b.py`（假消费者 B）：加载 `apps/service/packs/retail_aftersales.json` 断言 PACK_REQUIRED_KEYS 全在；assert judge 四级顺序与 JUDGE_ORDER 一致（读 judge.py 源码或以行为用例断言：escalation 词+block 词并存→escalation_answer；仅 block 词→block_answer）——行为断言优先。
3. 写 `tests/contract/fixtures/pack-service-thin.json`（platform="manufacturing_config_only"，最小槽位）+ `tests/contract/test_consumer_a.py`（假消费者 A）：断言 load_pack 对该包**拒载**（ValueError，E6 机制）；断言 AUDIT_STEPS/ERROR_ENVELOPE schema 常量与 base_schema 一致（import 同源，防复制）。
4. 验证：`.venv/bin/python -m pytest tests/contract/ -q` 全绿；临时把 base_schema 的 PACK_REQUIRED_KEYS 删一个键 → test_consumer_b FAIL → 还原。
5. commit `TG1-9: 消费者契约最小形态（用例13，D3）`。

## T-G1-10 反向验证与 G1 收尾

1. 写 `scripts/negative_checks.sh`（chmod +x）：按 design §3 对用例 1–13 逐条喂坏样本→捕获 FAIL→还原；结尾断言 `git status --porcelain` 为空。跳过结构检查（用例 11 反向=无，标注 N/A）。
2. 运行 `bash scripts/negative_checks.sh` → 13 条反向结果全记录（12 FAIL 捕获 + 1 N/A）。
3. 全量：`bash scripts/gate.sh` → 13 项全 PASS exit 0；`git status --porcelain` 干净。
4. 写 `demo/specs/gates-g1-g3/RETURN-g1.md`：逐任务 {改动文件, 验证命令, 输出摘要, commit hash} + 反向验证 13 条输出 + gate.sh 完整输出。
5. commit `TG1-10: G1 反向验证+收尾`。**停止，交回。**

---

## T-G2-0 前置确认（切片 2 签收后执行）

1. 确认 `specs/b-m2-tenant-isolation/SIGNOFF.md` 存在（切片 2 已签收）；确认 `tests/pen_test_tenant.py` 存在且全绿。不满足 → 停（停止条件②）。
2. 同步文档（同 T-G0 清单，若有更新）。**授权基线更新**：`docs/process/G1-gate用例清单.md` 若有更新（2026-11-15 已在权威源修正"12→13 条"计数矛盾，AUDIT-g1 Minor #1），随本任务整份覆盖入仓并重算 `scripts/protected_baseline.txt` 中该文件条目（E8 授权路径：本条即授权，commit 须含任务号 TG2-0）。
3. commit `TG2-0: G2 基线确认与文档同步`。

## T-G2-1 eval 用例生成器（≥50 条）

1. 写 `data/eval/gen_eval_set.py`：固定 `random.seed(20261115)`，按 design §8 覆盖矩阵逐字生成 60 条 → `data/eval/sessions.json`（含 case_id/tenant/text/expected_status）；文件头注释"合成演示数据"。
2. 验证：运行两次 `sha256` 一致（确定性）；`python3 -c` 断言 len==60、覆盖矩阵计数。
3. commit `TG2-1: eval用例生成器60条`。

## T-G2-2 期望快照

1. 写 `data/eval/expected.json`：case_id → {expected_status, expected_answer（整串，按种子库确定渲染）, expected_billable, expected_audit_steps}；越权类 case 按**切片 2 契约**（E_CROSS_TENANT 404 + denied 审计 1 行）。
2. 生成方式：可先手写 10 条+脚本按种子库推演其余 50 条，逐条人工复核抽样 ≥10 条。
3. commit `TG2-2: eval期望快照`。

## T-G2-3 重放 runner

1. 写 `scripts/run_eval.py`：执行规则照 accept_skeleton.py（步骤 0 重建种子+清空审计；sys.executable -m uvicorn；health 轮询 10s；端口占用报错；try/finally；仅标准库）；带鉴权重放（切片 2 契约：先登录取 token）；逐条比对 expected（status/answer/billable/audit 行数与 denied 行）；失败逐条打印 `FAIL case_id=<id> request_id=<rid> 期望... 实际...`；结尾断言 passed==EXPECTED_CASES(60)；全过 exit 0。
2. 验证：全 PASS；改坏 expected.json 一条 → FAIL 且输出含 case_id → 还原。
3. commit `TG2-3: eval重放runner`。

## T-G2-4 纳入门禁 + 文档

1. gate.sh 追加第 14 检查项（用例号 14=eval 回归）。
2. 写 `data/eval/README.md`：数据分层规则（specs.md S5）、合成口径、生成/重放命令。首部"合成演示数据"。
3. 全量 `bash scripts/gate.sh` 14 项 PASS；negative_checks 补用例 14 反向（改坏快照→红）。
4. 写 `demo/specs/gates-g1-g3/RETURN-g2g3.md`（G2 部分）。commit `TG2-4: eval纳入门禁`。

---

## T-G3-0 前置确认（同 T-G2-0 时点或其后）

1. 确认切片 2 已签收、pen 套件在位。commit `TG3-0: G3 基线确认`（无代码改动则与 T-G2-4 后连续提交亦可，保持一任务一 commit）。

## T-G3-1 审计包导出

1. 写 `scripts/export_audit.py`（标准库；--tenant 必填、--session 可选）：产出 `exports/audit-<tenant>-<ts>/`（audit.jsonl 过滤副本、messages.json、pack_snapshot/ 场景包副本+sha256 文件、manifest.json 含控制面哈希/pack version/contract_version/coverage、recompute.json）。
2. `exports/` 追加 .gitignore（逐行）。
3. 验证：对 retail_demo_1 导出，检查包内文件齐全、manifest 键齐全。
4. commit `TG3-1: 审计包导出`。

## T-G3-2 离线复算

1. 写 `scripts/verify_export.py`：**仅标准库、不 import 仓库任何模块**；四项校验照 specs.md S6；输出逐项 PASS/FAIL；exit 0/1。
2. 验证：对 T-G3-1 导出包 verify 全 PASS；篡改包内 audit.jsonl 任一行 → FAIL 且指出行号 → 还原重导出。
3. commit `TG3-2: 审计包离线复算`。

## T-G3-3 留存策略文档

1. 写 `docs/retention-policy.md`（首部"合成演示数据"）：≥6 个月留存口径（EU AI Act 第 12 条下限；B 侧生产 190 天=引用 PRD-B §14）、Demo 不自动清理、导出包命名规范。
2. commit `TG3-3: 留存策略文档`。

## T-G3-4 越权闸 + 收尾

1. gate.sh 追加第 15 检查项：`.venv/bin/python -m pytest tests/pen_test_tenant.py -q`（切片 2 套件）。
2. 全量 `bash scripts/gate.sh` 15 项 PASS；negative_checks 补 15 反向。
3. 更新 `IMPLEMENTATION_STATUS.md`：G1/G2/G3 三行（specs.md S8），边界照 design §11 如实标注。
4. 写 `demo/specs/gates-g1-g3/RETURN-g2g3.md`（G3 部分+全量门禁输出）。commit `TG3-4: G3 越权闸+诚实矩阵+收尾`。**停止，交回。**

---

## 返回格式

RETURN-g1.md / RETURN-g2g3.md + 一段话总结：完成 TGx 清单 / gate 13→14→15 项全 PASS / 反向验证记录 / 偏差清单（没有写"无"）。审计凭 RETURN + 仓库做两段评审。
