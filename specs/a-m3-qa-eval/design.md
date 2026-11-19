# Design — A M3 技术设计

> 依赖白名单：**零新增第三方依赖**（rag/runner/公开集派生全用既有栈+stdlib；jieba/pdfplumber/reportlab/openpyxl 为 A M2 既有）。零网络出站；零模型调用（纯规则替身，铁律 9）。
> 单服务双域延续：新逻辑落 apps/factory（/factory/api 前缀），不新建端口；judge_lite/判定铁律/场景包零触碰（judge_lite.py 对 am2-signoff 零 diff 为每任务 grep 守恒判据）。

## 1. RAG 答案段 apps/factory/rag.py（纯函数+编排层接线分离）

- `rag_answer(conn, query, tenant_id, now, pack) -> dict`：
  - `search_factory(conn, query, tenant_id, now, k=5)`（A M2 既有，签名零改动）取 hits；
  - 置信度 `confidence(query, hits) -> float`（S2）：规则三分量——检索分（`max(0, -score)/归一常数`，bm25 越负越好）、覆盖度（tokenize(query) 词元在 top1 片段文本的命中比例，片段文本=chunks 表按 doc_id/version 取）、命中数信号（n≥2 加成）；`CONF = 0.45*检索分 + 0.35*覆盖度 + 0.20*命中信号`，`CONF_FLOOR=0.55`（#7 provisional 同源；**常量集中 rag.py 头部一处**，权重与 floor 的网格搜索挂起待 G-A60 标注——变更单②注记）；
  - 命中且 conf≥FLOOR：答案=top1..top3 片段要点行摘录（截取原文句子，不生成新句）；数字溯源=片段文本+模板常量喂 `base.security.validate`（B-S6 finalize_answer 同款语义复用）；校验失败→按拒答返回（不静默）；
  - citations=[{doc_id, version, seq, process}...top3]；空 citations=强制转拒答路径（S1）；
  - 拒答：answer=pack["fallback_answer"]（话术零新增，复用包内文案=行业内容在包，0003 纪律）、refused=True。
- **judge_lite 零 diff**：rag.py 不 import judge_lite、不修改其返回语义；编排层读 `result["status"]=="unresolved"` 才进 RAG 段。

## 2. chat 接线 apps/factory/routers/factory.py（既有 chat 端点扩展）

- fallback 态分支：`rag = rag_answer(...)`→ 答出：status 提升为 resolved+answer=citations 答案；拒答：保持 unresolved+refused=True+建工单（S3）。
- 审计：pack 命中路径 3 行逐位不变；RAG 路径 4 行（retrieved 行插在 judged 与 responded 之间，detail={"k":n,"refused":bool}）；trace 子 span `retrieve`（name 含 `:` 投影语义既有规则零改动，主 span=received/judged/retrieved/responded）。
- 计量：延续 D-A2 零计量裁定（responded 不 metered）——A M4 才接 F-08，本片零触碰。
- **test_factory_chat 断言严格化同步**（proposal 影响面第 1 条，T04 预授权）：fallback 用例 3→4 行+工单副作用断言；方向性=只增不减，无一条放宽。

## 3. 补录工单 apps/factory/replenish.py

- DDL（factory_demo.db，ensure 幂等，随 seed.py 工厂系表创建）：`factory_replenish_tickets(id TEXT PK, tenant_id TEXT, query_text TEXT, status TEXT, created_request_id TEXT, created_at TEXT, resolution TEXT, resolved_doc_id TEXT, resolved_at TEXT)`。
- `open_ticket(conn, tenant_id, query_text, request_id, now)`：同租户同 query_text 存在 open 行→幂等返回既有 id（防重复建单）；否则 INSERT open。
- `retest(conn, ticket_id, tenant_id, now, rag_fn) -> dict`：读工单→rag_fn(query_text)→resolved 且 citations 非空→UPDATE status='resolved',resolution='retest_green',resolved_doc_id, resolved_at；否则保持 open 返回复测结果。**工单无人工关闭端点**（状态机唯一出口=retest 机器判据，防绕过复测；won't-fix 语义不设——badcase 靶子机制 REF1 已有，域不同不混用）。
- 端点（routers/replenish.py 或并入 knowledge.py——按 factory.py 行数择一，check_health ≤400 约束下倾向新文件）：GET /factory/api/replenish、POST /factory/api/replenish/{id}/retest；均 require_auth("knowledge:manage")（矩阵零改动）；denied 包络=A M1 同款。
- 工单操作审计：retest 成功路径写 1 行 step=retested（detail={ticket_id, resolution}）；open 建单随 chat responded 行承载（ticket_id 字段）不另起行——审计行数算术进 T04 断言。

## 4. 评测数据与 runner

