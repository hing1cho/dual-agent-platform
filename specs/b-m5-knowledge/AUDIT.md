# AUDIT — B M2 切片 5 知识管道（F-03 + F-05 最小集）审计

> **合成演示数据**：本审计全部取证命令与输出均针对合成演示数据（synthetic=1，seed=20261114），非生产数据。
> 审计模式：只读（不写代码、不修问题、不改测试）；本文件为唯一交付物。
> 审计上下文：新会话、独立 agent（PLAYBOOK §5）；审计期间端口 8000/8001 经 `lsof` 检测空闲，无 m0-lab/其他会话抢占（符合 审计补充 §1 时序要求）。

## 取证时序与基线确认

- 端口检查：`lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(8000|8001)'` → 无输出（端口空闲）。
- RETURN §七「终态绿待补验」挂账项补验：审计自身 `gate ×2 + accept_knowledge ×2 + pytest 全量` 全绿 ⇒ **「终态绿已由审计补验确认」**，挂账关闭。

---

## 一、S1–S10 逐条审计（含三要素：条款 / 亲跑命令与输出 / 代码位置）

### S1 数据生成器（pack 驱动）
- **判据**：每租户 20 商品（≥1 个 0 库存、多价位）/50 订单（5 状态覆盖）/FAQ30/政策5；前 3 商品/订单逐字=切片 1 design §3 冻结表；两次 diff=0；manifest 不含内容。
- **亲跑命令与输出**：
  - `accept_knowledge` 检查1 → `PASS 检查1 gen_data 两次 diff=0+计数 20/50+知识种子 37+前 3 项逐字`。
  - `pytest tests/test_gen_data.py` → 全绿（diff=0、计数、前 3 项逐字、0 库存、5 状态、manifest 结构、tenant2 差异化）。
- **代码位置**：`scripts/gen_data.py`、`tests/test_gen_data.py`。
- **交叉核对**：`test_first3_products_orders_verbatim` 断言（`P-1-001/002/003`、`SO-1-001/002/003` 六行）与 `specs/b-m1-skeleton/design.md §3` 冻结表**逐字一致**；`test_manifest_structure` 断言 `faq_published=30/faq_draft=1/policy_published=5/policy_deprecated=1` 且不含内容字面量。
- **结论**：PASS。

### S2 知识存储与版本链（F-03）
- **判据**：KB-ID、status=draft/published/deprecated、版本链追加不改写、publish 同步重建 FTS、deprecate 移出索引、非法迁移 → 422。
- **亲跑命令与输出**：
  - `accept_knowledge` 检查2/3 → `导入→发布→检索命中`、`新版本发布后 v2 唯一召回+draft 检索不可见`。
  - `pytest tests/test_knowledge.py` → `13 passed`；`test_illegal_transitions_rejected` 覆盖 `draft→deprecated / 同版本重复发布 / deprecated→publish / 废止后再发布` → 422。
- **代码位置**：`base/knowledge/store.py`（状态机纯函数 + FTS 重建/移除挂点）。
- **结论**：PASS。

### S3 检索层（F-03 硬验收）
- **判据**：top-k=5 七键 `doc_id/doc_title/version/seq/text/injection_flag/score`；published-only；draft/deprecated 零召回；**status/租户谓词与 MATCH 同一条 SQL**（禁止内存过滤）；无命中 → []；空/超长 → 422。
- **亲跑命令与输出**：
  - `accept_knowledge` 检查2/4/5 → 检索命中七键齐全、废止即时零召回、viewer 检索✓/svc search 403。
  - `pytest tests/test_knowledge_search.py` → 全绿（published-only、零召回、七键、排序确定性）。
