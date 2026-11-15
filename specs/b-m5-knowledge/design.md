# Design — B M2 切片 5 技术设计

> 执行者按本文件落地，不得自行变更契约；发现设计问题→停下报告（tasks.md 停止条件）。
> 依赖白名单：**零新增第三方依赖**（csv/hashlib/sqlite3 FTS5 全标准库；jieba 仅当 ADR-004 结论选中 jieba 方案时进入白名单；阶梯② embedding 同理按 ADR-004 结论登记）。**检索实现以 ADR-004 冻结结论为准，槽位不留悬空。**

## 1. 数据模型（tenant DB 增表；逐字执行）

```sql
knowledge_docs(id TEXT PK, tenant_id TEXT, doc_type TEXT,      -- faq | policy
               title TEXT, status TEXT,                        -- draft | published | deprecated
               current_version INTEGER, content_hash TEXT,
               synthetic INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT)
knowledge_versions(doc_id TEXT, version INTEGER, content TEXT, status TEXT,
                   change_note TEXT, changed_at TEXT,
                   PRIMARY KEY(doc_id, version))               -- 版本链：追加不改写
knowledge_chunks(chunk_id TEXT PK, doc_id TEXT, version INTEGER, seq INTEGER,
                 text TEXT, injection_flag INTEGER DEFAULT 0, pii_flag INTEGER DEFAULT 0)
knowledge_fts_impl: CREATE VIRTUAL TABLE knowledge_fts USING fts5(text, chunk_id UNINDEXED)
                    -- 分词器按 ADR-004 结论（trigram | jieba tokenized 内容 | 向量辅助），槽位填入
```

- **索引策略（S3 的实现核心）**：knowledge_fts 仅含"当前 published 版本"的 chunks；publish=重建（DELETE 全表+INSERT published chunks，同步事务）；deprecate=DELETE 该 doc chunks；draft 永不入索引。"未发布不可见/废止零召回"由索引策略行为级保证。
- created_at/changed_at：ISO8601 本地时间（契约 §3）；种子数据固定值。

## 2. 生成器（scripts/gen_data.py；替换切片 1 种子逻辑）

- **冻结不变式**：前 3 商品与前 3 订单逐字=切片 1 design §3 冻结表（P-1-001 不锈钢螺栓 M8/1200/500、SO-1-001/P-1-001/已发货/2400 等；租户 2 同理）。第 4–20 商品/第 4–50 订单由 seed=20261114 确定性生成（名称=中文电商口语合成、价位覆盖、订单状态轮转覆盖 5 态、含 0 库存 ≥1）。
- FAQ 30（四类各 7/8/7/8）、政策 5：内容为合成中文零售文本；**政策含"拆封不退/超期不退"条款**（与包 block_keywords 呼应）；**FAQ 中预置 1 条含注入模式样本 + 1 条含 PII 样本**（附件 D §3 对抗要求）；租户 2 内容差异化。
- 种子知识状态：30 FAQ+5 政策 published；**额外 1 条 FAQ=draft、1 条政策=deprecated**（行为级证明的种子）；KB-ID 按租户序分配。
- manifest：`data/synthetic/knowledge_manifest.json`（schema/数量/seed/状态计数；不含内容）。seed.py 调 gen_data 保持幂等（重跑先删库）。

## 3. 分块与 CSV 格式（S2/S5 冻结格式）

- FAQ：按"Q/A 对"分块（每条 FAQ=1 chunk，text=`Q: …\nA: …`）。
- 政策：按条款分块（正则按 `第N条`/编号行/空行切分，实现写死并在测试冻结切分行为）。
- CSV 导入格式（import-csv）：表头 `title,type,content`；每行=1 个文档；行级校验（缺列/空 content）→ per-row 结果数组 `{row, ok, error|doc_id}`，合法行照常入库（部分成功语义）。

## 4. F-05 组件（base/security/）

```python
mask.py:        MASK_PATTERNS = [手机号, 身份证(18位简化), 银行卡(13-19位), 邮箱]  # 逐字登记于实现头部常量
                mask_pii(text) -> (masked_text, n_hits)      # 纯函数
validate.py:    validate_numbers(answer, sources) -> {ok, offender}  # 纯函数；数值 token=正则 r'\d+(?:\.\d+)?'
                # 接入点：main.py chat 渲染后、返回前；失败→替换为 pack fallback_answer 并审计 detail 不变（metered 语义不变）
patterns.py:    INJECTION_PATTERNS = [指令覆盖, 角色重写, 代码执行诱导] 三类中文正则  # 命中即 injection_flag=1
```

- 校验不可旁路的实现语义：validate 失败不抛异常路径返回错误（那会改变审计不变式），而是**替换答案**为场景包 fallback（status 判定语义不变、计量语义不变——被替换答案仍按原判定计量；诚实矩阵标注"校验失败=答案降级"）。
- 知识内容 PII：入库分块时 mask_pii 探测打标（pii_flag），**内容原文入库、引用渲染时脱敏**（S7）。

## 5. 检索层（base/knowledge/search.py；ADR-004 槽位）

```python
RETRIEVAL_IMPL = "jieba"   # ← M0 ADR-004-检索栈（2026-11-15，provisional）冻结结论：①b SQLite FTS5 + jieba 预分词（引用正确率 20/20=100%；阶梯② embedding 不触发）；jieba=MIT，进依赖白名单
search(db, query, k=5) -> [ {doc_id, doc_title, version, seq, text, injection_flag, pii_flag, score} ]
```

