# Proposal — A M2 切片：知识管道行业化（A-S2，引用底座@v1.0→v1.1 升级）

> 日期：2026-11-19 ｜ 状态：**已批准（2026-11-19 用户拍板=决策点三项全批：底座 v1.1/依赖三项/gate 26）**；派发前置=A M1 签收 ✓（am1-signoff）+变更单已批
> 授权链：路线图 A-S2 行（FR-A02/03/09；C4 范围约束=OCR 解析 P0 限定「表格型 PDF」，照片/手绘走人工补录链路并诚实矩阵标注）+PRD-A FR-A02/FR-A03/FR-A09 行+底座规格 F-03 行（唯一来源）+ADR-003（影像不达标→人工补录；文本层维持组合基线）/ADR-004（FTS5+jieba 已冻结进 base）+A M1 签收（am1-signoff）+排期原则（演示优先=顺序重排非范围裁剪）。

## 为什么是这一片

A M1 骨架签收后，A 侧第一个内容切片：把 base F-03 知识管道（B-S5 实现：版本链/发布态/FTS5+jieba/权限谓词）消费进 A 域并补行业增量——图纸/工艺卡**解析**（PDF 文本层）、**零件号/版本/工序分块元数据**、**工艺效期与工序级发布态**、ERP/MES 导出文件（CSV/Excel）**定时导入**。A 是 F-03 的第二个消费者，按 PLAYBOOK §2「底座二次消费者才提取」，本片含一次底座升级（v1.0.0→v1.1.0，chunks 加 metadata 槽位，走变更单+两侧契约测试）。

## 关键事实（研究结论，防拍脑袋）

