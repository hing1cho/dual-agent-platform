# RETURN-g1 — 门禁批次 G1 执行返回（2026-11-15）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费
> 执行范围=T-G0 + T-G1-1..T-G1-10（specs/gates-g1-g3/tasks.md）；T-G2-*/T-G3-* 未动（按派发边界，切片 2 签收后第二轮）。
> 出口判据：gate.sh 13 项全 PASS（exit 0）+ 反向验证 12 条 FAIL 捕获 + 1 条 N/A + git status 干净。**全部达成。**

## 1. 逐任务记录

### T-G0 流程文档同步 — commit `b9b5bd6`
- 改动：整份覆盖 13 件（AGENTS.md / 总汇 / CHANGE-PLAN-S2-ADJ-v1 / CHANGE-INDEX / 横切契约 / G1-gate用例清单 / solutions/0006 / specs/gates-g1-g3/ 四件 / handoffs gates 一对指令）+ demo AGENTS.md 仅两处授权修改（当前阶段段、命令段追加 `bash scripts/gate.sh`）。
- 验证：覆盖后对权威源逐件 `diff -q` 全部一致（=0）。覆盖前做过 0006 漂移检查：全部差异方向=权威源更新，副本无独有内容。
- 备注：覆盖时总汇副本存在未提交改动，diff 后确认其内容与权威源逐字一致（计划会话 0006 修复的落地），随本 commit 入库。

### T-G1-1 gate.sh 统一编号 + 无 skip 检查（用例 1/2） — commit `f0219cc`
- 改动：`scripts/gate.sh` 重写（统一 `PASS/FAIL <用例号> <名称>`，删除 pytest rc=5 例外/A-2②）；新增 `scripts/check_no_skip.py`；check_secrets + 新增豁免清单（见偏差清单 #1，用户批准）。
- 验证：`bash scripts/gate.sh` → 用例 1/2/3/4/7 全 PASS exit 0。
- 反向（当场验证）：临时注入 `@pytest.mark.skip` 测试 → gate exit 1、`FAIL 2 pytest 无skip`；还原后 `git status --porcelain` 干净。

### T-G1-2 黄金集 deny（用例 5） — commit `d614bbb`
- 改动：`.gitignore` 逐行追加 5 条 deny；新增 `scripts/check_golden_deny.py`（.gitignore 行校验 + git ls-files fnmatch 双保险）；gate.sh 追加用例 5。
- 验证：`git check-ignore -v data/eval_gold_private/seed.json` 命中 `.gitignore:12:eval_gold_private/`；check PASS。
- 反向（当场验证）：`mkdir data/eval_gold_private && echo x > seed.json && git add -f` → FAIL（列出文件）→ 还原 PASS。
- 修复记录：首版目录模式匹配漏嵌套路径（`data/eval_gold_private/...` 未命中），按 solutions/0005"领域工具验证生效"原则修实现（路径段匹配），修后反向变红——修假阳性，未放宽任何真阳性。

### T-G1-3 合成标注扩展 .md（用例 3，C01） — commit `e908333`
- 改动：README.md / IMPLEMENTATION_STATUS.md 首部加标注行 `> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费`；`check_labels.py` 扩展 MD_TARGETS（必查两文件；流程文档显式排除并注释，防误伤）。
- 验证：gate 用例 3 PASS（输出含 README.md / IMPLEMENTATION_STATUS.md 两行）。
- 反向（当场验证）：临时删 README 标注行 → `FAIL 3 合成标注覆盖` → 还原 PASS。

### T-G1-4 包混装校验（用例 6） — commit `21177a6`
- 改动：新增 `scripts/check_pack_platform.py`（与 judge.load_pack 同规则：platform=="service"）；gate.sh 追加用例 6。
- 验证：PASS。
- 反向（当场验证）：retail 包 platform 临时改 "manufacturing" → `FAIL ... != 'service'` → 还原 PASS。

### T-G1-5 依赖锁定 + 出站扫描（用例 8/9） — commit `2b4ff04`
- 改动：新增 `scripts/check_deps.py`（pip freeze vs requirements.lock.txt diff=0 + AST 顶层 import 白名单=标准库+fastapi+uvicorn+pytest）；`scripts/check_network.py`（出站调用点扫描，白名单=accept_skeleton.py + run_eval.py 预登记 + 脚本自身 MARKERS 字面量排除）；gate.sh 追加用例 8/9。
- 验证：19 项 freeze 与 lock 一致；import 全白名单；出站点全在白名单。
- 反向（当场验证）：lock 加幽灵条目 → `FAIL deps ... 缺失=['anyio==0.0.1']` 形态差异（幽灵条目→多出/缺失告警）；扫描目录内注入 `import requests` → `FAIL deps 清单外 import scripts/zz_tmp_dep.py:1`；apps/ 内注入 socket 调用 → `FAIL network 白名单外出站调用点 apps/zz_tmp_out.py:2`。三反向全红后还原。
- 修复记录：check_network 首版扫到自身 MARKERS 字面量（自指假阳性），显式排除脚本自身路径（修假阳性）。

