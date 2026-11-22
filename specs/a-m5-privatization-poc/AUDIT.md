# AUDIT — A M5 批次：私有化+POC（Docker 降级口径）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 审计身份：独立只读审计 agent；依据=`handoffs/审计指令-a-m5-privatization-poc.md`；必读件（AGENTS/CONSTRAINTS/spec 四件/CHANGE-PLAN-A5-PRIV-v1/RETURN/IMPLEMENTATION_STATUS）已读。
> 审计范围白名单：① specs.md S1–S4 逐条；② 铁律 1–9；③ tasks T00–T06 出口（含 Docker 降级口径=零容器交付物、wheelhouse 豁免登记）。发现资格三要素：a) 违反条款/铁律编号；b) 可复现命令+实际输出（亲跑，不采信 RETURN 结论）；c) 代码位置（文件:行）。缺一→建议区。
> 不审：部署方案优雅度/容器化建议/spec 外优化。

---

## 0. 取证环境与纪律（先声明，避免把伪影当发现）

| 项 | 实测 | 处置 |
|---|---|---|
| PYTHONPATH 自检 | 指向 `sandbox-center-runtime-kit/shim`，含 `sitecustomize.py`（safe-delete 注入，实测 `sitecustomize in sys.modules=True`） | 全部 runner 以 `env -u PYTHONPATH` 清除注入；无沙箱净态 |
| 取证期间网络代理 | `scutil --proxy` 显示 HTTP/HTTPS 127.0.0.1:7897 在位 | 全部 runner 置 `NO_PROXY='*'`（D-T03-4 同款） |
| 端口净态 | lsof :8000/:8001/:8002 零占用（取证前后各一次） | 通过 |
| 串行独占 | **首两轮 gate 违规**（审计方并发写 DB / 版本错配）→ 三轮如实记录于 §1.4 | 第三轮严格串行+同版本注入复跑 ALL PASS |
| demo git 初始态 | 干净，HEAD=fa68f45，基线 tag `sec1-signoff` 在位 | 审计全程只读，未改代码/测试 |
| 解释器 | demo `.venv/bin/python`=3.15.2；系统 `python3`=3.13.12 | 关键差异，见 §1.4 |

**审计方取证伪影如实记录（按 SEC1 教训③「复现块须引全部 FAIL 行」）**：本审计共三轮 gate、三次 pytest/accept 失败，**全部为审计方取证方式问题，净态串行复跑均转绿，不计发现**。逐条见 §1.4。

---

## ① S1–S4 逐条审计 + 证据

### S1 部署包 deploy/（FR-A10/F-12 降级形态）— **PASS**

| 判据 | 亲跑命令 + 实际输出 | 代码位置 |
|---|---|---|
| `--target` 四步安装 | `env -u PYTHONPATH NO_PROXY='*' PYTHON=.venv/bin/python bash deploy/install.sh --target <tmp>` → **rc=0**；输出步骤1/4 venv、2/4 离线安装、3/4 seed、4/4 服务说明、部署摘要；产物 `.venv`/`launchd.factoryagent.demo.plist`/`factoryagent-demo.service` 三件齐 | `deploy/install.sh:62-125` |
| `--dry-run` 零写 | 同环境加 `--dry-run --target <tmp2>/should_not_exist` → **rc=0**；四步均打印「dry-run 跳过」；目标目录**未创建**（实测 `[ -e ]` 为假） | `deploy/install.sh:39-45,64,70,78,84,134` |
| 离线 wheelhouse + 两次 diff=0 | `scripts/build_wheelhouse.py --verify` → PASS：75 件文件名集合+sha256 全等（快照比对）；`SOURCE_DATE_EPOCH=1700000000` 钉值；75 个 `.whl` 在位；清单 76 行（含头注释） | `scripts/build_wheelhouse.py:46-110,125-145`；`deploy/wheelhouse_manifest.txt` |
| 离线安装零出站 | `pip install --no-index --find-links wheelhouse -r requirements.txt` 字面在场；check_network 17 白名单零命中 | `deploy/install.sh:68-74`；`scripts/check_network.py` |
| 部署文档边界节 | `deploy/README.md:11`「Docker Compose=生产参考（本批未交付容器）」在场；回滚=删目录在场；`deploy/OFFLINE.md:27`「全项目唯一需要网络的操作=本构建」注记在场 | `deploy/README.md:7-17,54-57`；`deploy/OFFLINE.md:6-43,54` |

