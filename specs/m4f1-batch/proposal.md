# Proposal — M4F1 批次（M4 签收后首批）：D-env 真模型补跑 + 文档数字对账 + 学习曲线 + 代理指标

> 日期：2026-11-18 ｜ 状态：spec 起草完成；**派发前置=key 注入（用户终端 launchctl setenv / 会话 export，key 值不入聊天不入文件）**
> 授权链：CHANGE-PLAN-REVIEW-2026-11-18-v1（用户 2026-11-18"按推荐"批准）——D1 对账用例/D6 修正后首批/D7 代理指标/§4 M4 签收后首批排期 + M4 D1=A 补跑承诺（M4 SIGNOFF 待办声明）。前置=M4 签收 ✓（tag m4-exit，2026-11-18）。

## 为什么是"签收后首批"

外部审计（合并版）最高杠杆三件全在本窗口：①AUD-01 文档数字机器对账（3 度复发、check_* 10 个唯独没这项）；②S-3 学习曲线（进步可见=J3）+分母冻结条款（AUD-15 别重犯最贵教训）；③D-env 真模型补跑（D1=A 拍板兑现+AUD-14 燃料真模型化第一步）。本批全部为文本/脚本/数据层，**不碰判定语义与控制面判定段**（冻结闸门已过但重构批次另有排期）。

## 范围

1. **T01 D-env 真模型补跑**（D1=A 兑现）：gen_ai_edge_cases.py 真模型模式重跑——DeepSeek 双档生成边缘场景（MODEL_SYSTEM 三态口径+temperature=0+逐条规则 judge 自校验，≥10 条）；**替换** ai_edge_cases.json 规则模板集（旧集留 raw 留痕）；SIMLIB_MANIFEST generator 字段更新（rule_template_fallback_no_key→model_generated_<date>）；台账 total 相应更新。
2. **T02 AUD-01 对账用例**：`scripts/check_doc_numbers.py`（5 真值=specs 目录数/变更单数/复利笔记数/test 文件数/gate 用例数，从文件系统推；白名单活文档逐一对账，不一致 FAIL）；**先修活文档过时数字**（CONSTRAINTS:31 gate 20/21 注记等——checker 上线前清零）；gate 24→25（授权=本单 D1=A；G1-gate用例清单+gate.sh protected 重算）。
3. **T03 S-3 学习曲线**：`scripts/learning_curve.py`——6 周合成时间轴（seed+仿真库回放），三列曲线（自动办结率/引用正确率/每单成本）+修复标注点+**每点带 n 与口径版本号**（AUD-15 分母冻结条款=本 spec 顶部条款）；输出 reports/learning_curve.md 被周报消费（幕 9.6/J4）。
4. **T04 D7 代理指标**：阈值表新增行（"满意度代理（重开+二次追问）"，**标注代理、不叫 CSAT**）；proxy 计算=会话内用户消息≥2 且关键词重叠启发式，入学习曲线列；代理口径文档化。
5. **T05 影子报告燃料刷新+双源预留**：新库重跑 shadow_report（反事实统计刷新）；报告增"数据源清单"节（当前=仿真库合成；人工已办结源=待 labels 批次接入点预留，AUD-14 完整双源依赖该批次）。
6. **T06 文本同步+收尾**：诚实矩阵/阈值表行/总汇；gate **25 项**终态回归 ×2+RETURN。

## 范围外

labels 表/badcase 靶子/main.py 拆分/消环/accept_lib（冻结后一次重构批次）；L1 多轮（B-S14，变更单另立）；真实 CSAT 采集；阈值数值冻结（无对照数据不动）。

## 决策点

无新增（全部由 CHANGE-PLAN-REVIEW-2026-11-18-v1 覆盖）。**派发前置=key 注入**：T00 核对 `MODEL_API_KEY` SET 才执行 T01；**无 key=停止条件交计划会话（不静默兜底——0013 课一：兜底不得淹没已拍板的 D1=A）**。

## 断言影响面盘点（0013 课二）

- gate.sh 用例 24→25（gate.sh+G1-gate用例清单.md，protected，授权=本单）。
- check_doc_numbers 白名单含 CONSTRAINTS.md——T02 先修其 ：31 过时数字（活文档修正=本单授权），checker 上线即守护。
- SIMLIB_MANIFEST/ai_edge_cases 更新→test_simlib 断言（generator 字段/计数）严格化更新。
- shadow 报告产物刷新→accept_shadow 检查 3 数值断言（45.3%/1.0%）随库更新严格化重算。
- 阈值表新增行=登记性新增（AUD-15 先例），不改既有行。
- run_eval 主口径 60 条零改动；manifest/protected 随任务重算（既有批次级授权惯例）。
