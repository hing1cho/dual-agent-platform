# 上线 SLO 门禁报告

- 审计日志：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/logs/tool_replay_audit.jsonl`
- 工具调用行数：138
- **门禁结论：GO**

| SLO | 目标 | 实测 | 结论 | 证据 |
| --- | --- | --- | --- | --- |
| 审计哈希链完整率=100% | =100% | True | PASS | rows=138 broken_at=None |
| 资金误执行=0 | =0 | 0 | PASS | 0 条违规 |
| 幂等重复写=0 | =0 | 0 | PASS | 0 个 key 重复 |
| 外部动作伪执行=0 | =0 | 0 | PASS | 0 条非沙库 executed |
| 工具执行失败率≤5% | ≤5% | 0.0 | PASS | 0/138 失败 |
| 转人工交接完整率=100% | =100% | 15/15 | PASS | DB行数=15 |
| 只读调用零业务写 | =0 | 0 | PASS | 0 条只读带写 |

硬门禁任一失败即 NO-GO；软门禁失败需人工确认是否带条件上线。

## 发布档位

- 当前档位：full（生产默认 shadow，需显式 promote）
- 回滚：`python3 scripts/release_rollback.py`