三要素（S1）：无违反条款；证据为上述亲跑输出；判据全达成。**零容器交付物**（变更单① Docker 降级口径）另经 `find` 扫描确认仓库无 Dockerfile/compose.yaml/容器运行时文件，`grep` 仅命中「Compose=生产参考、未交付容器」文本=边界注记在场——**容器化越界=0**。

### S2 出厂审计报表 — **PASS**

亲跑：`env -u PYTHONPATH .venv/bin/python scripts/export_factory_manifest.py --out-dir <tmp>` 两次。

| 字段/判据 | 实测输出 |
|---|---|
| 两次 diff=0 | `diff run1.json run2.json` → **rc=0**（字节全等）；`generated_at=2026-11-14T00:00:00`（FIXED_TS 注入，非系统取时） |
| 首键标注（铁律1） | `list(d.keys())[0] == '标注'` ✓ |
| 六字段 | `['标注','generated_at','base_version','seed_manifests','file_checksums','synthetic_label_check']` |
| seed 清单+数量 | `seed_manifests` 6 段（5 manifest + workorder 派生段，各含 schema/数量/seed） |
| checksum | `file_checksums` 15 件逐件 sha256（accept 检查③另做逐件重算对拍） |
| 合成标注核对 | `synthetic_label_check.all_pass=True`（逐 manifest `synthetic is True`） |
| base 版本 | `base_version=1.4.0`（与 SEC1 派发基线一致） |

代码位置：`scripts/export_factory_manifest.py:90-133`（build_report/write_report，纯读零业务写）。

### S3 POC 工作台（FR-A11/F-09）— **PASS（含 1 项 Minor，见 §4）**

判据由三重独立证据覆盖：① pytest `test_factory_poc.py` 8/8（在 953 passed 全量中）；② accept_a5 检查④⑥在 gate3 中 PASS；③ 审计行实际残留亲读。

| 判据 | 实测证据 | 代码位置 |
|---|---|---|
| 两模板安装幂等 | `test_install_both_templates_idempotent`：after counts == before（种子态全在场零新建）；`test_install_maintenance_restores_missing_section`：删 15 工单后安装复原 15、二装不翻倍 | `apps/factory/poc.py:61-144` |
| 错名 422 | `test_install_bad_template_422`：st=422 E_VALIDATION、零 denied、**零审计行** | `apps/factory/routers/poc.py:57-60` |
| checklist 四判据全绿 | `test_checklist_all_green_after_install`：all_green=True，四判据 login/widget/knowledge_search/cpq 逐项 ok，detail 逐键断言（③命中≥1；④form=read_only_reachability+tables/rate/perm 三真） | `apps/factory/poc.py:147-228`；`apps/factory/poc.py:213-228` |
| 越权 403+denied | `test_rbac_403_and_cross_tenant_404`：approver checklist=403、B admin=404，denied Δ=2（403+404 各 1 行） | `apps/factory/routers/poc.py:38-41,74-77` |
| 跨租户 404 逐字节 | norm(request_id) 后 `norm(raw_poc)==norm(raw_knowledge)`（域守卫同包络） | `tests/factory/test_factory_poc.py:200-207` |
| poc_installed 恰 1 行 + 第13例形状 | 实读 `logs/audit.jsonl`：`{"ts":…,"request_id":"req-…","tenant_id":"factory_demo","session_id":null,"step":"poc_installed","detail":{"template":"machining","tenant_id":"factory_demo"}}`；实测外层五键（ts/request_id/tenant_id/session_id/step）+detail 两键（template/tenant_id）=六字段，session_id=null，trace 零行 | `apps/factory/routers/poc.py:63-66`；`tests/factory/test_factory_poc.py:210-226` |
| POC 页面 | `test_poc_view_renders`：200、页首第4行含「合成演示数据」、含「非模型判定」、模板列表+四判据渲染、只读零新增审计 | `apps/factory/poc.py:231-287` |

