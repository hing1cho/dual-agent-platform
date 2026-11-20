# CHANGE-PLAN-DOC-AUDIT-2026-11-20-v1 — 文档一致性批（DOCS-AUDIT 10 条+审计建议区，随 A M4-1 签收执行）

> 状态：**已批准（2026-11-20 用户拍板"一并修"，随 A M4-1 签收批执行）**｜ 日期：2026-11-20 ｜ 提案：计划会话（签收批）
> 授权依据：A M4-1 审计 Minor-2（工作区权威源回写=签收批义务）+DOCS-AUDIT（docs/process/项目审计-2026-11-20/DOCS-AUDIT.md，715 md 全量机器检查+活文档精读）+A M4-1 审计建议区 1/3+PLAYBOOK §7/0012 课二（活文档指针化）。

## 变更内容

1. **签收批回写义务**（A M4-1 Minor-1/Minor-2 兑现）：CHANGE-PLAN-A4-CPQ-v1 状态行+CHANGE-INDEX 翻转 approved；工作区契约 §6 第 11 例 cpq_event 升格（demo 副本逐字搬，diff 确认单行领先）；工作区 CONSTRAINTS gate 计数 25→28（史链补 A M2 26/A M3 27/A M4-1 28）；阈值表 #13 A 侧对账注记（demo 逐字搬）；路线图 A-S4=已签收；MILESTONES/handoffs README/AGENTS 阶段段/总汇 §8 A M4-1 段。
2. **DOCS-AUDIT 机械项**（真缺口，只增不减）：
   - `demo/README.md` 产品化：替换为产品 README（合成标注首行+快速开始=seed.py 直跑/gate.sh/pytest/uvicorn apps.service.main:app+落位约定保留+状态节指针化"进度唯一来源=AGENTS"）；工作区 README 保持工作区定位不动（两者定位本就不同，audit 修法采纳）。
   - `demo/AGENTS.md` 命令段：spike-m0 命令替换为本仓回归命令（bash scripts/gate.sh / .venv/bin/python -m pytest tests/ -q）+spike 保留为"工作区历史命令"注记；工作区 AGENTS 命令节不动（其 spike 命令语境正确）。
   - `PLAYBOOK.md`（两仓）：§5"当前落地形态（B M1 切片 1）"→"落地形态示例（历史；现行以 AGENTS 当前阶段为准）"；"当前切片形态"→"切片形态（延续至今）"。
   - `demo/IMPLEMENTATION_STATUS.md`：装配层"1338→66 行"与"47 处"硬数字→指针化（"当前值以 scripts/check_health.py 输出为准"——0012 课二）；F-07 行加边界句"交接单/SLA=机制库级实现（create_handoff/check_handoff_sla 零 runtime 调用方，escalated 未写 handoffs 行——签收批亲证 grep；chat 接线=后续切片登记，DOCS-AUDIT 项 8）"（诚实化只增不减，不动 B-S8 spec 历史）。
   - `handoffs/修复指令-b-m4-gateway-v1.md:52` 坏链：字面"交接指令同目录"→真实相对路径（历史件**机械修复**：仅链接目标，内容零改动——本单授权例外登记）。
3. **A M4-1 审计建议区处置**：建议 1=采纳（切片审计指令-模板.md 取证序列纪律固化：对账类取证须紧邻重放 runner——已落）；建议 3=采纳（PLAYBOOK §9 收尾汇报固定含绝对路径文件清单节——已落）；建议 2=**登记后续**（check_network 白名单 17 文件逐文件"仍在用"清理复核，归属下批 T00/总装期，不阻塞）。

## 语义与影响

- 全部为文档/措辞/指针化，零代码零测试零门禁改动；check_doc_numbers 白名单声明（复利笔记 14 篇+gate 总数行）在 demo/README 重写时保持对账一致（改后复跑验证 PASS）。
- F-07 边界句=诚实矩阵如实化（只增不减），不构成对 B-S8 签收的翻案（B-S8 specs 交付机制+测试；chat 接线缺口=新登记归属后续切片）。

## stop_conditions

①check_doc_numbers 改后 FAIL=停机对账（不得手改声明凑数）；②F-07 修法若需删既有"已实现"级别字样=停（本单只授权加边界句）；③历史件（handoffs）除坏链一行外任何内容改动=停。
