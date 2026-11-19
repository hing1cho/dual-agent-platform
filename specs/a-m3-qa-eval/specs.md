# Specs — A M3 行为规格（WHEN-THEN）

> 审计第一段逐条核验本文件。判定逻辑零改动贯穿全部条目（judge_lite 四级铁律/判定顺序/pack 路径行为逐位不变；本片=RAG 答案生成段+评测层）。

## S1 RAG 答案段（FR-A04；apps/factory/rag.py 纯函数层）

- WHEN chat 判定走至 fallback 态（escalation/block 未命中、intent 未命中）
  THEN 编排层以用户原文调 `rag_answer(conn, query, tenant_id, now)`：内部 search_factory（S6 谓词下推复用，published+效期+工序白名单+租户同语句）→ 置信度判定 → 组装答案或拒答。
- WHEN 检索命中且置信度 ≥ CONF_FLOOR（provisional=0.55，#7 设计值同源）
  THEN 返回 `{"answer": <片段要点摘录>, "citations": [{doc_id, version, seq, process}, ...], "status": "resolved", "refused": False}`；**citations 为空则不构成答案**（强制带引用，FR-A04）——citations 空=按拒答路径处理。
- WHEN 检索零命中 或 置信度 < CONF_FLOOR
  THEN 返回 `{"answer": <pack fallback_answer 话术>, "citations": [], "status": "unresolved", "refused": True}`——不编造不猜答；拒答话术不得声称"已解决"。
- WHEN 答案组装含数字（工艺参数等）
  THEN 数字必须来自检索片段（base.security.validate 数值溯源复用，F-05 语义零改动）；校验失败=降级拒答（不静默放行）。
- WHEN 任意输入
  THEN `rag_answer` 零网络调用、零模型调用（铁律 9：非模型判定标注在响应 `mode` 字段延续 rule_stand_in）；judge_lite.py 零 diff（grep 判据：对 am2-signoff）。

## S2 置信度（规则替身基线，#7 挂起注记）

- WHEN 置信度计算
  THEN 规则四分量之规则版：检索分（bm25 score 归一）+覆盖度（查询分词在 top 命中片段的覆盖比例）+命中数信号；权重=常量 provisional 基线（等权，design §2），**网格搜索挂起待 G-A60 标注**（阈值表 #7 注记，变更单②）；权重阈值常量集中一处可调，不得散落硬编码。
- WHEN 报告引用置信度
  THEN 标注"规则替身基线（非模型判定），provisional，复冻待黄金集标注"。

## S3 补录工单（拒答→补录→复测闭环；apps/factory 自持表）

- WHEN chat RAG 路径拒答（refused=True）
  THEN 自动创建工单一行：`factory_replenish_tickets(id, tenant_id, query_text, status='open', created_request_id, created_at)`（created_at=base/clock 注入）；同请求同 session 重复拒答=同 query_text 幂等复用 open 工单（不重复建行）。
- WHEN POST /factory/api/replenish/{id}/retest（knowledge:manage）
  THEN 以工单 query_text 原文重跑 S1 路径：答出（resolved+citations 非空）→ 工单 status='resolved'，resolution='retest_green'，resolved_doc_id=首引用 doc_id，resolved_at 注入钟；仍拒答 → 工单保持 open，响应如实返回复测结果。
- WHEN GET /factory/api/replenish（knowledge:manage）
  THEN 本租户工单列表（tenant 谓词入库查询；跨租户 404 逐字节不泄漏）；approver/knowledge_engineer 越权=403 E_FORBIDDEN+denied 1 行（A M1 矩阵零改动：manage=admin_f1）。
- WHEN 知识补录后（新文档 draft→publish）
  THEN 不自动改工单状态——关闭只经 retest 机器判据（状态机唯一出口，防"人改库绕过复测"）；工单操作写审计常规行（received→retested 或 detail.step=retested，形状随 design §4）。

## S4 chat 接线与审计形状（fallback 态扩展；pack 路径逐位不变）

- WHEN pack intent/escalation/block 命中
  THEN 行为与审计逐位不变：received→judged→responded 恰 3 行；judged detail 零改动；零计量延续（D-A2 裁定不变，A M4 才接 F-08）。
- WHEN fallback 态（RAG 路径）
  THEN 审计 received→judged→retrieved→responded **恰 4 行**；retrieved 行 detail={"k": 命中数, "refused": bool}；judged detail 零改动；responded detail 增 `{"refused": bool}`+答出时 `citations`（拒答时 `ticket_id`）；trace 主 span 投影==审计步序（4 行投影，子 span retrieve:*)。
- WHEN 响应体
  THEN 答出=`{status:"resolved", answer, citations:[...], mode:"rule_stand_in", billable:False, synthetic:True}`；拒答=`{status:"unresolved", answer:<fallback 话术>, refused:True, ticket_id, citations:[]}`；合成标注字段不缺席（铁律 1）。

## S5 合成评测集 A-EVAL60（scripts/gen_factory_qa_eval.py）