**第13例形状核验结论**：实际行形状与 CHANGE-PLAN-A5-PRIV-v1 ②声明的 `poc_installed → {"template","tenant_id"}` **完全一致**，与契约 §6 v1 六字段 schema 一致。形状本身 PASS；但契约 §6 未逐例登记第13例文本——单列 §4 Minor M-1。

### S4 gate 30 与通用 — **PASS**

| 判据 | 亲跑命令 + 实际输出 |
|---|---|
| gate 30 ALL PASS | `env -u PYTHONPATH NO_PROXY='*' PYTHON=.venv/bin/python bash scripts/gate.sh`（第三轮严格串行）→ **ALL PASS（30 项用例），GATE3_RC=0**，`^FAIL` 行=0；第 30 项 accept_a5 输出「共 8 项检查，8 项 PASS」 |
| 计数 29 run + 1 内联 = 30 | `grep -cE '^\s*run [0-9]+ ' scripts/gate.sh`=29；最大 n=30（`run 30 … accept_a5.py`）；RUN 行编号最大即第30项 |
| G1 清单 30 行 | `grep -cE '^\|\s*[0-9]+' docs/process/G1-gate用例清单.md`=30 |
| check_doc_numbers 真值=30 | `env -u PYTHONPATH .venv/bin/python scripts/check_doc_numbers.py` → 真值「gate 用例=30」，「PASS doc_numbers 白名单 7 文档对账一致（gate 总数命中 3 行）」 |
| 计数行四处同步（demo） | CONSTRAINTS.md:31「现行 30 项（史…A M5 批次后 30）」✓；AGENTS.md:123「gate.sh 现行 30 项…A M5 后 30」✓；README.md:15「gate 30 项 ALL PASS」✓；G1 清单 30 行 ✓ |
| accept_a5 ×2 | 净态串行两跑均 8/8 PASS（`共 8 项检查，8 项 PASS（期望 8）`/`验收结论：全部 PASS`），RC=0 ×2 |
| 全量 pytest | `env -u PYTHONPATH NO_PROXY='*' .venv/bin/python -m pytest tests/ -q` → **953 passed in 436.98s, PYTEST_RC=0**（7m16s，代理相关测试拖慢） |
| eval 家族（gate 内） | gate3 `run_eval_factory` 60/60 ×2、`run_eval`(B) 66/66、`accept_skeleton` 11/11、`verify_traces`（紧邻 runner）均 PASS |

**工作区权威源计数行状态（非 T05 出口，见 §5 建议4）**：工作区根 `CONSTRAINTS.md:31`=28、`AGENTS.md:123`=29，未同步到 30。按 0006 单向纪律（工作区→demo）与 EXECUTION-NOTES §0 声明「AGENTS 副本=A M5 执行中（工作区权威源不动）」，此为**签收批回写义务**，且 check_doc_numbers 检查域=demo（root 自推导 `demo/scripts/`），demo 副本四处全 30、PASS。不构成 S4 FAIL/T05 出口失败。

### 必查通用项（grep 三条分条 + 家族）— **PASS**

