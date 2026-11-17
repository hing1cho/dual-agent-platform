# AGENTS.md — 双平台项目 Agent 入口

> 任何 coding agent 接手本项目，先读本文件。只写代码里读不到的信息（铁律/命令/决策/文档地图），细节按指针渐进读取，不要一次全读。
> 格式依据：AGENTS.md 开放标准（工具中立）。开工建仓时本文件与 PLAYBOOK.md、CONSTRAINTS.md、docs/solutions/ 一并迁入仓库根目录。

## 项目一句话

两个**独立** B2B 垂直 Agent 产品——A=FactoryAgent（制造：知识管道+CPQ 报价+设备工单）、B=ServiceAgent（零售/电商/跨境：客服对话+按办结计费）——消费同一套**版本化共享底座包**（F-01~F-13）。不是同一系统的两个分支。交付物=可复现 Demo（合成数据强制标注），一条命令验收，不声称上线。

## 当前阶段

**已开工（2026-11-14）。🎉 B M1 出口达成（2026-11-15）：切片 1、切片 2（F-01）、门禁批次 G1–G3、切片 3（F-06 薄层 trace）、切片 4（F-02 网关 Demo mock 口径）全部签收（B-S4 经 C1 三次复发，用户授权定向收口根治）。🎉 M0 完全闭环（2026-11-15，主批次+key 轨双签收）：ADR-003 影像 OCR 不达标→人工补录裁决、ADR-004 检索栈=FTS5+jieba、注入拦截 100%、路由曲线快档优先建议、judge 一致率 94.23%/98.08%（阈值 #2/#6/#10/#11/#12/#14 已按 C04 登记；余 #8 kappa=B M3 标注、#13 计费误差=B-S10）。🎉 B-S5 知识管道已签收（一次过审；F-03/F-05 最小集真实化）。🎉 B-S7 场景包已签收（2026-11-15，specs/b-m7-scenepack/SIGNOFF.md，三项全零一次过审；F-13 验收题机器判据落地；净态 gate 19/19 由计划会话补证）。🎉 B-S6 对话真实化已签收——**M2 出口达成（2026-11-15，specs/b-m6-dialogue/SIGNOFF.md）**。🎉 **M3 批次出口达成（2026-11-15 深夜签收，tag `m3-exit`）：B-S8 办结状态机+B-S9 评测 harness（审计 Critical=0/Important=0/Minor=1 已文本同步），SIGNOFF=specs/m3-batch-bs8s9/SIGNOFF.md**。产品仓库=demo/。当前：**🎉 M3 补充任务包签收（2026-11-16，tag `m3-supplement-signoff`）：D9 退款接线进 chat+escalation_reason（契约 §6 加字段）+kappa 95% CI（FR-B07 闭合）+引用判定三态；审计两轮——首轮 Critical=1（C1 授权计数越权）经用户书面批准补正（AUDIT §13），复审 Critical=0/Important=0 可签字；SIGNOFF=论证目录 specs/m3-supplement/SIGNOFF.md，本仓库副本含 RETURN/AUDIT 对应件；建议区 A1–A6 归置 M4**。当前：**M4 合并批次执行中（2026-11-17，B-S10 计费+B-S11 看板+B-S12 影子+底座 v1.0 冻结；D1–D4 用户拍板全 A=specs/m4-batch/proposal.md 决策点表；执行交接=demo/specs/m4-batch/EXECUTION-NOTES.md，任务清单=specs/m4-batch/tasks.md T00–T15）**。会话纪律：**同一时刻单会话触碰 demo 仓库（PLAYBOOK §9 排他规则）**。版本锁（2026-11-15）：论证目录自身为 git 仓库（demo/spike-m0/m0-lab 排除），口径文件改动有 diff/回滚；demo 打里程碑 tag（m1-exit/m0-exit/b-s5-signoff/b-s7-signoff/m2-exit/m3-exit，随签收递增）。**

## 铁律（零例外，违反即停）

1. 合成数据强制标注"合成演示数据"——界面、报告、导出物全覆盖（2026-11-15 起**扩展到全部 .md 交付物**：README/IMPLEMENTATION_STATUS 等状态文档首部加标注行；CHANGE-PLAN-S2-ADJ-v1 C01）。
2. API key 只走环境变量；不落任何文件、不打印、不进 git。
3. 黄金集/私藏验收集不进公开仓库目录。
4. F-xx 验收口径**唯一来源=共享底座规格**；PRD 与本文件只引用，不重复定义。
5. 场景包不跨产品混装：A 只装制造包，B 只装零售包；控制面不读行业内容。
6. **检查不许被削弱**：改测试/门禁/阈值/删断言必须用户批准。"为变绿而关检查"=事故。
7. 数字员工不可绕过人类审批；发起与审批角色分离，自批自签在权限层禁止。
8. 不编造公司/项目/指标；厂商数据标【厂商自报】；985 份 JD 统计为权威源，两套样本不可互算。
9. 模型不可用时走规则替身模式，强制标注"非模型判定"，不冒充真模型效果。

## 命令（新 agent 说"跑回归"必须一次成功）