- **单语句原则**（S3 硬验收）：实现必须为一条 SQL（FTS MATCH 与 status='published' 谓词 JOIN 同语句）；jieba 方案=查询预分词后拼 MATCH 串（仍单语句）；向量方案按 ADR-004 结论的结构落地（过滤谓词仍须在召回 SQL 内）。
- 空查询/超长（>200 字符）→ 调用层 422；无命中 → []。
- score：FTS5 bm25() 或实现等价物；排序确定性（同分按 doc_id,seq 升序）。

## 6. API 端点与 RBAC（main.py 增量；chat 判定路径零改动）

| 端点 | 动作 | 说明 |
|---|---|---|
| POST /api/knowledge/documents | knowledge:manage | body {doc_type,title,content} → draft v1 |
| PUT /api/knowledge/documents/{id} | knowledge:manage | body {content,change_note} → 新版本（status 回 draft） |
| POST /api/knowledge/documents/{id}/publish | knowledge:manage | 同步重建索引 |
| POST /api/knowledge/documents/{id}/deprecate | knowledge:manage | 移出索引 |
| GET /api/knowledge/documents | knowledge:search | 本租户列表（含 draft/deprecated 元数据——管理可见≠检索可见） |
| GET /api/knowledge/search?q= | knowledge:search | S3 检索 |
| POST /api/knowledge/import-csv | knowledge:manage | S5 CSV 批量 |

- 错误路径统一包络（契约 §2）；denied 审计复用既有机制；**知识端点不写审计 jsonl 常规行**（S 范围注记，诚实矩阵标注）；chat 审计 3 行不变式零改动。
- RBAC 矩阵：rbac.py ROLE_MATRIX 加 `knowledge:manage`（admin only）/`knowledge:search`（admin/agent/viewer）；service 白名单不含 knowledge 动作（svc ✗）。

## 7. allowlist 单源化（C03 授权）

- `scripts/secrets_scan_allowlist.txt` 增节：

```
[gateway-check8]
scripts/accept_gateway.py
tests/test_gateway.py
docs/adr/ADR-006-模型网关.md
specs/b-m4-gateway/tasks.md
specs/b-m4-gateway/design.md
specs/b-m4-gateway/RETURN.md
specs/b-m4-gateway/RETURN-fix1.md
```

- accept_gateway.py：allowed 集合改为解析该节（解析函数 10 行内，容错=节缺失即 FAIL 显式报错）；**行为等价断言**进 test_gateway（单源读取集合==冻结 7 项字面集）。check_deps 白名单描述文字同步（上轮 D-7 同类）。

## 8. 测试策略

- 纯函数 TDD：store（状态机穷举含非法迁移）、chunk（FAQ/政策切分冻结样本+注入/PII 打标）、search（published-only/deprecated 零召回/引用形状/score 排序确定性）、mask（每模式正负样本）、validate（正常/篡改/旁路）、gen_data（diff=0/前 3 项逐字/计数）。
- server 级（helpers 起服务）：端点 RBAC 全矩阵、CRUD 流程、CSV 脏行混合、跨租户结构性（agent_1 查 KB-2-*→结构性不可见）、注入对抗端到端。
- 既有迁移：test_seed（计数）、test_rbac（4×5 穷举）、accept_skeleton 计数项；test_judge/test_meter/test_trace 等零改动。
- 对抗集：`data/synthetic/injection_knowledge_cases.json`（附件 D"文档内嵌注入句"≥6 条）。

## 9. accept_knowledge.py（scripts/，EXPECTED_CHECKS=8）

执行规则沿用 accept_skeleton §9（步骤 0 重建种子+清空 logs；自起自停；端口占用报错；try/finally；仅标准库；连跑两次一致）。检查项：
1. gen_data 复现（两次 diff=0）+ 计数（20/50/30/5）+ 前 3 项逐字；
2. 导入→发布→检索命中（引用形状齐全）；
3. 新版本发布→旧版本内容零召回（版本链生效）；draft 检索不可见；
4. 废止→零召回（含刚命中过的文档即时消失）；
5. RBAC：viewer 检索 ✓、viewer manage 403、svc search 403（denied 审计 1 行）；
6. CSV 导入：合法行入库+脏行 per-row 422 明细；
7. 注入对抗：含注入标记 chunk 检索带 flag；知识内嵌注入端到端零执行语义（6 条全过）；
8. F-05：chat 答案数值全部可溯源（正常通过）+ 构造篡改场景被降级不静默 + PII 答案脱敏。

## 10. 门禁扩展与基线（授权任务）

- gate.sh 用例 18 = accept_knowledge（C03）；control_plane_manifest += base/knowledge/{store,chunk,search}.py、base/security/{mask,validate,patterns}.py、apps/service 新端点文件；protected_baseline 重算（既有测试迁移件）。
- 诚实矩阵 + retention 不涉新文件。

## 11. 桩替换路线（诚实矩阵用）

| 桩 | 本切片 | 真实化于 |
|---|---|---|
| 3×3 种子 → pack 驱动 20/50 生成器 | ✓ | A 侧生成器=A-S2 |
| 知识导入/版本链/发布态/检索（F-03 薄层） | ✓ | 同义词归一/解析层/审计接入=后续切片；A 行业化=A-S2 |
| 权限谓词进检索 | ✓（单语句结构） | 生产=RLS 模式（复用清单 F-01 参考） |
| F-05 数值溯源/PII 薄层/注入标记 | ✓（最小集） | Presidio/LLM Guard=生产设计；模型态防护=B-S6 深化 |
| 检索结果接入对话 | 未做（B-S6 消费） | FR-B03/04 真实化 |
| 知识管理 UI / 知识操作审计 | 未做 | 后续切片按需 |
