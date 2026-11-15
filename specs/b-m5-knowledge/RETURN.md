# RETURN — B M2 切片 5（知识管道 F-03 + F-05 最小集）执行报告

> **合成演示数据**：本切片全部数据/对抗集/验收输出均为合成演示数据（synthetic=1，seed=20261114）。
> 执行 agent 会话 2026-11-15；派发前置（B-S4 签收 ✓ + M0 签收 ✓ + gate 17 项基线 ✓）经 T00 复核满足。
> 本报告遵守 CHANGE-FIX-C1-CLOSE-v1 C2：叙事以「固定演示占位串」指代敏感字面量，引用输出已脱敏。

## 一、结论摘要

- T00–T14 全部完成；每任务一 commit（TDD 任务红绿拆分 a/b）。
- `accept_knowledge.py` 8/8 ×2 连跑一致；`gate.sh` 18 项 ALL PASS ×2；pytest 全量 **250 passed** ×2。
- 既有四验收（skeleton/tenant/gateway/observability）+ run_eval 60/60，迁移后全绿 ×2。
- RETRIEVAL_IMPL=**jieba**（M0 ADR-004 冻结结论 ①b：SQLite FTS5 + jieba 预分词；阶梯② 不触发）。
- 偏差清单见 §六（11 条，含 1 条当场自查纠偏）。

## 二、逐任务证据

| 任务 | 改动 | commit | 验证命令与输出 |
|---|---|---|---|
| T00 | 权威源 docs 覆盖 demo/docs（diff=0 验证）；PLAYBOOK/AGENTS 同步；归档 b-m3/b-m4 未跟踪件；AGENTS 当前阶段段替换；RETRIEVAL_IMPL 槽位确认（spec design §5 已填 jieba+ADR-004 版本注记）；gate 17 项基线 PASS | `915af5e`（归档）`92c6364`（同步+槽位+基线） | `diff -rq docs demo/docs` 除 demo/docs/adr 外零差异；gate.sh 基线跑 `ALL PASS（17 项用例）` |
| T01a | `tests/test_gen_data.py`（10 用例）红 | — | pytest 收集错误（模块缺失）=红证据 |
| T01b | `scripts/gen_data.py` + seed.py 改调 gen_data + test_seed/scoping 计数迁移 | `a909109` | `pytest tests/` 164 passed（全量） |
| T02a | `tests/test_knowledge.py`（13 用例：状态机穷举+KB-ID+FTS 挂点）红 | — | collection error=红 |
| T02b | `base/knowledge/store.py`（三表 DDL+状态机+FTS 重建/移除挂点）+ jieba==0.42.1 安装并登记 requirements.txt/lock（ADR-004/C05） | `303efa8` | test_knowledge 13 passed；全量 177 passed |
| T03a | `tests/test_chunk.py`（含种子知识状态测试）红 | — | collection error=红 |
| T03b | `base/knowledge/chunk.py` + `base/security/patterns.py`（三类注入模式）+ seed.py 知识落库（T02 步骤 3，依赖 chunk，随本任务收口） | `267466c` | test_chunk 11 passed；全量 198 passed |
| T05a | `tests/test_security_mask.py`（四模式正负样本）红（先行于 T04，解 chunk→mask 依赖，见偏差①） | `fa7cb06` | collection error=红 |
| T05b | `base/security/mask.py`（四模式常量表+身份证校验位+Luhn） | `7c59a9c` | mask/chunk 21 passed |
| T04a | `tests/test_knowledge_search.py`（published-only/零召回/七键/单语句结构断言）红 | `532edff` | collection error=红 |
| T04b | `base/knowledge/search.py`（RETRIEVAL_IMPL=jieba；单语句 SQL；AND→OR 召回兜底） | `1402116` | search 12 passed；全量 210 passed |
| T06a | `tests/test_output_validation.py` 红 | `9a73392` | collection error=红 |
| T06b | `base/security/validate.py` + main.py `finalize_answer`（chat 渲染后、返回前接入：数值溯源失败→fallback 降级不静默+PII 出口脱敏） | `214a8f0` | output_validation 10 passed；全量 220 passed |
| T07a | `tests/test_knowledge_api.py`（server 级 14 用例）+ test_rbac 扩展 4×5 穷举（C02）红 | `bc79b8c` | 20 failed=红 |
| T07b | rbac.py 加两行 + main.py 七端点（design §6 表逐字）+ CSV 导入部分成功语义 | `e51dd4c` | 40 passed；全量 243 passed |
| T08 | `data/synthetic/injection_knowledge_cases.json`（7 条）+ `tests/test_injection_knowledge.py`（零执行语义+结构断言）+ SQL 诱导模式扩展（三类结构不变） | `2895a63` | 6 passed；全量 249 passed |
| T09 | `scripts/accept_knowledge.py`（design §9 逐字，EXPECTED_CHECKS=8） | `d52322f` | 8/8 ×2 连跑一致（输出见 §三） |
| T10 | 零代码改动；四验收+run_eval ×2 全绿 | `3a5561a`（留档空 commit） | 输出：skeleton/tenant/gateway/observability 各「验收结论：全部 PASS」×2；run_eval `passed=60/60` ×2 |
| T11 | `secrets_scan_allowlist.txt` 增 `[gateway-check8]` 节（7 项逐字）；accept_gateway 单源读取（节缺失=显式 FAIL）；test_gateway 等价断言（单源==冻结 7 项）；check_deps 白名单登记 jieba | `19ba694` | 检查 17 8/8（`单源节=7 项`）；篡改反向：临时探针文件→检查 8 FAIL（leaks=[探针文件]）→删除→PASS=红绿取证 |
| T12 | IMPLEMENTATION_STATUS.md：F-03/F-05「已实现（Demo 薄层/最小集）」+边界逐条；FR-B02 更新 | `a24b11f` | 抽查 3 行+F-06 行不变 |
| T13 | gate.sh 用例 18（=accept_knowledge，C03）；check_network 登记 accept_knowledge.py（登记判定式，见偏差⑦）；control_plane_manifest 追加 6 新模块（30 文件）；protected_baseline 重算（43 文件） | `0c62996` | check_control_plane PASS / check_protected PASS / gate 18 项 ALL PASS |
| T14 | 终态回归 ×2 + 本报告 | （本 commit） | gate ×2 ALL PASS（18 项）；accept_knowledge ×2 8/8；pytest 250 passed；四验收+run_eval 全绿 |

