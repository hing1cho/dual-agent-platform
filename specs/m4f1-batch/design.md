# Design — M4F1 批次技术设计

> 依赖白名单：零新增第三方依赖（真模型生成走既有 litellm/deepseek 通路；曲线/对账/代理全 stdlib）。时钟注入铁律生效（时间轴切片=注入钟）。

## 1. check_doc_numbers.py（T02，AUD-01）

- 真值函数（文件系统推）：①specs 目录数（glob specs/*/）②变更单数（docs/process/CHANGE-*.md 去 INDEX）③复利笔记数（docs/solutions/*.md）④test 文件数（tests/test_*.py+contract/test_*.py）⑤gate 用例数（gate.sh `run <n>` 行最大值）。
- 白名单活文档+匹配模式（脚本头登记，防误伤历史件）：CONSTRAINTS.md/G1-gate用例清单.md/README.md/demo/IMPLEMENTATION_STATUS.md/切片路线图/阈值基线表/AGENTS.md 中 **gate 用例数模式**（`gate 2?\d 项|(\d{2}) 项用例|gate.sh 用例`行）必须==真值⑤；其余四真值对照白名单文档中的对应计数行（存在才对账，"演进至 X 项"类注记取末值）。**先修后守**：T02 前置步骤=清零活文档过时数字（CONSTRAINTS:31 gate 20/21 注记→现行 25 等）。
- gate.sh 用例 25=`doc numbers`（run check_doc_numbers.py）；G1-gate用例清单+gate.sh protected 重算；验收判据=故意写错→FAIL/改回→PASS（TDD 红绿即此判据）。

## 2. learning_curve.py（T03，S-3）

- 时间轴：6 周合成（seed 派生每周切片库：当周 orders/knowledge 子集+当周 badcase 修复事件），回放=离线 judge 复跑（不走 HTTP——曲线是统计产物非行为重放，design 声明与影子回放的区别）。
- 三列：自动办结率（resolved/判定总数）/引用正确率（citations 命中/带引用判定数）/每单成本（当周 calls 聚合/办结数，合成价目）。修复标注点=badcases fixed 事件标记（fixture 注入）；**每点 {value, n, 口径版本=CURVE_VERSION}**。
- AUD-15 冻结条款（specs 顶部+脚本头注释双落）：分母=当周会话数、四态各带 n、变更走变更单。
- 输出 reports/learning_curve.md+JSON raw；周报（export_weekly_report.py）加"学习曲线"节消费该 md（只增不改既有检查）。

## 3. 代理指标（T04，D7）

- proxy：session 内用户消息 ≥2 且任两消息关键词重叠（jieba 分词 top 名词交集）→疑似未解决会话；**标注"代理指标（重开+二次追问），非 CSAT"**；阈值表新增行（⏸ provisional，口径=启发式）；实现=base/eval/proxy.py 纯函数+入曲线第四列（可选列，n 带分母）。

## 4. 真模型补跑（T01，D1=A）

- gen_ai_edge_cases.py 增 `--source model`：MODEL_SYSTEM（三态口径+temperature=0，#14 C1 同款）；双档各生成候选→规则 judge 自校验（判定==期望三态，弃单留痕）→达标 ≥10 条；输出格式与既有 ai_edge_cases.json 同 schema+`generator=model_generated_<date>`+逐条 model/tier/usage 留痕（缓存字段【厂商自报】）；旧规则集改名留 raw。
- **key 缺失=fail closed 停止条件**（不静默兜底——specs S1 明文）。
- SIMLIB_MANIFEST generator 更新+total 重算；test_simlib 断言严格化（generator 模式前缀/计数）。

## 5. 影子刷新（T05）

新库跑 shadow_report（既有 CLI）；报告模板加"数据源清单"节（sources=[仿真库合成]；人工源=reserved，待 labels）；accept_shadow 检查 3 数值断言随新库重算（严格化，授权=本 spec）。

## 6. 任务序列与门禁

T00 同步+key 核对（SET 才继续）；T01 真模型补跑；T02 对账用例（先修后守，TDD）；T03 学习曲线（TDD）；T04 代理指标（TDD）；T05 影子刷新；T06 文本同步+诚实矩阵+gate 25 终态回归 ×2+RETURN。~7 任务，半天量级。