### T-G1-6 控制面哈希清单（用例 10） — commit `d968b4a`
- 改动：生成 `scripts/control_plane_manifest.txt`（19 文件 sha256：base/**/*.py + main/judge/recompute + packs/*.json）；新增 `scripts/check_control_plane.py`（docstring 载明更新规则：仅限切片 tasks 明确授权任务，commit 须含任务号）；gate.sh 追加用例 10。
- 验证：PASS（19 个文件哈希一致）。
- 反向（当场验证）：judge.py 追加一行 → `FAIL ... judge.py 登记=9d70b6c4303c 实际=b75d5ca5d044` → 还原 PASS。

### T-G1-7 防削弱基线（用例 12） — commit `6783acc`
- 改动：生成 `scripts/protected_baseline.txt`（tests/**、scripts/gate.sh、check_*.py、control_plane_manifest.txt、secrets_scan_allowlist.txt、G1-gate用例清单.md，后续任务内随新检查脚本登记）；新增 `scripts/check_protected.py`（哈希比对 + 覆盖校验防漏登）；gate.sh 追加用例 12。
- 验证：PASS（当前 23 文件一致）。
- 反向（当场验证）：test_judge.py 追加一行 → `FAIL protected 受保护文件被改动 ...（改检查=口径变更，须用户批准）` → 还原 PASS。覆盖校验反向：新写 check_protected.py 未登记时立即被 `FAIL 受保护文件未登记基线` 抓住（机制生效实证）。
- 修复记录：① protected_baseline.txt 自身哈希为自指悖论（永远 mismatch）→ 基线不含自身行，check_protected 对基线做存在+模式覆盖校验并在 docstring 注明；② 一次红态提交（改 gate.sh 后未跑全量回归就 commit）→ 同任务窗口 amend 修复（solutions/0005 规则允许，且该教训已执行）。

### T-G1-8 CI 同脚本 + pre-commit hook（用例 11 + E3） — commit `1be3bef`
- 改动：新增 `.github/workflows/ci.yml`（checkout → python 3.12 → pip install → `bash scripts/gate.sh`；头注释注明远端未配置前不运行）；新增 `scripts/hooks/pre-commit`（check_secrets + check_golden_deny 秒级两查）+ `git config core.hooksPath scripts/hooks`；新增 `scripts/check_ci_same_gate.py`；gate.sh 追加用例 11。
- 验证：`git config core.hooksPath` = scripts/hooks；用例 11 PASS。
- 反向（当场验证）：仓库根建 `zz_tmp_key.py`（内容 api_key=占位字面量）→ `git commit` 被拒（pre-commit `FAIL check_secrets`，exit 1）→ reset + 删除；空 commit 探针放行（hook 不误伤）。
- 修复记录：hook 首版 `cd "$(dirname "$0")/.."` 落到 scripts/（hooksPath 下 `$0` 为相对路径）→ 拒绝 commit 但理由错；改 `git rev-parse --show-toplevel` 后重验：拒坏放好均正确。

### T-G1-9 消费者契约最小形态（用例 13，D3） — commit `b9abc3f`
- 改动：新增 `tests/contract/base_schema.py`（唯一口径：AUDIT_STEPS 五例含 denied/C02、ERROR_ENVELOPE+八码表、PACK_REQUIRED_KEYS/INTENT_REQUIRED_KEYS、JUDGE_ORDER）；`tests/contract/fixtures/pack-service-thin.json`（platform="manufacturing_config_only"）；`test_consumer_a.py`（薄包拒载 E6 反向 + schema 同源断言）；`test_consumer_b.py`（retail 包槽位断言 + 四级判定行为用例：escalation 先于 block / 仅 block→block_answer intent=null / intent→resolved / fallback）；gate.sh 追加用例 13（并入 pytest 全量，单独打印用例号）。
- 验证：`pytest tests/contract/ -q` → 8 passed；全量 gate 用例 13 PASS。
- 反向（当场验证）：JUDGE_ORDER 重排为 escalation→intent→block→fallback → `test_same_base_schema_source FAILED`（1 failed）→ 还原 8 passed。
- 修复记录：① 首次反向选错注入（删 PACK_REQUIRED_KEYS 成员只会放宽断言不会变红）→ 改用"改错形状"（重排 JUDGE_ORDER）；② sed 替换未命中导致假绿 → 改用 Python 精确替换并 assert 命中；③ 同秒写+还原触发陈旧 pyc 复用（pyc 头 mtime 秒级）造成"文件已还原但测试仍红"假象 → 清 `tests/**/__pycache__`（negative_checks.sh 已固化该清理）。

### T-G1-10 反向验证 + 收尾 — commit `bd48d58`
- 改动：新增 `scripts/negative_checks.sh`（13 条反向，逐条喂坏→捕获→还原，结尾断言 git status 干净）；gate.sh 输出顺序整理为用例号升序（语义不变）；protected_baseline 登记 negative_checks.sh。
- 运行结果：见 §2（12/12 OK + NEG-11 N/A，exit 0）。
- 最终全量：`bash scripts/gate.sh` → 13 项全 PASS exit 0（完整输出见 §3）；`git status --porcelain` 干净。

## 2. 反向验证 13 条输出（negative_checks.sh 最终运行）

```text
===== negative_checks（12 条反向 + 1 条 N/A） =====
NEG-1 OK: 坏样本被捕获（检查红）      # 注入失败断言 → pytest 红
NEG-2 OK: 坏样本被捕获（检查红）      # 注入 skip 测试 → no-skip 红
NEG-3 OK: 坏样本被捕获（检查红）      # 删 README 标注 → labels 红
NEG-4 OK: 坏样本被捕获（检查红）      # api_key 占位字面量落盘 → secrets 红
NEG-5 OK: 坏样本被捕获（检查红）      # 假黄金集 force-add → golden_deny 红
NEG-6 OK: 坏样本被捕获（检查红）      # 包 platform 改他产品 → pack_platform 红
NEG-7 OK: 坏样本被捕获（检查红）      # accept_skeleton 文件头置败 → 红
NEG-8 OK: 坏样本被捕获（检查红）      # lock 幽灵条目 → deps 红
NEG-9 OK: 坏样本被捕获（检查红）      # 白名单外 socket 调用 → network 红
NEG-10 OK: 坏样本被捕获（检查红）     # judge.py 追加行 → control_plane 红
NEG-11 N/A: 结构性检查，反向=无（check_ci_same_gate 取证见 gate.sh 用例 11）
NEG-12 OK: 坏样本被捕获（检查红）     # test_judge.py 追加行 → protected 红
NEG-13 OK: 坏样本被捕获（检查红）     # JUDGE_ORDER 重排 → 消费者契约红
===== negative_checks 汇总 =====
ALL NEG OK：12/12 坏样本全部变红并还原，git status 干净
```

## 3. gate.sh 完整输出（最终全量，13 项）

```text
===== gate.sh 开始（13 项用例） =====
..........................                                               [100%]
26 passed in 0.04s
PASS 1 pytest 全量绿
PASS no_skip 无 skip 且收集数 > 0（26 passed in 0.04s）
PASS 2 pytest 无skip
PASS check_labels apps/service/static/widget.html
PASS check_labels apps/service/templates/dashboard.html
PASS check_labels README.md
PASS check_labels IMPLEMENTATION_STATUS.md
PASS 3 合成标注覆盖
PASS check_secrets（未发现 key 落盘；豁免清单 secrets_scan_allowlist.txt 已登记除外）
PASS 4 无key落盘
PASS golden_deny .gitignore 含全部 5 条 deny 行
PASS golden_deny tracked 108 文件 0 命中黄金集路径/文件名
PASS 5 黄金集deny
PASS pack_platform apps/service/packs/retail_aftersales.json platform='service'
PASS 6 包混装校验
合成演示数据已生成：2 租户 × 3 商品 × 3 订单
PASS 检查1 健康检查 {ok:true}
PASS 检查2 退款 resolved/billable/桩标注/订单号来自库（request_id=req-a322d67f34ef）
PASS 检查2b 同 session 两条消息不新建会话
PASS 检查3 投诉 escalated/billable=false
PASS 检查3b 拆封退款：包级 block 拦截/不渲染模板/不计费/judged.intent=null
PASS 检查4 未命中 unresolved + fallback_answer
PASS 检查5 看板标注齐全 + 租户 1 有计数
PASS 检查6 widget 源码字面含 合成演示数据/非模型判定
PASS 检查7 三类判定各 3 行审计（resolved→metered，其余→responded）
PASS 检查8 租户 2 零对话零计量（跨租户不泄漏）
PASS 检查9 重算数 == billable_events 行数（recompute=2 events=2）