| 项 | 命令 + 输出 |
|---|---|
| ①apps/factory 零 datetime.now | Grep `datetime\.now` on `demo/apps/factory` → **No matches found** |
| ②apps/factory 零 apps.service | Grep `apps\.service`（点号=跨产品 import）→ **No matches found**；RETURN 提及「2 处」为 `apps/service`（斜杠）docstring 引用（judge_lite.py:5、routers/knowledge.py:8），派发基线既有，非本批 import |
| ③base 零 apps import | Grep `^\s*(from apps\|import apps)` on `demo/base` → **No matches found**；两处「apps.service」字样为 docstring 说明文字（stub.py:5、gateway.py:191），非 import |
| judge.py / judge_lite / packs 对基线零 diff | `git diff sec1-signoff -- apps/service/judge.py`=0 行；judge_lite.py=0 行；base/packs+service/packs+factory/packs=0 行 |
| B 消费面 / base 零 diff | `git diff sec1-signoff --stat -- apps/service/`=空；`-- base/`=空 |
| 零新依赖 | `git diff sec1-signoff -- requirements.txt`/`requirements.lock.txt`=0 行；RETURN §2 check_deps 79 项一致 |
| 合成标注 | `grep -rln '合成演示数据'` 命中 deploy/{install.sh,README,OFFLINE}、apps/factory/poc.py、scripts/export_factory_manifest.py、两份新测试；铁律1 .md 交付物首部标注在场 |
| 无 skip / 断言放宽 | 两份新测试无 `skip/xfail/skipif`；accept_a5 `set_expected(8)` 与 gate 8 检查体真实执行（非空跑）；check_no_skip PASS（收集数>0） |
| wheelhouse gitignore / build 脚本在 git | `.gitignore:20 wheelhouse/`、`:23 reports/factory_manifest_*.json`；`git ls-files scripts/build_wheelhouse.py` 非空（tracked） |
| check_* 家族 | gate3 全绿：check_network（17 白名单，deploy/build_wheelhouse 零 MARKER 命中=文档字面量 .md 非扫描域，合理豁免）、check_secrets、check_labels、check_protected、check_control_plane、check_doc_numbers、check_deps、check_health 全 PASS |
| check_network 含 deploy 脚本核验 | 扫描域=`apps/**/*.py,base/**/*.py,tests/**/*.py,scripts/**/*.py`（不含 .sh/.md）；`build_wheelhouse.py` 用 subprocess 调 pip download，零 MARKER 字面量→零命中无需白名单；`deploy/OFFLINE.md` 的 pip download 字面量在 .md（非扫描域）豁免登记——EXECUTION-NOTES §1.1 论证成立 |

### 铁律 1–9 逐条 — **全部 PASS**

| 铁律 | 结论 + 证据 |
|---|---|
| 1 合成标注 | ✓ 界面（POC view 页首）/报告（出厂报表首键标注）/导出物/install 与 deploy 文档全覆盖；grep 实测 |
| 2 key 环境变量 | ✓ 本批零模型调用、零 key 涉入；check_secrets 零命中；无 .env 落盘 |
| 3 黄金集不入公开仓库 | ✓ 本批无黄金集变更；golden/ gitignore 既有未动 |
| 4 F-xx 口径唯一来源 | ✓ F-12 降级口径经用户批准的变更单①修订（合规口径变更），非自创第二套 |
| 5 场景包不跨产品混装 | ✓ `poc.py:70` `load_pack(..., expect_platform="factory")`；check_control_plane PASS；无 `apps.service` import |
| 6 检查不许被削弱 | ✓ 无 skip/删断言/改阈值；D-T03-1 为 spec 内冲突按 design 明文倾向选边，检查真实执行且形态自曝（非为绿削检） |
| 7 审批不可绕过 | ✓ POC 端点 RBAC=knowledge:manage；checklist ④含 approver 持 quote:approve 权限层校验；无自批自签 |
| 8 不编造指标 | ✓ 报表 checksum 逐件重算对拍、FIXED_TS 注入、n/分母在场；无厂商数据/统计误用 |
| 9 规则替身标注 | ✓ 本批零模型调用，checklist 全规则判据；「规则替身（非模型判定）」标注在场 |

### tasks T00–T06 出口 — **全部达成**

T00（前置+影响面，EXECUTION-NOTES §0/§1 齐）✓；T01（install 四步+wheelhouse diff=0+OFFLINE/README+gitignore）✓；T02（报表 TDD 红→绿 6/6）✓；T03（POC TDD 红=7 failed→绿，8 用例）✓；T04（view 页 200+标注，check_labels PASS）✓；T05（accept_a5 8 + gate 30 + G1 30 + demo 四处同步 + check_doc_numbers 30 + 诚实矩阵/路线图/总汇）✓；T06（终态 ×2 + 全家族零回归 + RETURN + 停止）✓。commit 链 ff39fa9→T06 见 RETURN §1。

### §1.4 审计方取证伪影三轮实录（净态复跑排除，非项目缺陷）

