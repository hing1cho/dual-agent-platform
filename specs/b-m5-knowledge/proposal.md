# Proposal — B M2 切片 5：知识管道（F-03 真实化 + F-05 最小集，B-S5）

> 日期：2026-11-15 ｜ 状态：已批准（B-S4 已签收，M1 出口达成；CHANGE-PLAN-B5-ADJ-v1）
> 角色：本 spec 由计划会话产出，执行交独立 agent，审计交另一新上下文（PLAYBOOK §5）。
> **派发前置**：① B-S4 已签收 ✓；② **M0 实验批次已签收（ADR-004 检索栈结论冻结）**——未满足不得派发（CHANGE-PLAN-B5-ADJ-v1 C05）。

## 为什么做这个

路线图 B-S5（M2 关键路径第一片）：F-03 知识管道真实化——CSV/FAQ/政策导入、版本链、发布态、分块、检索（栈按 ADR-004）、**权限谓词进检索**；FR-B02 租户知识接入；F-05 安全三节最小集随本切片落地（CHANGE-PLAN-B5-ADJ-v1：PII 自研薄层正则脱敏；注入防护=入库标记+引用渲染隔离+对抗回归）。同时替换切片 1 的数据桩：3×3 合成种子 → 20 商品/50 订单 pack 驱动生成器（附件 D §1/§2）。**判定逻辑零改动**：四级铁律与 judge 不触碰（FR-B03 路由真实化=B-S6）。

## 范围内

1. **pack 驱动生成器 `scripts/gen_data.py`**：每租户 20 商品（含 0 库存）/50 订单（5 状态覆盖）/FAQ 30（四类）/政策 5（含拆封不退、超期不退拦截条款）；前 3 商品与前 3 订单**逐字保持切片 1 种子值**（既有断言兼容）；固定 seed、ID 升序、两次生成 diff=0；manifest 可提交（仅 schema/数量/种子）。
2. **知识存储与版本链**：tenant DB 增 knowledge_docs/versions/chunks 三表 + FTS 索引；KB-ID（契约 §1 C04）；draft→published→deprecated 状态机（纯函数 TDD）；发布/废止同步重建索引（政策变更 5 分钟内生效=同步即时达成）。
3. **分块器**：FAQ 按 Q/A 对、政策按条款切分；入库注入模式扫描打标（`injection_flag`）。
4. **检索层**：FTS5 检索（实现按 ADR-004 槽位）；**published-only 索引策略**（未发布不可见、废止零召回）；**权限谓词进检索**（status/租户谓词与 MATCH 同语句，禁止检索后过滤）；引用格式（doc_id/version/seq）。
5. **知识 API + RBAC 加行**（C02）：导入/新版本/发布/废止（`knowledge:manage`，admin）+ 检索（`knowledge:search`，全人类角色；service ✗）。
6. **F-05 最小集**：输出校验（数值溯源纯函数，接入 /api/chat 渲染路径）、PII 脱敏薄层（中文模式表）、注入防护（知识内容=数据非指令：标记+引用渲染不进判定流程+对抗回归）。
7. **allowlist 单源化**（C03 授权）+ **gate 用例 18**（accept_knowledge）。
8. 一条命令验收 + 诚实矩阵 + 既有检查迁移（3→20/50 相关计数断言，授权迁移只增不减）。

## 范围外（禁止顺手做）

- **判定逻辑零改动**：judge/四级铁律/场景包逻辑不触碰；意图路由真实化=FR-B03（B-S6）；数字强制核验合成订单服务=FR-B04（B-S6）
- 检索结果接入对话回答（B-S6 消费）；S100 种子会话集（附件 D §2，B-S6/M3）；黄金集 G-B100（M3 标注）
- Presidio/LLM Guard/RAGFlow/向量库（C01 改判生产参考；GraphRAG 已拍板不进 Demo）
- 知识操作写审计 jsonl（B-S5 不做，诚实矩阵标注；chat 审计不变式零改动）
- 知识管理 UI（API-only，诚实矩阵标注）；跨租户知识共享/模板市场（F-10 P1）
- OCR/文档解析（FR-A02 属 A-S2；B 侧知识导入=文本内容直存，无解析层）

## 出口判据

1. `python3 scripts/accept_knowledge.py` 全绿（EXPECTED_CHECKS=8）。
2. 既有全绿：accept_gateway 8/8、accept_observability 8/8、accept_skeleton 11/11（迁移后）、accept_tenant 8/8、run_eval 60/60、pytest 全量、gate.sh **18 项**。
3. gen_data.py 两次 diff=0；切片 1 种子前 3 商品/订单逐字不变。
4. 版本链/发布态状态机穷举测试全绿；废止零召回与未发布不可见有行为级测试。
5. 诚实矩阵：F-03 行"已实现（Demo 薄层）"+F-05 行"已实现（Demo 最小集）"+边界如实。
6. 每任务一 commit（TDD 任务红绿拆分），RETURN.md 全证据。

## 口径引用

- F-03/F-05 定义与验收：共享底座规格 F-03/F-05 行（唯一来源）；F-05 验收=注入拦截率达标+校验不可旁路
- 切片判据：切片路线图 B-S5 行（含 M0 出口 ADR-04 引用）；FR-B02：PRD-B §5
- 裁决：CHANGE-PLAN-B5-ADJ-v1（C01 改判/C02 RBAC/C03 gate/C04 KB-ID/C05 ADR-004 槽位）；CHANGE-FIX-C1-CLOSE-v1 C2（allowlist 单源化+报告字面量纪律）
- 数据规格：附件 D §1/§2（生成器架构/数据规模）/§3（对抗样本：文档内嵌注入句）；契约 §1（KB-ID）/§3（时钟）/§6（审计不变式不触碰）
- 复用：F-03 自研薄层（复用清单改判先例）；判定顺序铁律 docs/solutions/0003
