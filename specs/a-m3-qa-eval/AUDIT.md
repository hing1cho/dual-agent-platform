# AUDIT — A M3 切片（问答评测）

> ⚠️ 合成演示数据 · 规则替身（非模型判定）——本审计针对的交付物全部为合成演示口径。
> 审计角色=只读 agent（不写任何代码/测试/门禁、不修复、不复审）。项目根目录=/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14；取证在 demo/ 执行。
> 审计日期=2026-11-20；派生自 handoffs/审计指令-a-m3-qa-eval.md（唯一来源）。

## 取证环境说明（伪影定性，如实前置）

| 项 | 实测 | 处置 |
|---|---|---|
| PYTHONPATH shim | 自检命中 `PYTHONPATH=/Applications/WorkBuddy.app/.../sandbox-center-runtime-kit/shim`（沙箱注入） | 全部取证命令用 `env -u PYTHONPATH` 清除后重跑；自检确认清空后 Python 3.15.2 正常。按伪影假设处理，不计发现 |
| 沙箱隔离 | 前台执行 pytest 被 SIGTERM（exit 137，无输出）；`ps` 报 operation not permitted | 取证改用无沙箱隔离 + 后台重定向日志；与指令"无沙箱隔离"要求一致，属环境伪影，不计发现 |
| 端口净态 | 取证前 lsof 8000/8001/8002=无监听；取证后复测=无监听 | 满足净态，无非本会话进程 |
| git 净态 | 取证前 demo 工作区干净、`am2-signoff` tag 在场；取证中 B run_eval 自动写 `data/eval/.last_regression_state.json` 台账快照（副产物），审计已还原至 HEAD；取证后 `git status --short`=空 | 工作区恢复干净，副产物非被审代码、不计发现 |
| 串行独占 | 全部取证命令逐条串行执行，无并发 | 满足 |

必读清单（只读、不漫游）已全部阅读：AGENTS.md、CONSTRAINTS.md、specs/a-m3-qa-eval/ 四件、docs/process/CHANGE-PLAN-A3-EVAL-v1.md、demo/specs/a-m3-qa-eval/RETURN.md、demo/IMPLEMENTATION_STATUS.md。RETURN.md 结论一律不采信，全部命令亲自复跑。

---

## ① S1–S9 逐条 PASS/FAIL + 证据

### S1 RAG 答案段 — **PASS**
证据（亲自执行）：
- `pytest tests/factory/test_factory_rag.py -v` → 10 passed（含 `test_answer_resolved_with_citations_of_expected_doc`、`test_zero_hit_refusal_reuses_pack_fallback`、`test_empty_citations_forced_refusal`、`test_number_validation_failure_degrades_to_refusal`、`test_low_confidence_refusal_despite_or_hits`、`test_judge_lite_untouched_vs_am2_signoff`）。
- 源码 `apps/factory/rag.py`：L97-101 零命中/低置信/空 citations 均转 `_refusal`；L111-113 `validate_numbers` 失败降级拒答；L114-115 答出返回 citations 非空、status=resolved、refused=False。
- `grep -rn "datetime.now\|datetime.utcnow" apps/factory/ | wc -l` = 0；`rag_answer` 无网络/模型 import（L25-27 仅 store/validate/search）。

### S2 置信度规则替身 — **PASS**
证据：`rag.py` L30-33 常量集中单处（CONF_WEIGHTS 0.45/0.35/0.20、CONF_FLOOR=0.55、BM25_NORM=5.0）；L48-62 三分量纯函数；`test_constants_provisional_centralized`、`test_confidence_empty_hits_zero` PASSED；指标报告原文标注"规则替身基线（非模型判定），provisional，复冻待 G-A60"（见 A runner 输出）。

### S3 补录工单 — **PASS**
证据：
- `pytest tests/factory/test_factory_replenish.py -v` → 10 passed（幂等复用、retest 绿→resolved、仍拒不关、无人工关闭出口穷举、跨租户 404 逐字节、RBAC 矩阵、时钟注入）。
- 源码 `replenish.py` L57-71 幂等建单；L91-113 retest 唯一关闭出口；`routers/replenish.py` L67-68 跨租户映射 404 存在性不泄漏；无人工关闭端点（仅 GET list + POST retest 两路由，L41/L54）。
- 建单随 chat responded 行承载 ticket_id、retest 成功写 1 行 step=retested（`routers/replenish.py` L69-71），形状与 design §3 一致。

