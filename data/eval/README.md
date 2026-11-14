# data/eval — G2 仿真回归库（F-04 最小版）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费

## 内容

| 文件 | 说明 |
|---|---|
| `gen_eval_set.py` | 用例生成器：固定 `random.seed(20261115)`，按 specs/gates-g1-g3 design §8 覆盖矩阵逐字生成 60 条（重跑逐字节一致） |
| `sessions.json` | 60 条合成会话用例（case_id/category/tenant/as_user/session_id/text/expected_status） |
| `expected.json` | 期望快照（T-G2-2）：case_id → HTTP 状态/status/answer 整串/billable/审计行序列/judged intent/error code |

覆盖矩阵（design §8，生成器不得改变）：resolved(退款/物流/商品)×18、escalation×10、包级 block×10、unresolved×8、跨租户越权×6（404 E_CROSS_TENANT + denied 审计 1 行，切片 2 契约）、空/超长文本×4、同文本异租户×4。

已知登记偏差（用户 2026-11-15 裁决"以 design §8 为准"）：specs.md S5 行文"三类判定各 ≥10 条"中 unresolved 为 ×8（<10）；resolved 22 条、escalated 20 条各 ≥10。

## 命令

```bash
# 生成（确定性；两次运行 sha256 一致）
python3 data/eval/gen_eval_set.py

# 全量重放（自起自停 8000 端口；重建种子+清空审计；60/60 全过 exit 0）
.venv/bin/python scripts/run_eval.py
```

## 数据分层规则（specs.md S5；E4 优先于"自动"，CONSTRAINTS §1 G2 行）

- 当前 eval 库**全合成**，远端 CI 与本地跑**同一集合**，无需拆分。
- **将来若引入含私藏/黄金集数据**：必须先拆分 public 子集并让远端 CI 只跑子集；
  含黄金集/私藏的全量回归仅在本地 gate.sh 执行——私藏数据不进任何远端环境。
- 本条只登记规则，拆分机制当前不实现。

## 门禁形态（specs.md S5）

run_eval.py 为 gate.sh 第 14 检查项（用例 14=eval 回归，T-G2-4）："任一流程/知识/阈值/场景包
变更后自动全量重跑"的 Demo 形态=门禁常跑全量；文件级增量触发器不做（design §11 边界）。
