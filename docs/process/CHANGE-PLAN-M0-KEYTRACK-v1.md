# CHANGE-PLAN-M0-KEYTRACK-v1 — key 轨实测值登记 + judge 口径裁定（C04 路径，2026-11-15）

> 状态：**approved**（M0 key 轨补派完成，m0-lab/RETURN-keytrack.md；审计=微型审计待派，本登记在审计通过后生效）
> 依据：阈值基线表维护纪律 1；实测来源=m0-lab/RETURN-keytrack.md + reports/route_calibration.md / judge_eval.md / adr006_true_endpoint.md。

## C1 — judge 一致率口径裁定（登记前提）

- **可比口径 n=52 成立**：expected.json 中 8 条样本期望为 null（无判定真值），按分母纪律**不计入一致率分母**（无真值不构成对错判定）；原始口径 n=60 如实并记于报告保透明。
- 两轮结果：94.23%（49/52）/ 98.08%（51/52），provisional，B-S9 黄金集复冻；**稳定分歧 c-blk-005（block→resolved）登记为 badcase 候选**进 B-S9 复核（处于 95% 线边缘，不放水不隐瞒）。

## C2 — 阈值基线表登记（两处）

1. **#6 两档路由拐点**：双档质量均 9/9（可比 n=9，两轮一致）；成本 fast≈quality 的 57–62%（token 代理，价格未并入）→ **拐点建议=快档优先路由**（provisional）。真端点降级实测（T08）一并入 #6 依据：正常/降级/全挂三场景 + tenant_config 复原验证。
2. **新增 #14 行：LLM judge 一致率（F-04）**：可比口径 94.23%/98.08% 两轮（n=52，C1 口径），deepseek 强档 temperature=0，重试 0；**稳定分歧 c-blk-005 登记 badcase 候选**。provisional，B-S9 黄金集复冻。

## C3 — 关联登记（不入阈值表）

- ADR-006 真端点节（demo commit 097c3cc）：M0 足迹 3/3 齐；**遗留观察项**：强档时延 3.1–3.9s 贴近网关 5s 超时，偶发全降级——生产部署需调大超时或低延迟端点（已记录 ADR-006，B-S6 消费时注意）。
- T08 方法学（本地转发器重写模型名）：用户 AskUserQuestion 裁决，实验侧方法，demo 代码零改动——随微型审计核验。
- 实验教训（脚本就绪≠可用/热 journal/端口残留）→ 复利笔记 0009 增补或 0010（随 B-S5 收尾一并写）。
