# archive/ — 已淘汰过程产物归档（2026-12-03 清理批）

> 只读归档，非证据链核心。证据链核心（specs/、handoffs/、docs/process/、docs/solutions/、golden/）不在此目录。
> 归档原因与去向见各小节；git 历史可随时找回（快照提交 53a615d 之后为归档批）。

## reports/（评测中间产物，已被后续版本取代）

| 归档项 | 归档原因 | 现行替代 |
|---|---|---|
| `blind_eval_2026/` | 盲测 v1 产物 | v4（reports/blind_eval_2026_v4/，含金标纠错+归因表） |
| `blind_eval_2026_v2/` | 盲测 v2 产物（53.85% 小分母口径已废，见 docs/plan/真实改进计划-v1.md T2） | v4 |
| `blind_eval_2026_v3/` | 盲测 v3 产物 | v4 |
| `common_qa_taxonomy_rows.jsonl` | 9.8M 逐行明细，汇总版保留在 reports/common_qa_taxonomy.json | reports/common_qa_taxonomy.json |

## plan/（一次性评测指令，已被 v3 版取代）

| 归档项 | 归档原因 | 现行替代 |
|---|---|---|
| `独立测试集制作指令-v2-给外部agent.md` | 被 v3 指令取代 | docs/plan/独立测试集制作指令-v3-给外部agent.md |
| `独立测试集生成-外部Agent执行命令.md`（v1） | 被 v2 取代 | v3 系列 |
| `独立测试集生成-外部Agent执行命令-v2-3000条.md` | 被 v3 取代 | docs/plan/独立测试集生成-外部Agent执行命令-v3-给外部agent.md |
| `独立盲测集-执行测试指令.md`（v1） | 被 v2 取代 | v3 系列与真实改进计划-v1 |
| `独立盲测集-执行测试指令-v2.md` | 被 v3 流程取代 | 同上 |

注：`独立盲测集-v2-3000.json` **未归档**（真实改进计划-v1 §1.2 明确要求保留原版+修正版双哈希，属评测溯源证据）。

## 复位方法

`git log --follow archive/reports/<项>` 找到原路径；`git mv archive/reports/<项> reports/<项>` 即可复位。