- **代码位置**：`base/knowledge/search.py`。**结构断言**：`_SEARCH_SQL` 单语句 `… FROM knowledge_fts f JOIN … WHERE knowledge_fts MATCH ? AND d.status = 'published' ORDER BY score, d.id, c.seq LIMIT ?`；AND 零命中回退 OR 仍复用同一 `_SEARCH_SQL`（结构断言 `build_search_sql`）。
- **结论**：PASS（单语句原则成立）。

### S4 知识 API 与 RBAC（C02 加行）
- **判据**：`knowledge:manage`（admin）/ `knowledge:search`（admin/agent/viewer；service ✗）→ 403 + denied 审计；切片 2 矩阵零改动；4 主体×5 动作穷举。
- **亲跑命令与输出**：
  - `accept_knowledge` 检查5 → `viewer 检索✓/viewer manage 403/svc search 403+denied 审计 1 行`。
  - `pytest tests/test_rbac.py` → `test_matrix_exhaustive_4_principals_x_5_actions` 参数化穷举，含 `svc×knowledge` 全组合（manage/search 均 False）。
- **代码位置**：`base/tenants/rbac.py`。**git diff 915af5e..HEAD**：唯一改动为矩阵加 `knowledge:manage`/`knowledge:search` 两行（**RBAC 加行仅限 C02 两行**，逻辑零削弱）；切片 2 既有行（chat:send/dashboard:view/admin:users）未动。
- **结论**：PASS。

### S5 CSV 批量导入（FR-B02）
- **判据**：body `doc_type` + 表头 `title,type,content`；行级错误 per-row 422 明细，合法行不受牵连（部分成功）。
- **亲跑命令与输出**：
  - `accept_knowledge` 检查6 → `CSV 合法行入库+脏行 per-row 明细+全脏行 422`。
  - `pytest tests/test_knowledge_api.py` → `test_csv_import_mixed_rows_partial_success`（混合脏行部分成功）、`test_csv_import_all_dirty_422`（全脏 → 422）。
- **代码位置**：`apps/service/main.py` import-csv 端点、`base/knowledge/store.py`。偏差⑧（doc_type 覆盖行 type、缺省用行 type、非枚举→行级 error）按执行定稿，与 design §3/§7 并存语义一致。
- **结论**：PASS。

### S6 F-05 输出校验（数值溯源，校验不可旁路）
- **判据**：答案每数值 token 必存在于来源集合；失败=整条答案降级 fallback（不静默放行）。
- **亲跑命令与输出**：
  - `accept_knowledge` 检查8 → `chat 答案数值全溯源+篡改降级不静默+PII 脱敏`。
  - `pytest tests/test_output_validation.py` → 全绿（正常/篡改/旁路）。
- **代码位置**：`base/security/validate.py`（`validate_numbers` 纯函数，`NUM_TOKEN_RE=\d+(?:\.\d+)?`）；`apps/service/main.py:106` `finalize_answer` —— `validate_numbers` 失败即 `answer = fallback_answer`（降级替换，**非静默**）+ `mask_pii` 出口脱敏（line 373 接入 chat 渲染路径）。
- **结论**：PASS（校验不可旁路成立）。

### S7 F-05 PII 脱敏（自研薄层，C01）
- **判据**：四模式（手机号/身份证/银行卡/邮箱）替换为 `***`；内容原文入库、引用渲染时脱敏；入库 `pii_flag` 打标。
- **亲跑命令与输出**：`accept_knowledge` 检查8（PII 脱敏）+ `pytest tests/test_security_mask.py`（每模式正/负样本各 ≥2）。
- **代码位置**：`base/security/mask.py`。`MASK_PATTERNS` 四模式常量；身份证 GB11643 加权校验、银行卡 13–19 位+Luhn 暗校验（解决号段重叠歧义，对应偏差③）；`mask_pii`/`detect_pii` 纯函数。
- **结论**：PASS。

