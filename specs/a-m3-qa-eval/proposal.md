# Proposal — A M3 切片：问答评测（A-S3，FR-A04/06）

> 日期：2026-11-19 ｜ 状态：**已批准（2026-11-19 用户拍板=决策点三项全批：公开集零网络转录/真模型轨纯规则范围外/CHANGE-PLAN-A3-EVAL-v1 批准）**；派发前置=A M2 签收 ✓（am2-signoff）+变更单已批——**即刻可派**
> 授权链：路线图 A-S3 行（FR-A04/06：混合检索带引用、低置信拒答→补录工单、行业黄金集、公开集接入；出口判据候选=拒答→补录工单→同题复测绿，**届时走变更单升机器判据**——本片消费该注记）+PRD-A FR-A04/FR-A06 行+FR-A04 验收列（黄金集引用正确率 ≥95%/无依据拒答率 ≥90%，分母=评测集对应题数）+PRD-A §7（拒答率/误拒率反向指标成对）+附件 D §4/§6/§7（A60 黄金集/judge 协议/badcase 闭环）+ADR-004（检索栈已冻结 FTS5+jieba）+F-05（数值溯源复用）+M4F1 D-env 先例（真模型轨挂起登记）+排期原则（演示优先）。

## 为什么是这一片

A M2 知识管道签收后，A 侧检索栈（search_factory，谓词下推）已就位但**未接入对话**——FR-A04 RAG 工程问答整条待建：检索答案带引用、低置信拒答、拒答转补录工单。同时 FR-A06 评测 Harness 的平台增量（行业黄金集 schema、公开集接入）待落。本片=A 侧第一条"检索→回答→评测"闭环，也是验收剧本已采纳的 **A 数据飞轮（拒答→补录→同题复测绿）**演示的机制载体（总汇 §9 #2/#14）。

## 关键事实（研究结论，防拍脑袋）

1. **检索栈零决策**：ADR-004 已冻结 FTS5+jieba（阈值表 #10：jieba 引用正确率 100%，n=20 M0 合成派生 QA）；A M2 落地 search_factory 单语句谓词下推。FR-A04 要点"混合检索"=PRD 设计广度，**Demo 口径=ADR-004 冻结栈**——混合/向量/GraphRAG 已否决（v1.1 牌②，A M2 proposal 范围外先例），不重新开题。
2. **零底座升级**：RAG 层/置信度/补录工单/评测 runner 全落 apps/factory+scripts；base 仅**纯函数消费**（golden.citation_compare/cohens_kappa、security.validate 数值溯源、knowledge.store.tokenize）零改动。base/__version__ 维持 1.1.0。
3. **judge_lite 判定零 diff**：四级判定语义不动（A M2 grep 判据延续：judge_lite.py 对 am2-signoff 零 diff）。RAG=chat 编排层 fallback 态后的**答案生成段**（置信度门+引用组装），非新判定层；判定顺序铁律零触碰。
4. **黄金集 A60=人力项**（附件 D §4/§5：可答 30/应拒答 30+引用真值；同人隔时重标 12–20h 用户预算）：本片交 **schema+消费机制+挂起语义**（#8/#15 先例：机制就绪≠标注就绪，挂起如实输出不填估计值）；仓内**合成评测集 A-EVAL60**（seed 机械派生，与 GA60 分母不得互用=S100/G-B100 命名纪律先例）承载本片 provisional 实测。
5. **真模型轨=范围外**：M4F1 D-env 先例（DeepSeek 402 挂起，机制就绪待 key）；本片纯规则替身（铁律 9 标注），model 轨接线与真端点补测待 key 恢复另行登记。
6. **公开集接入形态待拍板**（决策点 1）：CWRU/C-MAPSS 为振动/涡扇退化数据集，对 RAG 问答评测的直接语义=官方公开参数表（故障规格/工况表）→ 知识语料 → seed 派生 QA；原始信号 ML 评测=预测性维护域（已显式排除，总汇 §9 #17）。**零网络转录形态**（推荐）：官方公开表格人工转录入库（来源 URL+转录日期标注），原始大文件不引入，demo 运行零出站——check_network 零改动。

## 范围内