## 三、accept_knowledge 完整输出 ×2

```
$ .venv/bin/python scripts/accept_knowledge.py   # 第 1 次
PASS 检查1 gen_data 两次 diff=0+计数 20/50+知识种子 37+前 3 项逐字
PASS 检查2 导入→发布→检索命中+引用形状七键齐全（doc_id=KB-1-038）
PASS 检查3 新版本发布后 v2 唯一召回+draft 检索不可见
PASS 检查4 废止后刚命中文档即时零召回
PASS 检查5 viewer 检索✓/viewer manage 403/svc search 403+denied 审计 1 行
PASS 检查6 CSV 合法行入库+脏行 per-row 明细+全脏行 422
PASS 检查7 注入样本检索带 flag+7 条端到端零执行语义（拦截率 100%）（cases=7）
PASS 检查8 chat 答案数值全溯源+篡改降级不静默+PII 脱敏（request_id=req-5b8886aa0d51）

共 8 项检查，8 项 PASS（期望 8）
验收结论：全部 PASS

$ .venv/bin/python scripts/accept_knowledge.py   # 第 2 次（连跑一致）
共 8 项检查，8 项 PASS（期望 8）
验收结论：全部 PASS
```

（两次运行 request_id 因 uuid 不同属预期；检查项判定逻辑与计数一致。）

## 四、RETRIEVAL_IMPL 槽位实现说明

- 槽位值：`RETRIEVAL_IMPL = "jieba"`（`base/knowledge/search.py`，与 spec design §5 冻结文本逐字一致；T00 确认该槽位在 spec 内已按 M0 ADR-004（2026-11-15，provisional）填入，实现未偏离）。
- 实现形态（ADR-004 ①b）：写入侧 `store.tokenize` 用 jieba 分词、空格拼接入 FTS5 默认 tokenizer 虚表；查询侧预分词后拼 MATCH 串，**AND 优先、零命中回退 OR**（仍为同一条 SQL，结构断言 `SELECT` 计数=1 守护）；score=bm25(knowledge_fts)，同分按 doc_id,seq 升序。
- 权限谓词进检索（S3 硬验收）：status='published' 过滤与 FTS MATCH 经 JOIN 在**同一条 SQL** 内（`build_search_sql` 结构断言+行为测试双证）；跨租户不可见由 per-tenant DB（open_tenant_db）结构性保证。
- 依赖：jieba==0.42.1（MIT）已入 requirements.txt + requirements.lock.txt（pip freeze 69 项一致，check_deps PASS；check_deps 白名单同步登记）。

## 五、TDD 红绿证据汇总

红（5 件，均为 collection error 或断言失败后才实现）：test_gen_data / test_knowledge / test_chunk / test_security_mask / test_knowledge_search / test_output_validation / test_knowledge_api（7 件）。绿：每件红绿转换后均跑**全量** pytest 再 commit（0005 规则）；全量计数演进 154→164→177→198→210→220→243→249→250，无中途红转绿后单文件提交。