### S8 F-05 注入防护（外部内容不作为指令）
- **判据**：三类中文注入模式扫描打标（标记不阻断入库）；引用转义展示、不进 judge 意图匹配、不 import judge；端到端零执行语义（拦截率 100%）。
- **亲跑命令与输出**：
  - `accept_knowledge` 检查7 → `注入样本检索带 flag+7 条端到端零执行语义（拦截率 100%）（cases=7）`。
  - `pytest tests/test_injection_knowledge.py` → 全绿。
- **代码位置**：`base/security/patterns.py`（`INJECTION_PATTERNS` 恰三类：指令覆盖/角色重写/代码执行诱导+SQL）；`grep -rn "import judge" base/knowledge/ apps/service/main.py` → **NONE**（检索调用点零 import judge，结构断言成立）。
- **结论**：PASS。

### S9 allowlist 单源化（CHANGE-FIX-C1-CLOSE-v1 C2 落点）
- **判据**：`accept_gateway` 检查8 `allowed` 从 `secrets_scan_allowlist.txt [gateway-check8]` 读取（7 项）；扫描逻辑/排除集/MARKERS 零改动；篡改反向仍红。
- **亲跑命令与输出**：
  - `accept_gateway` 检查8 → `单源节=7 项` + `leaks=[]`。
  - `gate.sh` 用例4/17 → PASS；gate 全量 ×2 绿。
- **代码位置**：`scripts/accept_gateway.py`、`scripts/secrets_scan_allowlist.txt`。`[gateway-check8]` 节恰 7 项（accept_gateway.py/test_gateway.py/ADR-006/…/RETURN-fix1.md），与 design §7、accept 输出三方一致。
- **结论**：PASS。

### S10 既有检查迁移与诚实矩阵（不削弱）
- **判据**：计数类断言授权迁移只增不减（首行值断言不变）；gate 18 项全 PASS；诚实矩阵 F-03/F-05 + 边界如实。
- **亲跑命令与输出**：
  - `gate.sh` ×2 → `ALL PASS（18 项用例）`，0 FAIL。
  - `IMPLEMENTATION_STATUS.md`：F-03「已实现（Demo 薄层）」、F-05「已实现（Demo 最小集）」均含边界行（无 OCR 解析层/无同义词归一/知识操作未写审计常规行/管理无 UI；F-05 边界：模式表覆盖有限/无模型态防护）。
- **代码位置**：`tests/test_scoping.py`、`IMPLEMENTATION_STATUS.md`。**git diff 915af5e..HEAD** 该文件唯一改动为订单计数 `3→50`（两处，注释"B-S5 T01 授权迁移"），`P-1-001 == 不锈钢螺栓 M8` 逐字断言**完整保留**（强度只增）。
- **结论**：PASS。

---

## 二、Critical（阻塞级）

**0 项。**

核查项：S1–S10 全 PASS；铁律 5（场景包不跨产品混装 + 知识 per-tenant DB 结构性隔离，accept 检查5 跨租户核验）/ 铁律 6（检查不削弱，gate 检查12 防削弱 PASS、无断言删除）/ 铁律 9（judge.py/meter.py/retail_aftersales.json `git diff 915af5e..HEAD` 输出为空，零触碰）均未违反；无假绿灯（RETURN 含命中字面量——RETURN 仅以「固定演示占位串」指代，且 accept_gateway 检查8 `leaks=[]`、gate 检查4 无 key 落盘均 PASS）。

## 三、Important（本切片须修的真实缺陷）

**0 项。**

## 四、Minor（登记一行）

1. **`tests/test_rbac.py:1` 文档串陈旧**：模块 docstring 写「4 主体角色×3 动作全组合穷举」，但参数化测试实际为 `test_matrix_exhaustive_4_principals_x_5_actions`（C02 加两行后应为 ×5）。功能正确（4×5 穷举齐备），仅描述文字未随授权迁移更新。建议随下次改动同步，不构成缺陷。

## 五、建议区（spec 外意见，不计入分级）