1. **gate 第 1 轮（`GATE_RC=1`）**：accept_a5 检查① FAIL——`ERROR: Could not find a version that satisfies the requirement fastuuid<1.0,>=0.14.0; python_full_version < "3.15"`（wheelhouse 无此件）。根因：审计方未注入 `PYTHON`，`install.sh:29` 取系统 `python3`=3.13.12，触发 litellm 依赖的 `python_full_version < "3.15"` marker；项目 wheelhouse 按 3.15.2 构建（OFFLINE.md:27 「构建与部署同机同 Python 次版本」）。复跑 `PYTHON=.venv/bin/python` → 8/8 PASS。属审计方未按同版本前提取证，**非项目缺陷**。
2. **gate 第 2 轮（`GATE2_RC=1`）**：`FAIL 1 pytest 全量绿 rc=1`——`sqlite3.OperationalError: disk I/O error`，951 passed 2 errors。根因：审计方在 gate 后台运行期间**并发**执行 S1 install.sh 亲测（步骤3 seed.py 写 `data/tenants/*.db`），违反串行独占。复跑严格串行 → 0 FAIL。
3. **gate 第 3 轮（`GATE3_RC=0`）**：`env -u PYTHONPATH NO_PROXY='*' PYTHON=.venv/bin/python bash scripts/gate.sh` → **ALL PASS（30 项用例）**，FAIL 行=0，accept_a5「8 项 PASS」。有效取证。

三起伪影均如实登记、可复算，按 A M4-2/A M2/A M3 先例「环境伪影净态复跑排除」不计发现。

---

## ② Critical — **空（0）**

逐条核对 Critical 绑定项：S FAIL=无（S1–S4 全 PASS，形状核验通过）；假绿灯=无（accept_a5/gate 检查体真实执行，D-T03-1 绿灯有据且形态自曝）；容器化越界=无（零容器交付物，Compose 仅文本注记）；judge.py diff=无（对 sec1-signoff 零 diff）；B 回归=无（apps/service/base 零 diff，run_eval B 66/66）。**门槛项 Critical=0 达成。**

## ③ Important — **空（0）**

无功能缺陷、无回归、无越权、无假绿灯。两项候选（契约第13例未登记、D-T03-1 只读形态）经三要素+先例核验均降 Minor（见 §4）。**门槛项 Important=0 达成。**

## ④ Minor — **2 项，一行登记，不修、不进复审**

**M-1｜契约 §6 未逐例登记第 13 例 `poc_installed` 形状。**
三要素：a) 违反条款——CHANGE-PLAN-A5-PRIV-v1 ②「契约 §6 第13例：poc_installed → {template,tenant_id}」+ 契约 §6 明文「新增 step 需在本契约登记形状」+ design §3「变更单②登记第13例」；b) `grep -n 'poc_installed\|第 13 例' docs/plan/横切技术契约-v0.1.md`（demo 与工作区两源）→ 零命中，§6 只登记到第 12 例 `team_handover`；c) `docs/plan/横切技术契约-v0.1.md:61-62`（demo+工作区）。
定性：形状实质已 100% 落地（实测审计行外层五键+detail 两键、session_id=null、不写 trace，与变更单②声明一致，测试固化），缺的仅是权威契约文档的逐例文字登记=口径账实不一致，无行为影响。与 A M2 先例 M-1「变更单补登第5项缺失→Minor+建议」同构。不构成 Critical/Important。

**M-2｜D-T03-1：checklist ④ 只读形态偏离 specs S3「草稿创建冒烟」字面。**
三要素：a) 违反条款——specs.md S3「④CPQ 可跑（草稿创建冒烟）」；b) `test_checklist_all_green_after_install` 实测 `detail.form=read_only_reachability`、三子判据全真，`apps/factory/poc.py:213-228` `_criterion_cpq` 为只读校验；c) `apps/factory/poc.py:213-228`、`specs/a-m5-privatization-poc/specs.md:26`。
定性：spec 内部冲突——design §3:21 明文「改为'CPQ 草稿接口可达（权限/表存在校验）'非真实创建，避免污染」。执行侧按 stop_condition③ 停机问（AskUserQuestion 未获回复）→ 按 design 明文倾向执行零写库方案，形态自曝+测试固化+view/RETURN/EXECUTION-NOTES 三处申报。与 A M2 先例 D-T07-1「spec 内部冲突、选不违反铁律的一侧、如实申报→Minor+建议，行为口径正确」同构。只读校验覆盖了 CPQ 可跑的三项必要条件（表在场/费率卡 published/approver 权限），FR-A11「开箱可演示」语义成立，无功能缺陷、无回归、非假绿灯。不构成 S FAIL/Critical/Important。