- `scripts/gen_factory_qa_eval.py`（seed=20261119）：读 `data/factory/parse_samples/truth.json`（A M2 冻结集）→ 可答题模板×seed 抽取（每题标注 expected_citations=对应 KB-ID；KB-ID 从种子导入映射读 `data/factory/qa_eval/kb_map.json`，由 T05 导入步骤生成并冻结）；应拒答题 30=无依据模板（编造零件号 TK-2026-9999 形态/超纲工艺域问句）；输出 `data/factory/qa_eval/{cases.json,manifest.json}`；两次 diff=0 测试。
- `scripts/run_eval_factory.py`（run_eval.py 同构独立实现，B 文件零改动）：步骤 0 清场（种子重建+audit/trace 清空——0013 课三 runner 清场职责）；uvicorn 自起自停（端口探针 SO_REUSEADDR，占用报错退出——0005/0009 纪律）；登录 admin（factory_demo）→逐题 chat→比对 expected_status/refused/citations（citation_compare 集合口径）+审计步序（pack 3 行/RAG 4 行/refused 4 行）；指标报告三指标带 n/分母+阈值断言（≥95%/≥90%，#19 provisional）；EXPECTED_CASES=60；两次连跑一致断言。
- `--golden`：GA60_PATH 指针→apps/factory/eval_golden.py loader（S7 schema）→重放比对（answerable→expected resolved/refused；citations_truth→citation_compare；标注列空/文件缺=挂起打印）；kappa 复用 base.eval.golden.cohens_kappa。
- `--external cwru`：cwru_eval.json 载入→同重放管线；checksum（sha256 常量）不符=挂起退出 rc=2（不判不假绿）。

## 5. 公开集（决策点 1 推荐形态）

- `data/factory/external/cwru_spec.json`：CWRU 官方公开参数表人工转录（故障类别 0hp/1hp/2hp/3hp×0.007/0.014/0.021 英寸×驱动端频率系数等公开字段）；文件头强制字段：source_url、official_title、transcribed_at、"公开数据集派生，合成 QA"标注（铁律 1/铁律 8 不编造——只转录官方公开数字，缺数字字段留空不猜）。
- 语料入库：转录件经 A M2 JSON 直存导入（doc_type=policy 通用或 process_card？——**用通用 JSON 直存形态，metadata 不带工序语义**；doc 标题含"CWRU 公开数据集参数（公开数据集派生）"）；发布后可检索=演示"外部公开数据→知识管道→问答"链路。
- `scripts/gen_factory_public_eval.py`（seed 固定）：从转录件字段机械派生 20 题（"外圈故障 0.014 英寸在 1hp 工况的故障频率系数是多少"形态，答案=转录件字段原文）+citations_truth=该 KB-ID；sha256(转录件) 入脚本常量。
- `data/factory/external/raw/` 进 .gitignore（原始大文件位，README 指引自取；本片不引入任何原始数据文件）。
- C-MAPSS：同形态最小转录件（官方公开工况/退化说明表）——执行 T06 时先核官方页可达性与字段稳定性，**不可达或字段不稳→范围外登记**（S8 第 4 条兜底），不阻塞 CWRU 主证据。

## 6. gate 27 入列

- `scripts/accept_a3_qa.py`（EXPECTED_CHECKS=8，_accept_lib 复用）：①A-EVAL60 生成 diff=0 ②runner 60/60×2 一致 ③三指标达标断言（≥95%/≥90%+误拒率在场）④反向红（临时削弱 CONF_FLOOR→误拒率红→还原，还原后文件 hash 复位核验）⑤飞轮端到端（种子应拒答题→拒答+工单 open→导入补录工艺卡→publish→retest→绿+工单 resolved）⑥公开集（checksum+派生 diff=0+--external 20/20）⑦黄金集挂起（GA60 缺文件→missing 输出；空标注→suspended）⑧RBAC（replenish 越权矩阵 403+denied）+judge_lite 零 diff grep。
- gate.sh 追加 run 27（只增不减）；G1 清单第 27 行；check_doc_numbers 真值⑤=27（CONSTRAINTS/G1/README 白名单 gate 总数行三处同步 26→27）；protected/manifest 重算随任务。

## 7. 测试策略与任务序列

- TDD 全口径任务红绿留证；置信度/工单状态机=纯函数可重放；测试金字塔照契约 §8。
- T00 同步+前置+影响面 grep 复核落 EXECUTION-NOTES → T01 评测集生成器（TDD）→ T02 rag_answer+置信度（TDD）→ T03 补录工单（TDD）→ T04 chat 接线+审计形状+既有断言严格化（TDD）→ T05 runner+指标+反向红（TDD）→ T06 公开集（TDD）→ T07 黄金集 schema+消费+挂起（TDD）→ T08 gate 27+阈值登记+文本同步 → T09 终态回归 ×2+RETURN+停止交审计。
- 派发参数：零模型调用（无 key）；端口 8000；零新依赖；前置=A M2 签收 ✓（am2-signoff）+本 spec 用户批准+CHANGE-PLAN-A3-EVAL-v1 批准；公开集转录来源核验=执行 T06 首步（官方页可达性），不可达即走 S8 兜底登记。
