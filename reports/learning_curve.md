# 学习曲线（6 周）｜合成演示数据 · 离线 judge 统计产物（非行为重放）· 每点带 n 与口径版本

- 生成时刻：2026-11-18T09:00:00（注入钟，契约 §3）
- 口径版本：CURVE_VERSION=curve-v1（变更走变更单）
- 参数：seed=20261118 修复注入=第 4 周（词表变更，badcase fixed 事件 fixture）
- 分母冻结条款（AUD-15）：分母=当周会话数（n），三列各带 n，口径版本=CURVE_VERSION，口径变更走变更单
- 成本口径：合成价目当量 1 分/次（mock_model_server.PRICE_TABLE fast 档×合成 token 当量，非真账单）
- 满意度代理口径注记（D7，阈值表 #17 行）：会话内用户消息≥2 且任两消息分词内容词（名词/动词）交集（启发式，base/eval/proxy.py）→疑似未解决；**标注代理、非 CSAT**；局限=无人工对照+本库为单轮用例（无 ≥2 用户消息会话）→第四列未接入（如实标注，待多轮会话数据接入走变更单）

| 周 | 自动办结率 | 引用正确率 | 每单成本（分） | n | 修复标注 |
|---|---|---|---|---|---|
| W1 | 44.4% | 81.5% | 2.25 | 81 | — |
| W2 | 55.9% | 80.9% | 1.79 | 68 | — |
| W3 | 54.1% | 84.7% | 1.85 | 85 | — |
| W4 | 50.6% | 84.3% | 1.98 | 83 | 修复事件：词表变更（+1 词） |
| W5 | 51.0% | 83.7% | 1.96 | 104 | — |
| W6 | 47.7% | 84.6% | 2.1 | 65 | — |

## 逐周原始值（每点 {value, n, curve_version}）

- W1：resolve_rate=44.4%（resolved 36/n=81），citation_rate=81.5%（cited 66/n=81），cost_per_order_cents=2.25（n=81），curve_version=curve-v1
- W2：resolve_rate=55.9%（resolved 38/n=68），citation_rate=80.9%（cited 55/n=68），cost_per_order_cents=1.79（n=68），curve_version=curve-v1
- W3：resolve_rate=54.1%（resolved 46/n=85），citation_rate=84.7%（cited 72/n=85），cost_per_order_cents=1.85（n=85），curve_version=curve-v1
- W4：resolve_rate=50.6%（resolved 42/n=83），citation_rate=84.3%（cited 70/n=83），cost_per_order_cents=1.98（n=83），curve_version=curve-v1，修复事件
- W5：resolve_rate=51.0%（resolved 53/n=104），citation_rate=83.7%（cited 87/n=104），cost_per_order_cents=1.96（n=104），curve_version=curve-v1
- W6：resolve_rate=47.7%（resolved 31/n=65），citation_rate=84.6%（cited 55/n=65），cost_per_order_cents=2.1（n=65），curve_version=curve-v1
