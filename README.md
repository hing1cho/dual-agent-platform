# 双垂直 Agent 平台 · 项目工作区

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费

> 面试作品：两个独立 B2B 垂直 Agent 产品（A=FactoryAgent 制造 / B=ServiceAgent 零售电商）+ 版本化共享底座。交付物=可复现 Demo（合成数据强制标注），不声称上线。
> 本目录=**计划与论证工作区**（桌面）；产品代码仓库=`demo/`（执行 agent 按切片 1 T00 建仓，git 管理）。

## 给人看的入口

| 想了解 | 读这个 |
|---|---|
| 30 秒全貌 | 本文件 |
| 为什么做这两个平台（证据链） | docs/product/方向确认书.md |
| 产品定义与验收口径（权威源） | docs/product/ 两份 PRD v0.2 + 共享底座规格-v0.2.md |
| 怎么建、建到哪了 | docs/plan/搭建计划-v0.2.md + 切片路线图-v0.1.md |
| 当前进度与下一步 | AGENTS.md「当前阶段」+ 本文件「状态」节 |
| 所有红线/决策/技巧速查 | docs/process/注意事项与技巧总汇.md |
| 市场与竞品论据 | docs/research/ |

## 给 agent 看的入口

**AGENTS.md（根目录，唯一入口）** → 按其文档地图渐进读取。流程=PLAYBOOK.md，强制层=CONSTRAINTS.md，踩坑笔记=docs/solutions/（做计划前必读全部）。

## 目录结构（GitHub AI 项目惯例：入口在根、文档分类、spec 按变更、证据封存）

```
平台方向论证-2026-11-14/
├── AGENTS.md                  # agent 入口（铁律/命令/文档地图）
├── README.md                  # 人类入口（本文件）
├── PLAYBOOK.md                # 开发流程手册
├── CONSTRAINTS.md             # 质量底线：强制层 E1-E8 / 建议层 / 反作弊
├── docs/
│   ├── product/               # 产品定义（权威口径源）：方向确认书、PRD-A/B v0.2、共享底座规格 v0.2
│   ├── plan/                  # 计划：搭建计划 v0.2、切片路线图、M0实验方案、
│   │                          #       横切技术契约、合成数据与评测规划、验收剧本、阈值基线表（附件 A-D）
│   ├── research/              # 研究：竞品对标、开源复用清单（48 项判定+许可证）
│   ├── process/               # 过程记录：注意事项/文档审计/评审记录、变更单模板、切片审计模板、G1 用例
│   ├── eval/                  # 评测执行层：G-B100/A60 标注指南
│   └── solutions/             # 复利笔记（每课一文件，现 11 篇 0001-0011，持续追加；计数由 scripts/check_doc_numbers.py 机器对账）
├── specs/                     # 变更 spec（OpenSpec 形态，每切片一目录）
│   └── b-m1-skeleton/         # 切片 1：proposal/specs/design/tasks + AUDIT.md（审计写入）
├── handoffs/                  # 派发指令：交接指令（执行）、审计指令（审计/复审），每切片一对
├── scripts/                   # 工作区脚本：analyze_jobpool.py（岗位池复算，数据源绝对路径）
├── spike-m0/                  # 封存证据（规则替身 spike，24/24 回归）——不是产品代码地基
└── demo/                      # 产品仓库（T00 建仓后出现）：结构见 搭建计划 §2
```

## 未来产物的落位约定（执行反馈/审计结果/ADR/报告）

| 产物 | 位置 | 谁写 |
|---|---|---|
| 执行反馈 RETURN.md | demo/specs/<切片>/RETURN.md（随代码提交进产品仓库） | 执行 agent |
| 审计结果 AUDIT.md（含复审记录） | specs/<切片>/AUDIT.md（本工作区） | 审计 agent |
| 切片 spec 四件 | specs/<切片>/（派发前）→ T00 复制进 demo/specs/<切片>/ | 计划会话 |
| 派发/审计指令 | handoffs/<切片>-交接指令.md / handoffs/<切片>-审计指令.md | 计划会话 |
| ADR（M0 选型裁决） | demo/docs/adr/ADR-NNN-<题>.md（模板见 M0实验方案 §5） | 执行 agent（M0） |
| 评测/验收报告 | demo/reports/（合成标注强制） | 执行 agent |
| 复利笔记 | docs/solutions/NNNN-标题.md（工作区与 demo 仓库各存一份，T00 复制种子） | 计划会话 |
| 实施状态 | demo/IMPLEMENTATION_STATUS.md | 执行 agent |