- **偏差文本与执行定稿分离**：偏差⑥/⑧/⑨ 中若干设计歧义（CSV doc_type 与表头 type 并存、知识种子数量口径=37）按"执行定稿"裁定且 spec 文本不回写（历史件纪律）。建议在后续切片 spec 修订时把 design/specs 文本与既成执行口径对齐，降低跨会话读解成本（非阻塞）。
- **范围外桩如实挂账**：解析层 / 同义词归一 / 知识操作审计常规行 / 知识管理 UI / 检索结果接入对话（B-S6）均未做，诚实矩阵已逐条标注边界。按防兜圈子纪律，范围外桩缺失不据以提 Critical，仅记录供后续切片承接。
- **铁律 1 覆盖**：本审计文档依铁律 1 扩展（全部 .md 交付物加合成标注行）在文首标注，建议 demo 侧同类审计/报告件同样加标注行以一贯。

## 六、偏差清单核验（对照审计补充 §2 裁定）

| # | 偏差 | 审计核验结果 |
|---|---|---|
| 1 | T05 先于 T04 | git 序 `fa7cb06/7c59a9c`（T05a/b）早于 `532edff/1402116`（T04a/b）；各自红绿证据齐全 | 合规 |
| 2 | T02 步骤3 随 T03b 收口 | `267466c`（T03b）提交含 seed 知识落库；test_chunk 含种子状态断言 | 合规 |
| 3 | mask 测试样本红期勘误 | `mask.py` Luhn 暗校验落地（号段重叠歧义已解决），未在绿后改期望 | 合规 |
| 4 | test_scoping 3→50 | git diff 仅计数断言 3→50（两处），`P-1-001` 逐字断言保留 | 授权成立 |
| 5 | 检索排序断言细化 | 同分按 (doc_id,seq) 升序，确定性语义不变 | 合规 |
| 6 | 注入第三类扩展（SQL） | `patterns.py` 第三类含 SQL 关键词，仍三类结构+长度 3 冻断言未破 | 合规 |
| 7 | check_network 登记 accept_knowledge.py | `scripts/check_network.py` 白名单 +1 文件，注释"登记≠豁免语义变更" | 合规 |
| 8 | CSV doc_type 与 type 并存 | 实现与 design §3/§7 并存语义一致，脏行 per-row 未变 | 按执行定稿（SIGNOFF） |
| 9 | 知识种子数量口径=37 | manifest 双记（faq_published=30/faq_draft=1/policy_published=5/policy_deprecated=1）；库内 30+5 published+1 draft+1 deprecated=37；accept 检查1 断言 37 | 按执行定稿 |
| 10 | T10 空提交留档 | `3a5561a` 零代码改动留档 commit，无夹带 | 合规 |
| 11 | 当场自查纠偏（字面量泄漏） | RETURN 自述撞检查8→脱敏→复扫 `leaks=[]`；git 历史无带字面量提交版本 | 合规且表扬 |

---

## 七、两态结论

**PASS（达签字门槛）。**

- 取证结论：pytest **250 passed**；accept_knowledge **8/8×2**；accept_gateway/observability/tenant **8/8**；accept_skeleton **11/11**；gate.sh **18/18×2（0 FAIL）**。
- 铁律/范围纪律核验：judge/meter/场景包零触碰（git diff 空）、RBAC 仅加 C02 两行、检索单语句且调用点零 import judge、判定逻辑未削弱、合成标注全覆盖、依赖白名单仅 ADR-004 引入 jieba。
- 分级：Critical=0、Important=0 ⇒ 满足签字门槛（"Critical=0 且 Important=0"）。
- RETURN §七「终态绿待补验」挂账项已由本审计补验确认（gate×2 + accept_knowledge×2 + pytest 全量全绿）。

**签字建议**：建议用户按 PLAYBOOK 流程对切片 5 进行 merge 与验收签字；Minor（文档串陈旧）不阻塞，可随后续改动顺带修订。