1. **RAG 答案段** `apps/factory/rag.py`：fallback 态→search_factory 检索→规则置信度（检索分+覆盖度，常量 provisional 同源 #7 设计值 0.55）→命中达标=引用答案（citations 必带，无引用不构成答案）；零命中/低置信=拒答（fallback 话术语义）+**补录工单**。judge_lite 零 diff；pack intent/escalation/block 路径行为逐位不变。
2. **补录工单** `factory_replenish_tickets` 表（apps/factory 自持）+端点（列表/retest 同题复测关闭，RBAC=knowledge:manage 零矩阵改动）：拒答自动建单；知识补录后同题复测绿→机器关闭。**飞轮机器判据**入验收（路线图 C4 注记消费，变更单③）。
3. **chat 接线**：fallback 态审计步序 received→judged→retrieved→responded 恰 4 行（pack 命中路径 3 行不变）；responded detail 增 refused/ticket_id/citations 字段（判定行 detail 零改动）。
4. **合成评测集 A-EVAL60** `scripts/gen_factory_qa_eval.py`：seed 固定，从 A M2 冻结样本 truth.json 机械派生可答题 30（引用真值=来源工艺卡）+无依据应拒答题 30；两次 diff=0；合成标注全覆盖。
5. **A 评测 runner** `scripts/run_eval_factory.py`：自起自停 uvicorn+带鉴权重放 60 题+指标（引用正确率/拒答率/**误拒率成对**，带 n 与分母）+两次运行一致；--golden（GA60 消费）/--external（公开集派生集）模式。B run_eval.py 零改动。
6. **行业黄金集 schema+消费** `apps/factory/eval_golden.py`：GA60_v0.1 CSV schema（query_text/answerable/citations_truth/cost_layer 预留/question_type 预留）；复用 base/eval/golden.py 纯函数；文件缺/标注空=挂起如实（不假绿不假红）；私藏验收集 A10 指针登记（E4 不进仓库）。
7. **公开集接入**（决策点 1 形态）：CWRU 官方公开参数表转录语料→A M2 导入链路入库+seed 派生 QA 评测集（20 题）+checksum 锁定+来源标注；`--external cwru` 回归可复现（FR-A06 验收）。C-MAPSS 同形态最小集或范围外登记（随决策点）。
8. **gate 26→27**：`scripts/accept_a3_qa.py`（EXPECTED_CHECKS=8，_accept_lib 复用）；gate.sh/G1 清单/check_doc_numbers 白名单三处+CONSTRAINTS/README gate 总数行联动同步（变更单①）。
9. **阈值登记**：新行 #19（A 问答三指标 provisional，仓内 A-EVAL60 实测，复冻时点=G-A60 标注后）+#7 行补规则基线注记（变更单②）。#10 行不动（其 n=20 为 ADR-004 选择证据）。

## 范围外（禁止顺手做）

- 真模型轨（gateway model mode 接线/真端点补测）——待 key，M4F1 D-env 先例，纯规则+铁律 9 标注
- 混合检索/向量库/rerank/GraphRAG（v1.1 牌②已否决）；parent-child 分块
- G-A60 标注执行（人力项）与 kappa 出数（标注后）；私藏 A10 内容（E4）
- L1–L5 成本真值题/询盘题评测（schema 预留列，A M4 CPQ 消费）；知识命中率/采纳率（FR-A08=A M4）
- 设备维修工单状态机（FR-A12=A M4；本片补录工单=知识补录单，域不同）
- B 侧对话/评测零改动（run_eval 60/60 零回归；golden.py 纯函数消费不重写）
- 验收剧本文本更新（机制就绪后总装期统一刷新）

## 决策点（请用户随 spec 批准一并拍板）

1. **公开集接入形态**：推荐=零网络转录（CWRU 官方公开参数表转录语料+seed 派生 QA 20 题+checksum；C-MAPSS 同形态最小集，执行期证实不可达则范围外登记）。
2. **真模型轨**：推荐=本片纯规则替身，model 轨范围外待 key（M4F1 D-env 先例）。
3. **变更单 CHANGE-PLAN-A3-EVAL-v1**（gate 27+阈值 #19/#7 注记+飞轮升机器判据）随 spec 一并批准。

## 断言影响面盘点（0013 课二；逐文件 grep 预盘，执行 T00 复核落 EXECUTION-NOTES）

- **tests/factory/test_factory_chat.py**：`test_chat_lite_escalation_and_fallback`（L216）fallback 用例审计步序断言 3 行→4 行（"随便聊聊"零命中→拒答+工单+retrieved 行）+新增工单副作用断言——**严格化同步随 T04 预授权**（0013 课二方向性=只增不减）；intent 命中用例 3 行断言不变仍绿。
- **同文件 trace 断言**（L264 主 span 投影==审计步序）：RAG 路径新形状断言随新测试补充，既有 pack 路径断言不变。
- **judge_lite 零 diff**：grep 判据延续（对 am2-signoff），T02 起每 commit 守恒。
- **test_factory_knowledge_api/ext**：search_factory 签名零改动→零影响；seed.py 工厂种子若增补录演示文档→test_seed 表集合断言严格化（+factory_replenish_tickets+演示行）。
- **新增 scripts/{gen_factory_qa_eval,run_eval_factory,accept_a3_qa}.py+apps/factory/{rag,eval_golden}.py** → check_network 扫描域（零出站字面量）；check_deps AST（零新依赖=白名单不变）；manifest 新文件登记+protected 重算（gate.sh 27 行/check_deps）。
- **gate.sh 26→27** → protected 重算+G1 清单 27 行+check_doc_numbers 真值⑤=27（CONSTRAINTS/G1/README 三处白名单 gate 总数行同步）+IMPLEMENTATION_STATUS gate 计数行（如有）。
- **阈值表 #19 新行+#7 注记** → 变更单②授权，随 T08 落。
- **诚实矩阵**：F-04 行（A 侧消费）/FR-A04/06 行/A 节评测边界（公开集形态/黄金集挂起/真模型轨范围外）。

## 出口判据

1. `scripts/accept_a3_qa.py` 全绿（gate 用例 27，EXPECTED_CHECKS=8）。
2. runner 60/60 ×2 两次一致；引用正确率 ≥95%+拒答率 ≥90%（分母=A-EVAL60 对应题数，带 n）+误拒率成对展示；反向红亲测（削弱置信度门→误拒率红→还原）。
3. 飞轮端到端：拒答→工单 open→补录发布→同题复测绿→工单机器关闭（accept 检查亲测）。
4. 公开集：语料 checksum 校验+派生集 diff=0+--external 回归可复现（决策点 1 形态）。
5. 黄金集：GA60 缺文件/空标注=挂起输出如实（亲测）；schema 冻结。
6. 既有全绿：gate 27 ALL PASS ×2+run_eval 60/60 ×2（B 零回归）+十一验收 11/11+pytest 全量+judge_lite 零 diff+审计步序双形状（pack 3 行/RAG 4 行）。
7. 每任务一 commit（TDD 红绿留证）+RETURN.md 全证据+**停止交审计**。