## 引用与路径约定（防漂移）

1. **文档按名引用**（如《共享底座规格》《切片路线图》），物理位置以 AGENTS.md 文档地图为准——移动文件只需改地图与显式路径，不改全文。
2. 文内相对路径一律**相对本工作区根**（如 `spike-m0/`、`specs/b-m1-skeleton/`）；跨工作区引用用绝对路径。
3. demo/ 仓库内相对路径一律相对**仓库根**（切片 spec 已定义）。
4. 口径唯一来源纪律不变：F-xx 验收=共享底座规格；本 README 只做导航，不定义任何口径。

## 状态（2026-11-14）

已开工。当前切片=B M1 切片 1 行走骨架（spec 已修复，待用户派发执行 agent）。流程：执行→RETURN→**审计**→AUDIT→Critical=0 且 Important=0（最多 2 轮修复→复审；Important 未清零须用户书面豁免）→用户签字→下一切片。

> 2026-11-14 17:13 更新：切片 1 spec 已完成**全局契约对齐**（判定顺序主线、S5 审计行数、错误包络/ID 生效时点、T00 复制清单 + LICENSE）；切片 1 与全局契约的全部差异统一登记在 `specs/b-m1-skeleton/design.md §7`，审计记录见《文档审计-2026-11-14》§八。
> 2026-11-14 19:29 更新：用户拍板**判定顺序改为完整四级**，切片 1 即实现 `block_keywords` 拦截层（拆封/已使用商品退款转人工、不计费），不再延后到 M3/B-S8；S2 新增验收检查 3b，审计记录见《文档审计》§九。
> 2026-11-14 21:45 更新：结合竞品与行业实际做**计划阶段能力深化**（用户拍板「都改了」）。补 A 侧五层成本（引用 QuoteFlow 口径资产 L1–L5，A-S4 加数字正确性判据）、B 侧自动执行责任与回滚 + 合规准入层（AI 身份披露/备案/自动转人工/审计留存导出）、治理能力写进设计与排期（仿真回归/Agent 最小权限/审计包）、切片 1 补「判定≠执行」诚实边界；竞品对标新增 §三 行业缺口复核。审计记录见《文档审计》§十。

> 2026-11-14 22:50 更新：切片 1 spec 派发前修复完成（包级 block、S5/S6/S8 确定性、租户 2 差异化、诚实矩阵全量、C08 最小门禁；证据见 `handoffs/FIX-RETURN-b-m1-skeleton-v1.md`）。
> 2026-11-14 23:24 更新：补建变更单模板、切片审计指令模板、标注指南、阈值基线表、G1 用例清单；PRD-A 五层成本、PRD-B 自动执行责任/合规准入落地；C08 例外见 `docs/process/CHANGE-B-M1-C08-v1.md`。
> 2026-11-14 23:50 更新：审计 P0/P1 修复完成（T05/design 收口、M0 provisional 自洽、两级冻结回写、签字门槛 Important=0、docs/eval 入复制、合成数据非镜像、复用总账 3/21/24、F-xx scope、190 天/GB-T、标注 F-04、阈值表 #13）；见 `docs/process/CHANGE-DOC-AUDIT-2026-11-14.md`。

## 已识别缺口（比照 GitHub 惯例，不阻塞执行，归属明确）

| 缺口 | 处置 | 何时 |
|---|---|---|
| demo/ 仓库 LICENSE | **MIT（2026-11-14 用户拍板）**，T00 步骤 5 新建；版权行不填真实姓名/公司 | T00（已写入） |
| demo/ CI 工作流（.github/workflows） | 与 scripts/gate.sh 同一脚本，切片 1 后建立（CONSTRAINTS E 层要求） | 切片 1 签收后 |
| CHANGELOG | 用 git log + IMPLEMENTATION_STATUS 替代，Demo 尺度不单设 | 不做（扬弃） |
| 工作区 git 化 | 工作区保持非 git（论证快照）；版本管理只在 demo/ 仓库 | 已拍板维持 |