### S4 chat 接线与审计形状 — **PASS**
证据：
- `pytest tests/factory/test_factory_chat_rag.py -v` → 5 passed（答出 4 行 resolved+citations、拒答 4 行 refused+ticket_id、幂等复用、pack intent/escalation 路径 3 行逐位不变）。
- 源码 `routers/factory.py`：judged 落盘 L208-216 在 RAG 段 L223 之前，`_judged_detail`（L139-153）不接受 RAG 参数 → judged detail 零改动；retrieved 行 L225-229（detail={"k","refused"}+子 span retrieve:fts）；responded detail L238-248；trace 主 span 与审计步序同源投影。
- 断言同步方向性：`git diff am2-signoff -- tests/factory/test_factory_chat.py` → 删 1 行（3 行步序断言）、增 18 行（4 行断言+refused/citations/ticket_id/工单落库溯源），原 2 个断言保留 → 只增不减、无放宽，符合 T04 预授权。

### S5 合成评测集 A-EVAL60 — **PASS**
证据：`gen_factory_qa_eval.py` 连跑两次 cases.json/manifest.json 逐字节 diff=0（rc=0×2）；manifest synthetic:true、含派生来源指针（已读 data/factory/qa_eval/manifest.json）；60 题=可答 30+应拒 30（由 runner 60/60 与 case_id A-EV-001..060 佐证）；分母纪律 A-EVAL60 与 G-A60/CWRU-EXT20 不得互用（报告原文在场）。

### S6 A 评测 runner — **PASS**
证据：
- `run_eval_factory.py` ×2 → 各 60/60、rc=0，三指标逐行一致：引用正确率 100%（n=30，分母=答出题数）/拒答率 100%（n=30，分母=应拒答题数）/误拒率 0%（n=30，分母=可答题数，反向成对展示）。
- 步骤 0 清场：`run_eval_factory.py` L72-76 `_cleanup_artifacts` 移除 audit.jsonl/trace.jsonl；L80-87 SO_REUSEADDR 端口探针；L88+ 种子重建+活库映射校验（L88-106）。
- 反向红亲测：临时改 `rag.py` CONF_FLOOR=0.55→1.01 → runner rc=1、FAIL passed=30/60、引用正确率 0%（n=0）、误拒率转红；还原后 sha256 复位一致、回归 60/60 PASS → 指标非假绿。
- accept 检查1（A-EVAL60 两跑 diff=0）、检查2（runner 60/60×2 一致）、检查4（反向红）均 PASS（见下 S9）。

### S7 黄金集 schema+消费 — **PASS**（附 Minor-1）
证据：
- `golden_report()` 亲测：schema 七列冻结 `['id','query_text','answerable','citations_truth','question_type','cost_layer','note']`；缺文件→status=missing（rc=0、不假绿不假红）；空标注→status=suspended、kappa=None、annotated=0、不填估计值；报告含"与 A-EVAL60/CWRU-EXT20 不得互用"分母纪律与 A10 私藏指针登记。
- `eval_golden.py` L25-31 纯函数消费 base.eval.golden（citation_compare/cohens_kappa/kappa_ci），零重写；L78-80 标注值域保护 ValueError；L63-68 A M3 只消费 qa 行、inquiry 跳过计数。
- "同人隔时重标"措辞：在 ok（有标注出数）报告分支在场（`format_report` L189 via `rep['annotation_method']`；`test_factory_eval_golden.py:99` 断言），符合附件 D §5 防"误称人工双标"的立法意图。挂起分支（missing/suspended）未重复该措辞——见 Minor-1。

### S8 公开集接入 — **PASS**
证据：
- `cwru_spec.json` 头部字段亲测：source_url=`https://engineering.case.edu/bearingdatacenter`、official_title=`Bearing Data Center`、transcribed_at=`2026-11-20`、标注="公开数据集派生，合成 QA…"（铁律 1/8）；sha256=`22b76fede…3716` 与 `gen_factory_public_eval.py` L53 冻结常量一致。
- 篡改亲测：改 apparatus 一字段 → `--external cwru` 输出"checksum 校验失败…挂起不判不假绿"、rc=2；还原后 sha256 复位一致、工作区干净。
- `gen_factory_public_eval.py` 两次运行 cwru_eval.json diff=0（rc=0×2）；派生 20 题（cwru_eval.json）。
- 零出站：`check_network.py` PASS（17 白名单文件，run_eval_factory 的 127.0.0.1 自起自停 socket/urllib 为 T05 授权登记，登记≠豁免语义变更）；转录件/派生脚本无 requests/urllib/http.client/socket 出站字面量。
- C-MAPSS：诚实矩阵（IMPLEMENTATION_STATUS.md FR-A04 行）如实登记"范围外——公开页无逐子集数值表与 raw/ 不入库边界冲突"，与决策点 1"证实不可达则范围外登记"一致；按防兜圈子纪律第 6 条，不据缺席提 Critical。