```bash
# spike 回归门禁（24/24 全绿才算过；--strict 下任一 FAIL 即非零退出）
cd "/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/spike-m0" && python3 run_spike.py --strict

# 解析基线（120/120；依赖 .venv）
cd "/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/spike-m0" && .venv/bin/python parse_baseline.py
```

（命令用绝对路径：本文件被复制进 demo/ 仓库后依然可直接执行，无需改路径。）

开工后在此补充：测试 / 构建 / 一条命令验收 / 断网演示。命令变更必须同步本文件。

## 文档地图

> 引用约定（2026-11-14 结构整理后）：文档按名引用（《xxx》），物理位置以本地图为准；文内相对路径一律相对工作区根（本目录）。人类入口=README.md。

| 文件 | 内容 | 何时读 |
|---|---|---|
| docs/process/注意事项与技巧总汇.md | 全部红线/决策/技巧/教训的索引（非口径源，冲突以源文件为准） | **接任何任务前先扫 §1/§4/§5**；做计划前全读 |
| PLAYBOOK.md | 开发流程：切片循环/任务粒度/两段评审/TDD/复利笔记/会话卫生/设计评审清单 | 接任何开发任务前 |
| CONSTRAINTS.md | 质量底线 + 强制层/建议层分级 + 反作弊铁律 | 写测试/门禁前 |
| docs/solutions/ | 踩坑复利笔记（每课一文件） | **做计划前必读全部** |
| docs/plan/搭建计划-v0.2.md | 排期/技术栈/仓库结构/分工/闸门 | 排任务前 |
| docs/plan/切片路线图-v0.1.md | 搭建计划附件 A：B-S1~S13 / A-S0~S8 切片分解+关键路径+签收流程 | 排切片/查依赖时 |
| docs/plan/M0实验方案-v0.1.md | 附件 B：8 项 ADR 候选/裁决规则 + 阈值校准协议 + 无 key/待 key 分轨 | 做 M0 实验/冻结 ADR 前 |
| docs/plan/横切技术契约-v0.1.md | 附件 C：ID/错误包络/时钟注入/整数分/密钥/审计 schema/测试金字塔/依赖纪律 | 写任何代码前（全局约定，不得自创第二套） |
| docs/plan/合成数据与评测规划-v0.1.md | 附件 D：生成器/数据规模/边界对抗样本/黄金集 B100+A60（已拍板）/同人隔时重标协议/judge 协议 | 造数据/做评测前 |
| docs/product/共享底座规格-v0.2.md | F-01~F-13 定义与验收（唯一来源） | 实现/验收任何 F-xx 前 |
| docs/product/PRD-FactoryAgent-工业知识Agent平台-v0.2.md | 产品 A 需求 FR-A01~A18 | 实现 A 增量前 |
| docs/product/PRD-ServiceAgent-客服零售Agent平台-v0.2.md | 产品 B 需求 FR-B01~B17 | 实现 B 增量前 |
| docs/research/开源复用清单.md | 48 项功能复用判定 + 许可证红黑名单（2026-11-14 实测） | 选型/引依赖前 |
| specs/b-m1-skeleton/ | 切片 1 spec 包（已签收）；AUDIT.md/SIGNOFF.md | 查切片 1 口径时 |
| specs/gates-g1-g3/ | 门禁批次 G1–G3 spec 包（proposal/specs/design/tasks）；执行顺序与逾期记账理由在 proposal | 执行/审计 G 批次前 |
| specs/b-m2-tenant-isolation/ | 切片 2 spec 包（租户隔离 F-01 真实化）；**G1 签收后才可派发执行** | 执行/审计切片 2 前 |
| handoffs/交接指令-b-m1-skeleton.md | 切片 1 派发指令（历史件） | 查切片 1 派发口径时 |
| handoffs/审计指令-b-m1-skeleton.md | 切片 1 审计/复审指令（历史件） | 查切片 1 审计口径时 |
| handoffs/交接指令-gates-g1-g3.md | G 批次粘贴式交接指令（G1 轮 + G2/G3 第二轮提示）+ 用户操作清单 | 派发 G 批次时 |
| handoffs/审计指令-gates-g1-g3.md | G 批次审计/复审指令唯一来源（G1 轮 / G2G3 轮分范围） | G 批次执行完成后派审计时 |
| handoffs/交接指令-b-m2-tenant-isolation.md | 切片 2 粘贴式交接指令 + 用户操作清单（前置=G1 签收） | 派发切片 2 时 |
| handoffs/审计指令-b-m2-tenant-isolation.md | 切片 2 审计/复审指令唯一来源 | 切片 2 执行完成后派审计时 |
| specs/b-m3-observability/ | 切片 3 spec 包（F-06 可观测：薄层自研 trace，Langfuse 改判生产参考=C01） | 执行/审计切片 3 前 |
| handoffs/交接指令-b-m3-observability.md | 切片 3 粘贴式交接指令 + 用户操作清单（前置=切片 2+G1–G3+变更单，均已满足） | 派发切片 3 时 |
| handoffs/审计指令-b-m3-observability.md | 切片 3 审计/复审指令唯一来源 | 切片 3 执行完成后派审计时 |
| specs/b-m4-gateway/ | 切片 4 spec 包（F-02 模型网关 Demo mock 口径）；**B-S3 签收后才可派发执行** | 执行/审计切片 4 前 |
| handoffs/交接指令-b-m4-gateway.md | 切片 4 粘贴式交接指令 + 用户操作清单（前置=B-S3 签收） | 派发切片 4 时 |
| handoffs/审计指令-b-m4-gateway.md | 切片 4 审计/复审指令唯一来源 | 切片 4 执行完成后派审计时 |
| specs/b-m5-knowledge/ | 切片 5 spec 包（F-03 知识管道 + F-05 最小集；**M0 签收后才可派发**——检索槽位按 ADR-004 填入） | 执行/审计切片 5 前 |
| handoffs/交接指令-b-m5-knowledge.md | 切片 5 粘贴式交接指令 + 用户操作清单（前置=B-S4+M0） | 派发切片 5 时 |
| handoffs/审计指令-b-m5-knowledge.md | 切片 5 审计/复审指令唯一来源 | 切片 5 执行完成后派审计时 |
| specs/b-m7-scenepack/ | 切片 7 spec 包（F-13 场景包机制；**前置=B-S5 签收 ✓，建议先于 B-S6 派发**） | 执行/审计切片 7 前 |
| handoffs/交接指令-b-m7-scenepack.md / 审计指令-b-m7-scenepack.md | 切片 7 交接/审计指令 | 派发/审计切片 7 时 |
| specs/b-m6-dialogue/ | 切片 6 spec 包（FR-B03/04 对话真实化；**前置=B-S7 签收**——三段式段2 消费知识层） | 执行/审计切片 6 前 |
| handoffs/交接指令-b-m6-dialogue.md / 审计指令-b-m6-dialogue.md | 切片 6 交接/审计指令 | 派发/审计切片 6 时 |
| specs/m0-experiments/ | M0 实验批次 spec 包（OCR 轨+key 轨，非切片；实验代码在 m0-lab/ 不进 demo 仓库）；**B-S4 签收后才可派发** | 派发/审计 M0 实验前 |
| handoffs/交接指令-m0-experiments.md | M0 批次粘贴式交接指令（含模型档位占位符，派发前先填）+ key 使用纪律 | 派发 M0 实验时 |
| handoffs/审计指令-m0-experiments.md | M0 批次审计/复审指令唯一来源（重心=证据真实性与裁决规则命中） | M0 实验完成后派审计时 |
| docs/plan/验收剧本-v0.2.md | 演示顺序 + JD 能力映射（口径只引用不定义；v0.2 影子模式高潮/数据飞轮/TCO，2026-11-15）；v0.1 为历史件 | 排演示/总装时 |
| docs/retention-policy.md | 审计与导出包留存策略（G3 交付物；demo/docs/retention-policy.md 为其镜像，B-S3 增补 trace 条目） | 查留存口径时 |
| handoffs/README.md | handoffs/ 17 个派发件的索引（待用/流转中/历史件三区） | 找派发指令时（优先于翻目录） |
| docs/process/文档审计-2026-11-14.md | 全量一致性审计记录 + 未定项归属表 | 查"某项定了没/谁负责定"时 |
| docs/process/变更单模板.md | 口径/检查变更的流程载体（CHANGE-xx 格式与 stop_conditions） | 发起/执行任何口径变更前 |
| docs/process/CHANGE-INDEX.md | 变更单登记簿（ID/状态/摘要） | 发起/查找变更单时 |
| docs/process/CHANGE-B-M1-C08-v1.md | 切片 1 最小门禁（C08）例外 | 审计切片 1 前 |
| docs/process/CHANGE-DOC-AUDIT-2026-11-14.md | 2026-11-14 审计 P0/P1 修复批次 | 复查本轮修复时 |
| docs/process/CHANGE-PLAN-S2-ADJ-v1.md | 2026-11-15 裁决批次：铁律 1 扩展 .md 交付物 + denied 审计事件 + 总汇 §9 23 条裁决 | 查裁决口径/执行切片 2 与 G 批次前 |
| docs/process/切片审计指令-模板.md | 各切片审计指令的派生母版（派生件才是唯一来源） | 派新切片审计前 |
| docs/eval/标注指南-v0.1.md | G-B100/A60 标注操作手册（协议执行层） | B M3 标注前 |
| docs/plan/阈值基线表-v0.1.md | 全部阈值 provisional/frozen 状态权威登记处 | 引用任何阈值数字前 |
| docs/process/G1-gate用例清单.md | G1 gate.sh 的 13 条验收用例（含反向验证） | 落地门禁批次 G1 前 |
| docs/product/方向确认书.md / docs/research/竞品对标-2026-11-14.md | 985 统计证据与对标 | 需要市场论据时 |

## 会话卫生（摘要）

新任务=新会话；同一问题纠偏两次不对就重开并写更好的 prompt；长会话先写交接笔记再压缩；子代理只回结论+证据路径。详见 PLAYBOOK §9。