共 11 项检查，11 项 PASS（期望 11）
验收结论：全部 PASS
PASS 7 验收脚本全绿
PASS deps pip freeze == requirements.lock.txt（19 项一致）
PASS deps 顶层 import 全部在白名单内
PASS 8 依赖锁定
PASS network 出站调用点全部在白名单内（2 个白名单文件）
PASS 9 无网络出站
PASS control_plane 清单 19 个文件哈希全部一致
PASS 10 控制面哈希
PASS ci_same_gate .github/workflows/ci.yml 调用同一 scripts/gate.sh
PASS 11 CI同脚本
PASS protected 基线 23 个文件哈希一致；覆盖校验无漏登（基线自身经 git+授权维护）
PASS 12 检查防削弱
........                                                                 [100%]
8 passed in 0.02s
PASS 13 消费者契约
===== gate.sh 汇总 =====
ALL PASS（13 项用例）
```

## 4. 偏差清单（无"无"）

1. **check_secrets 增显式豁免清单（用户批准）**：tasks.md 自身的注入样例字面量（T-G1-8 验证步骤文本）+ negative_checks.sh 的坏样本字面量会被 check_secrets 命中（检查与 spec 文档自指冲突，触发停止条件③候选）。2026-11-15 经 AskUserQuestion 呈四方案，用户批复**方案 A**：新建 `scripts/secrets_scan_allowlist.txt`（逐行登记 假阳性字面量，check_secrets 只豁免已登记条目；代码/配置/数据全量照扫；新增豁免须用户批准走变更单）。已登记 2 条。豁免清单文件已入 protected_baseline（受保护）。
2. **protected_baseline.txt 不含自身哈希行**：design §6 将基线文件列入受保护清单，但自指哈希物理不可能；改为 check_protected 对基线做存在+模式覆盖校验（防漏登/防删），基线完整性靠 git + 更新授权规则。已在脚本 docstring 注明。
3. **check_network 排除脚本自身**：MARKERS 字面量在 check_network.py 源内会被自身扫描命中（自指假阳性），显式排除自身路径并注释。
4. **check_golden_deny 目录模式修复**：首版嵌套路径漏匹配（`data/eval_gold_private/x` 未命中 `eval_gold_private/`）——修实现假阳性（solutions/0005 TIME_WAIT 同类：修假阳性非削弱检查）。
5. **negative_checks.sh 增 pyc 清理**：坏样本写入+还原同秒发生时，pyc 头 mtime 秒级校验会复用陈旧字节码造成假红；脚本首尾清 `tests/**/__pycache__`。属执行可靠性修复，不改任何检查语义。
6. **gate.sh 输出顺序整理**：任务追加过程中用例号输出乱序（1-10/12/7/11/13），T-G1-10 收尾时重排为升序，语义（检查集合与判定逻辑）零变化，基线哈希同步登记。
7. **hook 实现 bug 修复**：pre-commit 首版工作目录定位错误（dirname $0 在 hooksPath 下不可靠）→ `git rev-parse --show-toplevel`。修复前拒绝 commit 的行为成立但理由错（.venv 路径错），已重验拒坏放好。
8. **执行纪律自纠**：T-G1-7 曾在 gate 红态下 commit（改 gate.sh 后未全量回归），同任务窗口 amend 修复（solutions/0005 允许）。此后每任务 commit 前全量 gate。
9. **首轮 NEG-7 注入无效**：append 注入被 `if __main__: main()` 末尾 sys.exit 短路 → 改为文件头 prepend。首版 negative_checks 运行结果中 NEG-7 BAD 即此问题，修复后 12/12 OK。

## 5. 边界如实登记（design §11 对应项）

- CI 实际运行：未运行（无远端），workflow 结构落地，推送后生效。
- 工具层黄金集 deny（agent 工具层拦截）：未做（无载体），仅 git 层双保险（.gitignore + check_golden_deny）。
- secrets 扫描豁免：仅 2 条文档字面量（见偏差 #1），代码/配置/数据面无任何豁免。
- 本批次零新增第三方依赖（全部标准库）；未动 spike-m0；未做切片 2 身份模型；T-G2-*/T-G3-* 未动。