- WHEN `python3 scripts/gen_factory_qa_eval.py`（seed=20261119）
  THEN 生成 `data/factory/qa_eval/`：60 题 JSON+manifest——可答题 30（从 A M2 冻结样本 truth.json 机械派生：问题模板×seed 选取，expected_citations=来源工艺卡 KB-ID，expected_status="resolved"）+应拒答题 30（无依据工程问题模板：编造零件号/超纲工艺问句，expected_status="unresolved"+refused）；两次运行 diff=0；全部题目文本含来源与合成标注（manifest synthetic:true，铁律 1）。
- WHEN 命名与分母
  THEN 集合名=A-EVAL60（仓内合成评测集）；与仓外黄金集 G-A60 **分母不得互用**（S100/G-B100 命名纪律先例）；manifest 记录派生来源（parse_samples truth 版本指针）。

## S6 A 评测 runner（scripts/run_eval_factory.py；B run_eval.py 零改动）

- WHEN `python3 scripts/run_eval_factory.py` 执行
  THEN 步骤 0=重建种子+清空自身产物日志（audit+trace，0013 课三：runner 清场职责）+端口净态探针（SO_REUSEADDR 与 uvicorn 一致）；自起自停 uvicorn（端口 8000，try/finally 必杀）；admin 登录取 token 后逐题 POST /factory/api/chat；逐题比对 expected_status/refused/citations（引用判定=base/eval/golden.citation_compare 集合口径）+审计行序列（resolved 4 行/refused 4 行/pack 直答题若有 3 行）；结尾打印指标报告：引用正确率（答出题中引用集合全对比例）/拒答率（应拒答题中 refused 比例）/误拒率（可答题中被拒比例，**反向指标成对展示**）各带 n 与分母定义；断言 passed==60+引用正确率 ≥95%+拒答率 ≥90%（provisional，#19）；连跑两次结果一致。
- WHEN `--golden` 模式
  THEN 消费 G-A60（S7）：文件缺/标注空=挂起报告（不假绿）；有标注=同 runner 重放+三态/引用比对（cohens_kappa 复用）。
- WHEN `--external cwru` 模式
  THEN 消费公开集派生评测集（S8）：checksum 校验失败=挂起不判（不假绿）。

## S7 行业黄金集 schema+消费（FR-A06 平台增量；apps/factory/eval_golden.py）

- WHEN 定义 G-A60 schema（冻结 v0.1）
  THEN CSV 列：`id,query_text,answerable,citations_truth,question_type,cost_layer,note`——answerable∈{可答,应拒答}（标注列，空=未标注）；citations_truth=分号分隔 doc_id（应拒答题留空）；question_type∈{qa,inquiry}（**A M3 只消费 qa 行**，inquiry=A M4 CPQ）；cost_layer=L1–L5 预留（A M4）。schema 冻结走本 spec（黄金集文件本体在仓库外私藏，E4）。
- WHEN G-A60 文件缺（私藏路径指针 env GA60_PATH，缺省=论证目录/golden/）
  THEN 机制挂起输出（missing，不假绿不假红，#8 先例）；标注列全空=suspended（kappa/引用判定挂起，不填估计值）；报告必含"标注方式=同人隔时重标（协议随黄金集版本登记）"措辞（附件 D §5 诚实措辞铁律）。
- WHEN 私藏验收集 A10
  THEN 仅指针登记（标注指南同款私藏纪律），不进任何回归报告分母。

## S8 公开集接入（FR-A06；形态=决策点 1，本条按推荐形态写）

- WHEN `scripts/gen_factory_public_eval.py` 执行（seed=20261119）
  THEN 读取 `data/factory/external/cwru_spec.json`（CWRU 官方公开参数表转录件：故障类别×尺寸×频率系数等公开字段；文件头含来源 URL/官方页标题/转录日期/「公开数据集派生，合成 QA」标注）→ seed 派生 20 题 QA+引用真值（来源=该转录件登记的 doc KB-ID）→ `data/factory/external/cwru_eval.json`；两次运行 diff=0。
- WHEN 语料入库
  THEN 转录件走 A M2 导入链路（JSON 直存→draft→publish）成为可检索知识（来源标注随内容入库）；demo 运行零网络出站（check_network 零改动）；原始信号数据文件不引入（.gitignore 排除 data/factory/external/raw/，README 指引）。
- WHEN checksum 校验
  THEN 转录件 sha256 固定于派生脚本常量；不一致=挂起不判（防转录漂移静默改评测）；--external 回归=runner 重放 20 题指标可复现（两次一致）。
- WHEN C-MAPSS
  THEN 同形态最小转录件（官方工况说明表）或范围外登记——随决策点 1 拍板；范围外时 S8 仅 CWRU，路线图行承诺以"公开集（≥1 集接入）回归可复现"兑现并在诚实矩阵登记 C-MAPSS 缺席原因。

## S9 通用

- pytest 全量（B 侧零回归+A 新测试族全绿）+gate **27 项**（26→27，accept_a3_qa 入列）+run_eval 60/60 零改动 ×2+十一验收 11/11；时钟注入 grep 维持（apps/factory 零 datetime.now——retest/工单 created_at 走 base/clock）；judge_lite/judge.py 零 diff 双 grep；key 纪律（本片零模型调用）；check_network（RAG/评测/公开集派生零出站）；合成标注（评测集 manifest+诚实矩阵 ≥5 行必含桩话术行）；check_doc_numbers 真值=27。
