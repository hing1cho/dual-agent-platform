# Design — A M2 技术设计

> 依赖白名单（**新增三项，随本 spec 请批**）：`pdfplumber==0.11.10`（MIT，解析）/`reportlab`（BSD，样本生成器）/`openpyxl`（MIT，Excel 导入）。**PyMuPDF 不进 demo**（AGPL，契约 §10 红线；spike 双引擎均 120/120=pdfplumber 单引擎达标证据，spike-m0/parse_baseline_report.md）。安装后 pip freeze 刷新 requirements.lock.txt（check_deps 同口径）。**零新增网络依赖；零模型调用。**
> 单服务双域延续 A M1：新路由挂 apps/factory 子应用（/factory/api 前缀）；不新建端口；judge_lite/判定铁律/场景包零触碰（检索接入 chat=A M3）。

## 1. 底座 v1.0.0→v1.1.0 升级面（CHANGE-PLAN-A2-BASE-v1）

- `base/knowledge/store.py`：ensure_schema 的 knowledge_chunks DDL 加 `metadata TEXT DEFAULT NULL`；INSERT/UPDATE 语句列集加 metadata（缺省 NULL）；create_document/create_version 的 chunk dict 透传 `metadata` 键（json.dumps 序列化，非 dict/缺省=None）。**既有 B 调用点（seed/路由/测试）逐字零改动**（不传 metadata=NULL）。
- `base/__init__.py`：`__version__ = "1.1.0"`；tests/contract/test_base_version.py 同步断言；docs/plan/底座v1.0冻结记录.md（demo 镜像）追加「v1.1.0 追加条目」节（变更内容/日期/变更单号/两侧契约测试证据指针）。
- 变更单义务：两侧消费者契约测试全绿（tests/contract/ 9 测）+全量 pytest+gate ×2 作为升级回归证据（契约 §7）。
- **不做**：chunks 表不加独立列（零件号等不入列——JSON 槽位=加字段最小面）；FTS 表不动（metadata 不入全文索引——工序过滤走 chunks 表 JOIN，见 §3）。

## 2. 解析层 apps/factory/parse.py

- `parse_pdf(path) -> {"fields": {...}, "sources": {...}, "text_layer": bool}`：
  - pdfplumber 打开→逐页 extract_text()+extract_tables()；字段行匹配=0002 三件套（`^(零件号|名称|版本|工序路线|材料|数量|效期止)[：:]` 行锚定；标题行排除清单；表格列头定位+同行/换行取值）。
  - 版式自适应：KV 行匹配失败时走表格抽取路径（列头→值映射）；两路径都不命中=字段缺失（不猜值）。
  - 效期止字段=ISO 日期格式校验（date.fromisoformat 失败=缺失+warn，不抛）。
  - 无网络调用点（check_network 扫描域合规）。
- 单测：构造最小 PDF fixture（reportlab 生成进 tests/factory/fixtures/，生成于测试 setUp 或随样本集）分版式断言字段+sources+text_layer=False 分支。

## 3. 行业分块/检索 apps/factory/chunking.py + search.py

- `chunk_process_card(doc) -> list[chunk]`：按工序段切分（工序路线解析出的有序工序，每工序一段=「工序名+参数行」文本块）；chunk dict 含 seq/text/injection_flag（复用 base.security 扫描）+**metadata**（part_no/name/version/process/valid_to）。
- 发布态扩展：`published_processes` 存 knowledge_docs 扩展?——**不进 base 表**（行业字段）：存于文档**当前版本的 chunk metadata 之外**的最小载体=knowledge_versions? 不改 base 更多列 → **落 apps/factory 自持附属表** `factory_knowledge_ext(doc_id PRIMARY KEY, published_processes TEXT JSON, valid_to TEXT)`（apps/factory/search.py ensure 幂等建表）——理由：效期/工序白名单=A 行业字段（0001：行业内容不进控制面），base 只留通用 metadata 槽位；跨库 JOIN=factory_demo.db 单库内同库 JOIN（零跨库）。
- `search_factory(db, query, now, k) -> list`：**单句谓词下推**——`SELECT c.* FROM knowledge_fts f JOIN knowledge_chunks c ON c.chunk_id=f.chunk_id JOIN knowledge_docs d ON d.id=c.doc_id LEFT JOIN factory_knowledge_ext e ON e.doc_id=d.id WHERE knowledge_fts MATCH ? AND d.status='published' AND d.tenant_id=? AND (e.valid_to IS NULL OR e.valid_to >= ?) AND (e.published_processes IS NULL OR <process ∈ e.published_processes>)`（工序白名单以 JSON 数组 LIKE/JSON1 判定，Demo 尺度 JSON1 可用）；`now` 参数注入（base/clock）。返回引用形状 {doc_id, version, seq, process, score 位次}。
- 行为级测试（时钟注入）：valid_to 设过去/未来双边界+published_processes 缺省/子集+废止+版本回溯+跨租户。

