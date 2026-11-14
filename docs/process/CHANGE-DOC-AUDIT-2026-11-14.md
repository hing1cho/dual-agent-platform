# CHANGE-DOC-AUDIT-2026-11-14（审计 P0/P1 修复批次）

- 日期：2026-11-14 ｜ 提案人：计划会话（审计跟进）
- 状态：**approved_by_user_2026-11-14**（用户指令「修吧」）
- 关联：`docs/process/文档审计-2026-11-14.md` §十二；`CHANGE-B-M1-C08-v1.md`

## 1. 背景与动机

2026-11-14 全文档复审发现：切片 1 的 block 口径有残留、C08 与“不扩切片 1”决策冲突、M0 provisional 方案内部矛盾、两级冻结未回写、签字门槛仍是 Critical-only；另有 docs/eval 未进 demo 复制、合成数据仍写镜像、复用总账三套数字、F-01/F-04/F-06 新要求未进切片 scope、B 侧 180 天与 EU 6 个月冲突、标注指南 F-13 误引、阈值表切片号错误等。本单一次性收口，不新增功能、不改 spike/demo。

## 2. 变更内容

| ID | 优先级 | 标题 | 落点文件 |
|---|---|---|---|
| C01 | P0 | T05 包级 block 旧话术 + design 重复/歧义 | tasks.md、design.md、proposal.md |
| C02 | P0 | C08 最小门禁例外 | CONSTRAINTS、文档审计 §十、搭建计划 §0、CHANGE-B-M1-C08-v1 |
| C03 | P0 | M0 临时集/ADR-04/混合 QA/kappa 收口 | M0实验方案 §1/§2/§6 |
| C04 | P0 | 两级冻结回写 | PRD-A/B、搭建计划、切片路线图、CONSTRAINTS、注意事项 |
| C05 | P0 | 签字门槛 Important=0 | 交接指令、README、切片路线图、PLAYBOOK、审计指令、审计模板 |
| C06 | P1 | docs/eval 纳入复制与 README 地图 | tasks.md、design.md、README |
| C07 | P1 | 合成数据非镜像 | 合成数据与评测规划 §2 |
| C08 | P1 | 复用总账 3/21/24、24/50；重平台仅生产参考 | 开源清单、搭建计划、PLAYBOOK、验收剧本、M0、文档审计 |
| C09 | P1 | F-01/F-04/F-06 新要求进 B-S2/B-S3/B-S9 | 切片路线图 |
| C10 | P1 | B 侧留存 190 天；GB/T 条文/推论分层 | PRD-B §9/§10/§14、共享底座 F-06 |
| C11 | P1 | 标注指南 F-13→F-04；未判定配额说明 | docs/eval/标注指南 |
| C12 | P1 | 阈值表 #13 B-S10；#3/#4 标基线观测值 | 阈值基线表 |
| C13 | P2 | T03 M2/M3、G1 E1/E2/E8、§十一标题、文档数计数 | tasks、G1 用例、文档审计 |

## 3. 决策点

| ID | 问题 | 选项 | 推荐 | 用户拍板 |
|---|---|---|---|---|
| D1 | C08 保留还是移到 G1 | 保留为切片 1 最小门禁例外 / 回退 T00-T12 | 保留例外 | **保留（2026-11-14）** |
| D2 | B 侧留存 | 180 天 / 190 天 | 190 天（≥EU 6 个月下限） | **190 天（2026-11-14）** |

## 4. 验证与回归

- `grep` 旧口径：`T00–T12 未包含`、`不改 T00–T12`、`不加 T 任务`、`M0 冻结`、`M0 校准后冻结`、`22 项`、`3/23/22`、`2 租户镜像`、`F-13`（标注指南）、`B-S4/B M4`、`可签字/仍有 Critical` 均应为 0 或只出现在历史节。
- judge_cases 8/8（当前 design pack）。
- `spike-m0/run_spike.py --strict` 通过；`parse_baseline.py` 120/120。
- 不削弱任何检查；未改 `spike-m0/core.py`；未创建 `demo/`。

## 5. 影响面与连锁同步

- 口径源：PRD-A/B、共享底座、M0、阈值表、复用清单。
- 流程：CONSTRAINTS、README、PLAYBOOK、交接/审计指令、审计模板、文档审计。
- 切片：tasks/design/proposal、切片路线图。
- 历史节：§九/§十保留；§十一/§十二为最新。

## 6. stop_conditions

- 若用户不批准 C08 例外 → 回退 T00/T11 的 C08 内容，G1 批次再落地。
- 若任何修改需要动 `spike-m0/core.py` 或 `demo/` → 停，交用户批准。
- 若同步后仍出现“绝对禁止 C08”或两套冻结口径 → 停，交用户裁决。

## 7. RETURN（执行者填写）

- C01–C13 状态表 + 关键 diff 摘要
- 验证命令与输出
- spec 四件 sha256（2026-11-14 23:50 修复后）：
  - specs.md `af0f2675a66afbf307c8c1a991a9fa14282d54cbed918b14db90289d007d1071`
  - design.md `cae4d0f9a88b4cfcb743912da0c44cdbf46ee09ffbb12c39137a6dd06eb2041b`
  - tasks.md `0c8a7e1acc036fedc09fd409706d11d799ec49823460c4e12f669d763ff832d4`
  - proposal.md `755c88332c4f8afc576ec1d38a623e3e3aa4a9940428473740cbeeade05c1744`
- 声明：未越权、未削弱检查、未动范围外文件
