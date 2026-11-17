# 学习曲线（6 周）｜合成演示数据 · 离线 judge 统计产物（非行为重放）· 每点带 n 与口径版本

- 生成时刻：2026-11-18T09:00:00（注入钟，契约 §3）
- 口径版本：CURVE_VERSION=curve-v1（变更走变更单）
- 参数：seed=20261118 修复注入=第 4 周（词表变更，badcase fixed 事件 fixture）
- 分母冻结条款（AUD-15）：分母=当周会话数（n），三列各带 n，口径版本=CURVE_VERSION，口径变更走变更单
- 成本口径：合成价目当量 1 分/次（mock_model_server.PRICE_TABLE fast 档×合成 token 当量，非真账单）
- 满意度代理口径注记（D7，阈值表 #17 行）：会话内用户消息≥2 且任两消息分词内容词（名词/动词）交集（启发式，base/eval/proxy.py）→疑似未解决；**标注代理、非 CSAT**；局限=无人工对照+本库为单轮用例（无 ≥2 用户消息会话）→第四列未接入（如实标注，待多轮会话数据接入走变更单）

| 周 | 自动办结率 | 引用正确率 | 每单成本（分） | n | 修复标注 |
|---|---|---|---|---|---|
| W1 | 53.8% | 82.1% | 1.86 | 78 | — |
| W2 | 53.8% | 83.1% | 1.86 | 65 | — |
| W3 | 48.8% | 85.4% | 2.05 | 82 | — |
| W4 | 54.4% | 84.8% | 1.84 | 79 | 修复事件：词表变更（+1 词） |
| W5 | 47.0% | 83.0% | 2.13 | 100 | — |
| W6 | 41.9% | 85.5% | 2.38 | 62 | — |

## 逐周原始值（每点 {value, n, curve_version}）

- W1：resolve_rate=53.8%（resolved 42/n=78），citation_rate=82.1%（cited 64/n=78），cost_per_order_cents=1.86（n=78），curve_version=curve-v1
- W2：resolve_rate=53.8%（resolved 35/n=65），citation_rate=83.1%（cited 54/n=65），cost_per_order_cents=1.86（n=65），curve_version=curve-v1
- W3：resolve_rate=48.8%（resolved 40/n=82），citation_rate=85.4%（cited 70/n=82），cost_per_order_cents=2.05（n=82），curve_version=curve-v1
- W4：resolve_rate=54.4%（resolved 43/n=79），citation_rate=84.8%（cited 67/n=79），cost_per_order_cents=1.84（n=79），curve_version=curve-v1，修复事件
- W5：resolve_rate=47.0%（resolved 47/n=100），citation_rate=83.0%（cited 83/n=100），cost_per_order_cents=2.13（n=100），curve_version=curve-v1
- W6：resolve_rate=41.9%（resolved 26/n=62），citation_rate=85.5%（cited 53/n=62），cost_per_order_cents=2.38（n=62），curve_version=curve-v1