1. **解析引擎=pdfplumber 单引擎**：spike 基线报告（spike-m0/parse_baseline_report.md）双引擎**均 120/120**（PyMuPDF 与 pdfplumber 各自满分）→ PyMuPDF 为 **AGPL**（契约 §10 许可证红线：AGPL/GPL 不进 Demo 依赖）→ **demo 只装 pdfplumber（MIT）**，红线自然消解；A M2 验收按 FR-A02 口径 ≥90%（分母=样本字段总数，限 PDF 文本层；M0 provisional，B-S9 复冻），不承诺复现 spike 的 120/120（那是 spike 冻结集的 M0 证据）。
2. **影像 OCR 不做**：ADR-003 裁决（tesseract 82.59%/PaddleOCR 88.89% 均<90%）→ 影像走人工补录链路，本片只在诚实矩阵登记（P2 若重启=PaddleOCR 首选+改善成像源）。
3. **检索栈零决策**：ADR-004 已冻结 FTS5+jieba 进 base（B-S5 落地），本片纯消费+A 侧谓词扩展。
4. **依赖安置**：pdfplumber==0.11.10（MIT）/reportlab（BSD，样本生成器）/openpyxl（MIT，Excel 导入）进 demo requirements+lock；check_deps 白名单三项只增不减（protected 改动，tasks 授权）。**样本生成器进 demo scripts/**（不同于 spike 的实验区安置）——理由：样本集须 demo 内一条命令可复现（可复现 Demo 承诺），reportlab 许可证干净。

## 范围内

1. **底座 v1.0.0→v1.1.0 升级**（CHANGE-PLAN-A2-BASE-v1）：knowledge_chunks 表加 `metadata TEXT DEFAULT NULL`（JSON 槽位，零件号/版本/工序/效期；**只加列=加字段合规**）+ create_document/create_version 透传 metadata（缺省 NULL=B 侧零影响）+ base/__version__ bump+契约测试同步+冻结记录追加 v1.1 条目。
2. **解析层 `apps/factory/parse.py`**：PDF 文本层字段抽取（pdfplumber；docs/solutions/0002 三件套=行锚定+标题排除+表格换行取值）；输出结构化字段 dict+逐字段置信来源（页码/行号，溯源用）。
3. **冻结样本集**：`scripts/gen_factory_parse_samples.py`（reportlab，seed 确定性，两次 diff=0）→ `data/factory/parse_samples/`（30 份合成机加工工艺卡/图纸 PDF=KV 版式 10+表格版式 10+图纸标题页 10；每份 7 真值字段：零件号/名称/版本/工序路线/材料/数量/效期止）+ truth.json + manifest（合成标注全覆盖）。
4. **解析达标断言**：对冻结样本集全量解析，字段准确率 ≥90%（分母=样本字段总数；分版式报告带 n）；故意削弱解析器→红（反向红亲测）。
5. **行业分块器+检索** `apps/factory/chunking.py + search.py`：工艺卡按工序段切分，chunk metadata 注入（零件号/版本/工序/效期止）；检索谓词下推（published+**效期窗口含 now**+**已发布工序白名单**与 MATCH 同语句，禁止检索后过滤——F-03 硬验收）；效期外零召回/未发布工序段零召回行为级测试（时钟注入可测双边界）。
6. **A 知识 API** `/factory/api/knowledge/*`：导入（含解析 PDF 上传形态+JSON 直存形态）/新版本/发布/废止/检索；RBAC=knowledge:manage（admin_f1）/knowledge:search（knowledge_engineer+admin——A M1 签收矩阵口径；原括注误列 approver，2026-11-19 用户拍板修正=审计 M-2 处置①）；版本链/废止零召回复用 base（A 侧行为级测试）。
7. **ERP/MES 导入**：CSV+Excel（openpyxl）批量导入工艺卡行；导入校验（必填/枚举/日期格式）+**脏数据不入库**（invalid 行零入库）+失败告警（导入报告 per-row errors+stderr 摘要）；`scripts/factory_import.py` 定时批量入口（可被外部调度器/cron 调用，Demo 不做常驻进程——诚实矩阵标注）。
8. **种子接线**：factory_demo.db 增 knowledge 系表（base ensure_schema）+ 种子=冻结样本经导入入口入库（端到端演示路径，不重复造种子）；test_seed 断言同步。
9. **gate 26 入列**：`scripts/accept_factory.py`（A 知识管道验收：解析达标/效期双边界/工序级发布态/导入校验/脏数据不入库/跨租户 absence）；gate.sh 25→26+G1 清单+check_doc_numbers 真值⑤联动（白名单文档 gate 总数行同步 26）。

## 范围外（禁止顺手做）

- **chat-lite 接检索**（三段式路由/RAG 问答/引用渲染=FR-A04，A M3；judge_lite/判定铁律零改动贯穿本片）
- 公开集 CWRU/C-MAPSS 接入、行业黄金集标注（A M3/人力项）；混合检索/向量库/GraphRAG（v1.1 牌②/已否决）
- 影像 OCR/PaddleOCR/人工补录工单工作流（P0 限定文本层 PDF；补录=诚实矩阵登记，工单=FR-A12 A M4）
- DWG 解析（P1）；同义词归一（F-03 槽位 Demo 暂空，诚实矩阵）；跨租户知识共享/模板市场（F-10 P1）
- B 侧知识行为零改动（B-S5 既有测试/accept_knowledge 零回归；metadata 列对 B 不可见=缺省 NULL）
- 知识管理 UI（API-only）；常驻定时进程（批量入口+外部调度器，诚实矩阵）

## 决策点（请用户随 spec 批准一并拍板）

1. **底座 v1.1.0 升级**（CHANGE-PLAN-A2-BASE-v1 随本 spec 附）：加字段级升级，B 侧消费者契约测试全绿义务。
2. **依赖三项**（pdfplumber/reportlab/openpyxl，MIT/BSD 许可证干净）进 demo requirements+lock+check_deps 白名单。
3. **gate 25→26**（accept_factory 入列；G1 清单/check_doc_numbers 联动同步）。

## 断言影响面盘点（0013 课二；逐文件 grep 预盘，执行 T00 复核落 EXECUTION-NOTES）

- **base/knowledge/{store,chunk}.py 改动** → control_plane manifest 两行重算+tests/test_knowledge.py 族零回归+tests/contract/test_base_version.py（1.0.0→1.1.0 同步）+tests/contract/test_consumer_a/b（schema 常量不变，须仍绿）+底座冻结记录文档追加条目。
- **seed.py 增量**（factory_demo.db knowledge 表+种子导入）→ test_seed.py 文件列表/表集合断言严格化同步+pen_test_tenant 不受影响（tenants 计数不变）。
- **check_deps.py** → ALLOWED_THIRD_PARTY 三项+protected_baseline 两行重算（check_deps+manifest pin）。
- **gate.sh 26** → protected 重算+G1 清单同步+check_doc_numbers 真值⑤=26（白名单 3 行 gate 总数声明须同步：CONSTRAINTS/G1 清单/README——起草时 grep 确认行号，执行 T09 同步）+IMPLEMENTATION_STATUS gate 计数行（如有）。
- **新增 scripts/gen_factory_parse_samples.py+factory_import.py+apps/factory/{parse,chunking,search}.py+routers/knowledge.py** → check_network 扫描域（禁出站字面量；无网络调用点）+check_deps AST 扫描（新依赖 import 白名单）+manifest 新文件登记+protected（scripts/check_* 之外不受影响，tests/factory 新测试登记）。
- **data/factory/parse_samples/**（30 PDF 二进制+truth.json+manifest）→ check_secrets 扫描（PDF 二进制含合成标注文本，无 key 形态）；check_labels 不扫二进制（合成标注由 truth.json/manifest 字段+pytest 断言承载，登记）。
- **requirements.txt/lock** → check_deps pip freeze 一致性（装后 pip freeze 刷新 lock，同 commit）。

## 出口判据

1. `scripts/accept_factory.py` 全绿（gate 用例 26，EXPECTED_CHECKS=9）。
2. 解析达标：冻结样本集字段准确率 ≥90%（分版式带 n）+反向红亲测。
3. 效期双边界（过期零召回/未生效零召回）+未发布工序段零召回+废止零召回+版本回溯，行为级测试全绿。
4. 导入校验：invalid 行零入库+失败告警报告+脏数据反题亲测。
5. 既有全绿：gate 26 ALL PASS ×2+run_eval 60/60 ×2+十一验收 11/11+pytest 全量（B 侧零回归）。
6. 诚实矩阵：F-03 行更新（A 侧消费+v1.1）+A 节 FR-A02/03/09 行+影像人工补录边界+同义词归一暂空+定时导入形态边界。
7. 每任务一 commit（TDD 红绿留证）+RETURN.md 全证据+**停止交审计**。