## 4. A 知识路由 apps/factory/routers/knowledge.py（挂 factory_app）

- 端点：POST /api/knowledge/documents（JSON 直存 | multipart PDF 上传→parse→入库；解析失败=422 逐字段缺失报告）、PUT /api/knowledge/documents/{id}、POST .../publish（body 可选 published_processes）、POST .../deprecate、GET /api/knowledge/search（S6 谓词）。
- RBAC：manage=require_auth("knowledge:manage")（admin_f1）；search=require_auth("knowledge:search")（三 A 角色）；越权包络=A M1 同款（denied 审计+403）。
- 审计/trace：知识操作写审计吗？——**B-S5 先例=知识操作不写审计 jsonl（诚实矩阵标注）**，A M2 同口径（chat 审计不变式零触碰）。
- multipart 解析依赖：python-multipart（fastapi 上传必需）——**依赖白名单第四项**（Apache-2.0；fastapi[multipart] 标准配套）。若避免：上传端点改 base64 JSON 体（零依赖）——**决策：用 base64 JSON 体**（upload 形态 body={"filename","content_b64"}），零新增依赖，multipart 留生产设计（诚实矩阵）。

## 5. 样本集 scripts/gen_factory_parse_samples.py + data/factory/parse_samples/

- reportlab（BSD）确定性生成（seed=20261119）：30 份 PDF（KV 10+表格 10+图纸标题页 10）×7 字段；零件号 TK-2026-xxx（≥1 例含子串碰撞形态）；每份首页含「合成演示数据」标注；truth.json={文件名: {字段: 值}}；manifest={seed, counts, 版式计数, synthetic:true}。
- 两次运行 diff=0 测试；样本 30 PDF+truth+manifest 入 git（纯合成+标注=E4 不触发）。
- 解析达标断言 tests/factory/test_factory_parse_acceptance.py：全量 210 字段 ≥90%+分版式各 n=70 报告+反向红（削弱注入桩）。

## 6. ERP/MES 导入 scripts/factory_import.py + 批量端点

- 校验函数单口径双格式：`validate_row(row) -> (ok, errors)`（必填/枚举/ISO 日期）；CSV=csv stdlib；Excel=openpyxl 只读。
- 脏数据不入库：invalid 行收集入报告不入库；valid 入 draft；dup（content_hash 命中）=skipped 报告。
- 定时形态：CLI 入口（--source/--dry-run/--tenant）+可批量端点 POST /factory/api/knowledge/import-batch（manage 权限）；失败告警=报告文件 logs/imports/<ts>_report.json+stderr 摘要；无常驻进程（诚实矩阵）。
- 种子接线：seed.py 的 factory_demo.db 加 knowledge 系表（ensure_schema）——种子内容=演示用最小工艺卡 3 份 JSON 直存（非 PDF——PDF 样本走导入端点演示端到端）；test_seed 表集合断言同步。

## 7. gate 26 入列

- scripts/accept_factory.py（EXPECTED_CHECKS=9，_accept_lib 复用=REF1 先例）：①样本生成 diff=0 ②解析达标 ≥90% ③效期双边界 ④工序级发布态 ⑤废止零召回+版本回溯 ⑥导入校验/脏数据反题 ⑦RBAC 越权矩阵 ⑧跨租户 absence ⑨时钟 grep。gate.sh 追加 run 26（只增不减）；G1 清单补第 26 行；check_doc_numbers 真值⑤自动=26（白名单 gate 总数行同步——CONSTRAINTS/G1 清单/README 三处 grep 同步）；protected/manifest 重算随任务。
- check_network：parse/import 零出站字面量（pdfplumber/openpyxl 纯本地）；check_deps 白名单+ALLOWED_THIRD_PARTY 三项（pdfplumber/reportlab/openpyxl）。

## 8. 测试策略与任务序列

- TDD 全口径任务红绿留证；行为级测试=效期/发布态/导入校验（纯函数+API 级）；测试金字塔照契约 §8。
- T00 同步+前置+影响面 grep 复核落 EXECUTION-NOTES → T01 底座 v1.1（变更单先行已批）→ T02 依赖三项安装+锁定 → T03 样本生成器+冻结集 → T04 解析层 TDD → T05 解析达标+反向红 → T06 行业分块+效期/工序发布态 TDD → T07 A 知识 API+RBAC → T08 ERP/MES 导入+定时入口 → T09 gate 26+文本同步 → T10 终态回归 ×2+RETURN+停止交审计。
- 派发参数：零模型调用（无 key）；端口 8000；依赖三项版本执行时 pip 最新稳定+freeze 锁定；前置=A M1 签收 ✓（am1-signoff）+本 spec 用户批准+CHANGE-PLAN-A2-BASE-v1 批准。