## 六、偏差清单（没有写"无"）

1. **任务顺序微调**：T05（mask）先行于 T04（检索）执行——chunk.py 依赖 `mask.detect_pii`，若后做会使 T03b 的绿依赖未测实现；每任务红绿纪律各自完整保留。
2. **T02 步骤 3 随 T03b 收口**：seed.py 知识落库依赖 chunk 模块，故在 T03b 提交（而非 T02b）；test_chunk 内含种子知识状态断言。
3. **mask 测试样本红期勘误**（T05a 落盘后、T05b 实现前）：银行卡正样本改为 Luhn 可过样本、身份证负样本改为 <13 位（原 14 位样本与银行卡号段重叠，暴露模式表设计歧义）。属红期测试设计迭代，未在绿后改期望（CONSTRAINTS §3 不触发）。
4. **test_scoping 计数断言迁移**（3→50）：S10 授权"计数类断言授权迁移"覆盖面包含该文件（T01 明示件为 test_seed；本件同性质、强度只增不减——保留 P-1-001 逐字断言），登记供审计定性。
5. **检索排序断言细化**：初版假设全部同分，实测 bm25 分数不同属正常排序；改为按分数分组内校验 (doc_id,seq) 升序（红期细化，确定性语义不变）。
6. **注入模式第三类正则扩展**：T08 对抗集含 SQL 诱导句（INJ-K-006），原 shell 形正则未覆盖；扩展为"shell flag/路径 或 SQL 关键词"单模式（`INJECTION_PATTERNS` 仍三类、长度 3 冻断言不变；M0 口径注入样本不回归）。
7. **check_network 白名单登记 accept_knowledge.py**（0007 判定式）：C03 授权用例 18 的必然伴随件（新增验收脚本必撞网络扫描）；有先例（切片 2 T13/B-S3/B-S4 同类登记）∧ 只增不减（+1 文件）∧ 一行可回滚 ∧ 本 RETURN 显式申报 → 可登记交审计定性。
8. **CSV 导入口径**：spec S5 给 `doc_type` 参数，design §3 冻结表头 `title,type,content`——两者并存实现：表头必须为三列；body `doc_type` 提供时覆盖行 type，缺省时用行 type（行 type 非枚举→行级 error）。歧义登记供审计/计划会话定稿。
9. **知识种子数量口径**：design §2"30 FAQ+5 政策 published；额外 1 条 FAQ=draft、1 条政策=deprecated"实现为每租户 31 FAQ+6 政策（published 30/5 + 状态种子各 1），manifest 双记（faq_published=30/faq_draft=1 等），accept 检查 1 断言 37 docs。若计划会话读法为"总数 30/5 内含状态种子"需改口径（影响 gen_data 与 3 处断言）。
10. **T10 留档方式**：T10 无代码改动（回归确认任务），按"每任务一 commit"用 `--allow-empty` 留档（`3a5561a`）。
11. **当场自查纠偏（0009 教训自证）**：T11 起草 allowlist 节注释时写入了「固定演示占位串」字面量，被检查 8 扫中（`leaks=[secrets_scan_allowlist.txt]`）；随即按 C2 规则脱敏为指代词并复扫 `leaks=[]`。事故未出 T11 任务窗口、未产生任何带字面量的已提交版本。

## 七、终态取证状态补记（2026-11-15，T14 提交后）

- T13 后、RETURN.md 落盘前：`gate.sh` 18 项 ALL PASS ×2、`accept_knowledge` 8/8 ×2、pytest 250 passed —— 此为真实绿（§二/§三 所引即该组证据）。
- RETURN.md 落盘后的"交付树终态复扫"与净态复跑：检测到**并发会话碰撞**——另一会话正在跑 m0-lab key 轨实验（`m0-lab/endpoint_adapter.py` 监听 8000、`true_endpoint_eval.py`、`mock_model_server.py`），与 gate/pytest 抢占端口 8000/8001，终态复扫多次红全部为端口碰撞伪影（证据：`/tmp/gate_final3~5.log` 中 `端口 8000 被占用` / ConnectionRefused，且失败项每轮不同、无稳定缺陷特征）。
- 处置：按 PLAYBOOK §9/复利笔记 0009"发现非本会话进程→停，问用户，不排障"；用户裁决**暂缓**，key 轨实验让出端口后补做终态复扫（gate ×2 + accept_knowledge ×2 + pytest 全量）。**本切片代码交付据此视为完成，"终态绿"声明待补验后由用户/审计确认**（0008 规则：三者缺一绿不可声称——本条即为如实挂账）。
