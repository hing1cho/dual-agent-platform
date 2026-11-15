# CHANGE-PLAN-B5-ADJ-v1 — B-S5 知识管道规划前裁决（2026-11-15）

> 状态：**approved**（用户 2026-11-15 两项拍板：F-05 PII=自研薄层正则脱敏；F-05 最小集并入 B-S5）
> 性质：选型改判 + 授权登记；B-S5 spec（specs/b-m5-knowledge/）随本变更单产出。

## C01 — 复用清单 F-05 行改判（用户拍板）

- 原判定：修改复用——Presidio（MIT）PII 脱敏直接用；LLM Guard（MIT）注入防护需中文调优。
- 新判定：**Demo 自研薄层**（`base/security/mask.py` 中文模式表正则脱敏 + `base/security/patterns.py` 注入模式表）；**Presidio / LLM Guard 仅生产设计参考、不引入 Demo**。
- 理由（与 F-06 Langfuse 同构）：Presidio 依赖 spacy 依赖链，Python 3.15 轮子大概率缺失（环境事实类冲突）；Demo 尺度中文 PII 模式表可控可测；LLM Guard 中文调优成本 > 自研模式表。
- 落点：`docs/research/开源复用清单.md` F-05 行改判 + 总账计数修订（修改复用 21→20、自研 25→26）+ §5 干净链清单注记。

## C02 — RBAC 权限矩阵加行授权

切片 2 specs.md S3 声明"矩阵为本切片口径，产品级角色扩展属后续切片，不在此自行加行"——本变更单为 B-S5 授权加两行（B-S5 specs.md S4 给出完整矩阵，test_rbac 参数化穷举同步扩展，授权迁移）：

| action | admin | agent | viewer | service |
|---|---|---|---|---|
| `knowledge:manage`（导入/新版本/发布/废止） | ✓ | ✗ | ✗ | ✗ |
| `knowledge:search`（检索） | ✓ | ✓ | ✓ | ✗ |

判定语义不变：✗=403 E_FORBIDDEN+denied 审计。

## C03 — gate 扩展与检查器授权

1. gate.sh 新增**用例 18 = `scripts/accept_knowledge.py`**（既有 1–17 零改动）。
2. **allowlist 单源化**（CHANGE-FIX-C1-CLOSE-v1 C2 的执行落点）：`accept_gateway.py` 检查 8 的内联 `allowed` 集合改为从权威 `scripts/secrets_scan_allowlist.txt` 读取（新增 `[gateway-check8]` 节，登记现有 7 项）；扫描逻辑/MARKERS/排除集零改动，仅数据来源单一化；`scripts/check_deps.py` 白名单描述同步。行为等价性以既有反向验证（gate 用例 4）+ 新增等价断言取证。

## C04 — 横切契约 §1 知识文档 ID 登记

新增行：**知识文档 `KB-<租户号>-<3 位序>`（例 KB-1-001）**；ID 一经生成不可复用、按 ID 升序插入（沿用既有规则）。schema 演进只加不改。

## C05 — 检索栈槽位（ADR-004 依赖声明）

B-S5 检索层实现**按 M0 批次 ADR-004 冻结结论填入**（trigram / jieba FTS5 / 阶梯② embedding 三选一，spec 写槽位不留悬空）；**派发前置=M0 批次已签收**。若 ADR-004 结论含新增依赖（如 sentence-transformers），随本切片 tasks 依赖白名单登记并 pip freeze。

## stop_conditions

- C01 落点未同步完成前 B-S5 不得派发（T00 文档同步会撞不一致）。
- ADR-004 未冻结（M0 未签收）→ 停止条件⑥，不得派发。
