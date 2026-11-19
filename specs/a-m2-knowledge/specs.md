# Specs — A M2 行为规格（WHEN-THEN）

> 审计第一段逐条核验本文件。判定逻辑零改动贯穿全部条目（judge_lite/四级铁律/场景包/chat-lite 不触碰；检索接入 chat=A M3）。

## S1 底座 v1.1.0 升级（CHANGE-PLAN-A2-BASE-v1；只加字段）

- WHEN base/knowledge/store.py 的 ensure_schema 建表
  THEN knowledge_chunks 表含 `metadata TEXT DEFAULT NULL` 列（JSON 槽位）；既有 B 侧行为/测试零改动（B 分块不产 metadata=NULL）。
- WHEN create_document/create_version 收到含 `metadata` 键的 chunk dict
  THEN 该值 JSON 序列化透传入库；无 `metadata` 键 → 入库 NULL（B 调用点逐字不变）。
- WHEN `from base import __version__`
  THEN == "1.1.0"；tests/contract/test_base_version.py 同步；两侧消费者契约测试（test_consumer_a/b）全绿；底座冻结记录文档追加 v1.1.0 条目（变更内容/日期/授权变更单号）。
- WHEN A/B 两侧全量 pytest
  THEN 零回归（B 侧 532+ 基线全绿）。

## S2 解析层（FR-A02，pdfplumber 单引擎）

- WHEN `apps/factory/parse.py::parse_pdf(path)` 对文本层 PDF 工艺卡执行
  THEN 返回 `{"fields": {字段名: 值}, "sources": {字段名: {"page": n, "line": n}}}`；字段集=零件号/名称/版本/工序路线/材料/数量/效期止；抽取用 docs/solutions/0002 三件套（行锚定+标题排除+表格换行取值）；解析器零网络调用。
- WHEN 文本层缺失（扫描件形态，无文本可抽）
  THEN 返回 `{"fields": {}, "sources": {}, "text_layer": False}`——不抛异常不猜值（影像走人工补录链路，诚实边界）；调用方按"解析失败"入补录台账语义处理（本片=标记字段空）。
- WHEN 任意字段抽取
  THEN 不编造：抽取值必须来自 PDF 文本层匹配（无匹配=字段缺失，非空串非默认值）。

## S3 冻结样本集（data/factory/parse_samples/）

- WHEN `python3 scripts/gen_factory_parse_samples.py`（seed=20261119）
  THEN 生成 30 份合成机加工工艺卡/图纸 PDF（KV 版式 10+表格版式 10+图纸标题页 10）+truth.json（每份 7 字段真值）+manifest（仅数量/种子/版式计数，合成标注全覆盖）；两次运行 diff=0；PDF 内含「合成演示数据」标注文本（铁律 1）。
- WHEN 样本集入库 git
  THEN PDF 二进制+truth.json+manifest 一并提交（可复现=生成器随 demo；黄金集纪律不适用=纯合成且带标注，E4 不触发）。
- WHEN truth 字段与版式分布
  THEN 30×7=210 字段；三版式各 n=10；零件号含 TK-2026-xxx 形态（含 ADR-004 已知的子串碰撞教训形态至少 1 例，作为对抗样本）。

## S4 解析达标（FR-A02 验收口径）

- WHEN 对冻结样本集全量执行 parse_pdf 并与 truth.json 比对（去空白归一精确匹配）
  THEN 字段准确率 ≥90%（分母=210；分版式报告各 n=70，带 n 与耗时）；达标值进阈值基线表登记（M0 provisional，B-S9 复冻）。
- WHEN 故意削弱解析器（如移除行锚定）
  THEN 达标断言红（反向红亲测，防判据空转）；还原后绿。
- WHEN 分版式弱点
  THEN 任一版式 <80% 时即使合计 ≥90% 也要在诚实矩阵分版式如实报告（不得用合计掩盖版式弱点）。

## S5 行业分块与元数据（FR-A02 增量）

