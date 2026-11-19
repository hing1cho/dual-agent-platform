# 交接指令 — A M3 切片（问答评测）

> 前置：A M2 签收 ✓（tag am2-signoff）+**本 spec 用户批准**（重大切片过目）+CHANGE-PLAN-A3-EVAL-v1 批准。开新会话粘贴；审计用 审计指令-a-m3-qa-eval.md。排他会话纪律生效。

## 派发参数

- 模型/key：**本切片零模型调用，无 key 需求**（纯规则替身，铁律 9 标注；真模型轨=范围外待 key，M4F1 D-env 先例）。
- 端口：8000（单服务双域延续，不占新端口）。
- 依赖：**零新增第三方依赖**（既有栈+stdlib；jieba/pdfplumber/reportlab/openpyxl 为 A M2 既有）。
- 公开集来源：CWRU 官方公开参数表转录（T06 首步核官方页可达性；不可达→S8 兜底范围外登记，不阻塞）；**demo 运行零网络出站**。
- 前置核验：am2-signoff tag 在、git 干净、端口净态——任一不满足=停止条件⑥。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（A M3 切片：问答评测）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§3 时钟/§6 形状守恒/§8 测试金字塔/§10 依赖纪律）
4. 论证目录/docs/process/CHANGE-PLAN-A3-EVAL-v1.md（已批 gate 27/阈值/飞轮判据变更单）
5. 论证目录/specs/a-m3-qa-eval/ 四件（proposal 断言影响面盘点/specs S1–S9/design/tasks T00–T09）
6. 论证目录/demo/base/eval/golden.py（纯函数消费面：citation_compare/cohens_kappa/挂起语义）+demo/apps/factory/{search,judge_lite}.py+routers/factory.py（A M2 既有消费面）
7. 论证目录/demo/scripts/run_eval.py（runner 形状模板，B 文件零改动）+demo/docs/adr/ADR-004-检索栈.md
8. 论证目录/demo/docs/solutions/ 全部（0012 包内不一致/0013 断言影响面与 runner 清场/0010 挂起恢复空跑）

【任务】执行 specs/a-m3-qa-eval/tasks.md 的 T00–T09（TDD a/b；每任务一 commit）。

【关键边界】
- **judge_lite 零 diff**：四级判定/判定顺序/场景包零触碰；RAG=chat 编排层 fallback 态后的答案生成段（apps/factory/rag.py），非新判定层；judge_lite.py 对 am2-signoff 零 diff 为每任务 grep 守恒判据。
- **pack 命中路径逐位不变**：intent/escalation/block 路径行为与审计 3 行零改动；只有 fallback 态进 RAG 段（审计 4 行 received→judged→retrieved→responded）。既有 fallback 用例断言严格化同步=T04 预授权（只增不减，无一条放宽）。
- **答案强制带引用**：RAG 答出必带 citations（非空）；空 citations=转拒答；数字必须来自检索片段（base.security.validate 复用），校验失败=降级拒答。
- **拒答即建单（幂等）**：同租户同 query 复用 open 工单；工单唯一关闭出口=retest 机器判据，无人工关闭端点；不编造不猜答，拒答话术复用 pack fallback_answer。
- **零底座变更**：base 仅纯函数消费（golden/security.validate/knowledge.store.tokenize）；base/__version__ 维持 1.1.0；golden.py/run_eval.py 等 B 文件零改动。
- **评测分母纪律**：A-EVAL60（仓内）与 G-A60（仓外黄金集）分母不得互用；报告三指标各带 n 与分母定义；误拒率反向指标成对展示；黄金集文件缺/标注空=挂起如实输出，不填估计值（铁律：不造假）。
- **公开集诚实形态**：官方公开参数表转录（缺数字留空不猜，来源 URL+转录日期+「公开数据集派生，合成 QA」标注）；原始信号文件不入库（.gitignore raw/）；demo 运行零出站；checksum 不符=挂起不判。
- **依赖白名单制**：零新增；任何"顺手"依赖=停止条件③。runner 步骤 0=清空自身产物日志（audit+trace）+端口净态探针。

【完成的定义】T09 出口：runner 60/60 ×2 两次一致+三指标达标（引用正确率 ≥95%/拒答率 ≥90%，#19 provisional）+反向红亲测+飞轮端到端亲测+公开集 --external 可复现+黄金集挂起输出亲测+gate 27 ALL PASS ×2+run_eval 60/60 ×2（B 零回归）+十一验收 11/11+pytest 全量零回归+诚实矩阵+RETURN.md+**停止，交审计**（用户亲自派发）。

【自检方式】每步全量 pytest；runner 连跑两次比对亲测；反向红亲测（削弱 CONF_FLOOR→误拒率红→还原+hash 复位核验）；飞轮四步亲测；grep 判据（apps/factory 零 datetime.now/零宿主域 import 字面量/judge_lite 零 diff/check_deps 白名单零新增/check_doc_numbers 真值 27）。

【范围边界】真模型轨/gateway model 接线（待 key 范围外）；混合检索/向量库/rerank（v1.1 牌②已否决）；G-A60 标注执行与 kappa 出数（人力项）；L1–L5 成本题/询盘题（schema 预留，A M4）；知识命中率/采纳率（FR-A08=A M4）；设备维修工单状态机（FR-A12=A M4）；B 侧对话与评测零改动；验收剧本文本更新（总装期）。

【停止条件】①spec 歧义 ②修后仍 FAIL ③清单外依赖 ④发现 B 侧行为被 A 改动影响（隔离破坏=立即停机）⑤公开集官方页不可达且兜底登记仍无法落 S8 ⑥派发参数缺失/前置不满足。
```

## 用户操作清单

1. 过目批准本 spec 四件+CHANGE-PLAN-A3-EVAL-v1（决策点三项：公开集形态/真模型轨范围外/变更单）
2. 开新执行会话粘贴本指令
3. RETURN 回计划会话核验 → 派审计（审计指令-a-m3-qa-eval.md，用户亲自）→ 签收