### S9 通用 — **PASS**
证据（全部亲自执行）：
- 全量 `pytest tests/ -q` → **732 passed**，rc=0。
- `bash scripts/gate.sh` → **ALL PASS（27 项）**，PASS 1–27 齐全、FAIL=0、rc=0；源码 `grep -c "^run " scripts/gate.sh`=26 条 + 1 内联 pytest=27。
- `accept_a3_qa.py` ×2 → 各 **8/8 PASS**、rc=0、两次检查行逐行一致。
- `run_eval.py`（B 主口径）→ **60/60**、rc=0、零回归。
- `accept_skeleton.py` → **11/11 PASS**、rc=0。
- 三条 grep 扫描（分三条）：① `datetime.now|datetime.utcnow` in apps/factory = **0**；② `apps\.service` in apps/factory = **0**；③ `import apps|from apps` in base = **0**。
- `check_secrets`/`check_golden_deny`/`check_labels`/`check_no_skip`/`check_deps`/`check_network`/`check_doc_numbers` 均 PASS（gate 内用例 3/4/5/2/8/9/25）；测试 skip 计数=0；`check_deps` pip freeze==requirements.lock（79 项）、白名单 8 项零新增；`git diff am2-signoff -- requirements.txt` = 空。
- `check_doc_numbers.py` 真值 gate=27、PASS rc=0；阈值表 #19 新行（引用正确率≥95%/拒答率≥90%+误拒率反向、provisional、复冻时点=G-A60 标注后）与 #7 注记（CONF_FLOOR=0.55+权重，网格搜索挂起）均与 CHANGE-PLAN-A3-EVAL-v1 一致、带 provisional 状态；#10 行 n=20 语义未动。
- `check_health.py` → files_over_400=0（201 个 .py）；存量复杂度>15 共 58 处为报告制（D-T12-1 清单外，不 FAIL）。
- judge_lite.py 对 am2-signoff 零 diff（diff 行数=0）；`base/__version__`=1.1.0；B 侧 `git diff am2-signoff -- scripts/run_eval.py base/ apps/service/` = 空。

---

## ② Critical

**无（Critical=0）。**

判定依据：S1–S9 逐条 PASS；无铁律违反（合成标注/零 key/黄金集私藏/包不混装/检查不削弱/审批分离/不编造/规则替身标注全部有证据）；无假绿灯（反向红亲测成功转红并复位、sha256 篡改挂起亲测成功）；judge_lite 零 diff；B 侧零回归；基准环境伪影已排除。

---

## ③ Important

**无（Important=0）。**

---

## ④ Minor（一行一条）

- **Minor-1**：S7 黄金集挂起报告（status=missing/suspended）未重复"标注方式=同人隔时重标（协议随黄金集版本登记）"措辞，该措辞仅在 ok（有标注出数）报告分支在场（`apps/factory/eval_golden.py:154-163` 的 missing/suspended format_report 分支未含 `ANNOTATION_METHOD`，对比 `:189` ok 分支）。不阻塞：挂起态无一致率/kappa 输出、不涉及附件 D §5 所防的"误称人工双标"，且审计指令"拿不准 Important/Minor→按 Minor"。

---

## ⑤ 建议区（spec 外建议，不审不修不进复审）

1. 【措辞完整度，spec 外可选增强】若产品希望在挂起态报告也统一呈现标注协议，可在 `format_report` 的 missing/suspended 分支尾部附加一行 `ANNOTATION_METHOD`（一行、不改语义、不动挂起判定）；此为可选一致性增强，非本切片缺陷，留待用户/计划会话裁决。
2. 【置信度网格搜索】CONF_FLOOR/权重当前为 provisional 基线，网格搜索挂起待 G-A60 标注——按 spec S2 明确范围外，审计不调参、不提数值建议。
3. 【check_health 存量复杂度】58 处函数复杂度>15 为报告制（D-T12-1 拆解=清单外），建议总装期按需排期，不在本切片范围。

---

## ⑥ 结论（两态之一）

**Critical=0 且 Important=0，可提交用户签字。**

附：Minor 1 条（Minor-1，一行登记，不展开不修不进复审）。全部取证命令亲自复跑、不采信 RETURN 结论；取证后工作区干净、端口净态；审计到此停止，不修复、不复审。