- WHEN 工艺卡文档（解析产物或 JSON 直存）入库
  THEN 按**工序段**切分 chunks（每工序一段）；每 chunk 携带 metadata JSON：`{"part_no","name","version","process","valid_to"}`（零件号/名称/版本/工序/效期止，缺省字段如实缺省）；doc_type=`process_card`。
- WHEN 版本更新
  THEN 新版本 chunks 重建（metadata 随版本走）；旧版本行保留（版本链可回溯，base 机制）。

## S6 工艺效期与工序级发布态（FR-A03 增量；谓词下推）

- WHEN 检索（factory 检索入口）执行
  THEN 查询语句单句携带：MATCH 表达式+status=published+**效期窗口谓词（valid_to ≥ now，时钟注入）**+**工序白名单谓词（该文档已发布工序集）**——禁止检索后过滤（F-03 硬验收）；已发布工序集存文档 metadata（发布时按工序勾选，Demo 口径=发布请求体可选 `published_processes`，缺省=全部工序）。
- WHEN 工艺卡效期止 < now（时钟注入设 past/future 双边界）
  THEN 该卡零召回（效期外不可见）；效期恢复（now 设回窗口内）→ 重新可见。
- WHEN 工序段未包含在已发布工序集
  THEN 该工序段 chunk 零召回（同文档其他已发布工序段正常召回）。
- WHEN 废止工艺卡
  THEN 即刻零召回（base 机制）；版本回溯可查历史版本（base 机制，A 侧行为级测试）。

## S7 A 知识 API（/factory/api/knowledge/*；RBAC=A M1 矩阵）

- WHEN POST /factory/api/knowledge/documents（knowledge:manage=admin_f1）
  THEN 两种形态：①JSON 直存（title/content/process_card 结构化字段）；②multipart PDF 上传→S2 解析→字段入库（解析失败=422 带逐字段缺失报告，不入库）；文档获 KB-ID（契约 §1）+status=draft。
- WHEN PUT 新版本 / POST publish（可带 published_processes）/ POST deprecate
  THEN base 机制语义（版本链/同步重建索引/废止移出索引）+ published_processes 持久化于文档 metadata。
- WHEN GET /factory/api/knowledge/search（knowledge:search=knowledge_engineer/admin_f1——A M1 签收矩阵口径；原括注误列 approver 与矩阵冲突，2026-11-19 用户拍板修正=审计 M-2 处置①）
  THEN S6 谓词下推检索；返回带引用（doc_id/version/seq/工序）；**跨租户 0 泄漏**（本租户谓词同语句）+denied 审计（A M1 同款包络）。
- WHEN 越权组合（approver×导入=403 等）
  THEN 403 E_FORBIDDEN+denied 1 行（A M1 矩阵语义，端点级穷举测试）。

## S8 ERP/MES 导入（FR-A09）

- WHEN `scripts/factory_import.py --source <csv|xlsx目录>` 执行（或 POST 批量导入端点）
  THEN 逐行校验：必填（零件号/名称/工序路线/效期止）/枚举（工序名非空）/日期格式（ISO）；**invalid 行零入库**+导入报告（per-row 行号+错误原因，不含堆栈/密钥）+stderr 失败摘要（失败告警）；valid 行入 knowledge（draft 态，待发布）。
- WHEN 全部行 valid
  THEN 导入报告 0 错误+入库行数=n 报告；同批重复导入按 content_hash 去重（base 语义，dup 行报告为 skipped）。
- WHEN 定时语义
  THEN 入口可被外部调度器/cron 调用（Demo 无常驻进程——诚实矩阵标注）；--dry-run 模式只出报告零入库。
- WHEN Excel（.xlsx）
  THEN openpyxl 读取，校验语义与 CSV 完全一致（同一校验函数，双格式单口径）。

## S9 通用

- pytest 全量（B 侧零回归+A 新测试族全绿）+gate **26 项**（25→26，accept_factory 入列）+run_eval 60/60 主口径零改动+十一验收 11/11；时钟注入 grep 维持（apps/factory 零 datetime.now——效期判定的 now 走 base/clock 注入）；key 纪律（本片零模型调用）；check_network（解析/导入零出站）；合成标注（样本 PDF 内嵌+truth/manifest 字段+诚实矩阵）。