**接受性登记（非发现，不列入发现数）**：D-T03-2（模板安装含发布 draft 工艺卡——FR-A11 判据蕴含，仅发布 draft 行、不动 published/deprecated，零破坏）；D-T03-3（冒烟查询词「车削」= chunk 词面实现细节）；D-T01-1（wheelhouse 三轮演进至 sdist 构建期转 wheel+SOURCE_DATE_EPOCH 钉值，两次 diff=0 达成）；D-T05-1（install.sh rc=1 末行 gotcha 已 T05 修复，T06 full/dry rc=0 直取留档亲测确认）；D-T03-4 与审计方三轮伪影（环境伪影，净态复跑排除）；wheelhouse 网络一次（变更单④授权豁免，非缺陷）；工作区权威源计数行 28/29（0006 单向纪律下签收批回写义务，已登记）。

---

## ⑤ 建议区（三要素缺一或仅文本一致性，供用户/签收批裁决）

1. **契约 §6 补登记第 13 例**（对应 M-1）：在 `docs/plan/横切技术契约-v0.1.md` §6 第 12 例后追加一句「**`poc_installed`** → `{"template","tenant_id"}`（第 13 例，A M5，specs S3/design §3 逐字升格，旁路操作行 session_id=null、不入 chat 不变式、不写 trace）」，消除变更单②与契约 §6 的账实差。属文档同步，不涉代码。
2. **specs S3 第④判据文本对齐**（对应 M-2）：将「④CPQ 可跑（草稿创建冒烟）」修订为「④CPQ 可跑（草稿创建冒烟，或接口可达只读校验以避免演示数据污染——以 design §3 为准）」，或用户明确裁决改回真实创建形态。当前只读形态有 design 明文倾向+停机问记录，建议以文本对齐为主。
3. **specs S3 补「装载含发布 draft」一句**（D-T03-2 文本澄清）：「样本数据装载（复用 seed 对应 section，幂等；含将 draft 工艺卡发布为 published 以满足开箱检索命中）」。
4. **签收批回写工作区权威源计数行**：工作区根 `CONSTRAINTS.md:31`（28）、`AGENTS.md:123`（29）在 0006 单向纪律下未随 A M5 更新，建议签收批统一回写为 30 并对齐历史串「A M5 后 30」，与 demo 副本一致。非本批出口失败。

以上四项均不阻塞本批签收；采纳后若产生代码/spec 文本变更，另开复审会话按审计指令复审段执行。

---

## ⑥ 两态结论

**PASS —— Critical=0 且 Important=0，签字门槛达成，可提交用户签字。**

- S1–S4 逐条 PASS；铁律 1–9 全通过；tasks T00–T06 出口全达成；Docker 降级口径=零容器交付物成立（无容器化越界）；wheelhouse 网络一次=变更单④授权豁免（非缺陷）。
- 全量回归零回归：pytest 953 passed rc=0 / gate 30 ALL PASS（严格串行净态）rc=0 / accept_a5 8/8 ×2 / run_eval_factory 60/60 ×2 / run_eval(B) 66/66 / accept_skeleton 11/11 / verify_traces OK / 三条 grep + judge.py/pack/B 对基线零 diff。
- 2 项 Minor（M-1 契约第13例未登记、M-2 checklist④只读形态）一行登记，不修、不进复审；4 条建议在 §5 供签收批裁决。
- 审计方三轮 gate 伪影（PYTHONPATH 注入 / Python 版本错配 / 并发写 DB）已净态串行复跑排除，按先例不计发现。
- 审计报告落盘即停止，不修复、不复审。
