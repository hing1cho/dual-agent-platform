# 交接指令 — M4F1 批次（M4 签收后首批：D-env 补跑+对账用例+学习曲线+代理指标）

> 前置：M4 签收 ✓（tag m4-exit）+**key 注入核验 SET**（T00 第一关；无 key=停止条件交计划会话，不静默兜底——D1=A 已拍板不得被兜底淹没，0013 课一）。开新会话粘贴；审计用 审计指令-m4f1-batch.md。排他会话纪律生效。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（M4F1 批次：M4 签收后首批）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。产品仓库=demo/（排他窗口归本会话）。

【派发参数】
- 授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1（D1 对账用例/D6 修正后首批/D7 代理指标）+M4 SIGNOFF D-env 补跑承诺（D1=A 兑现）。
- key 状态=用户已确认可用并注入；**T00 第一关=核对 SET（不打印值）；NOT SET=停止条件⑥' 交计划会话，不静默兜底**。key 只走环境变量；usage 缓存字段【厂商自报】标注；key 值永不落盘/打印/入报告。
- 前置：m4-exit tag 在位+gate 24 基线绿+端口净态。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/docs/process/CHANGE-PLAN-REVIEW-2026-11-18-v1.md（授权链=D1/D6/D7）
3. 论证目录/specs/m4f1-batch/ 四件（proposal 断言影响面盘点/specs S1–S6/design/tasks T00–T06）
4. 论证目录/docs/plan/横切技术契约-v0.1.md（§3 时钟注入/§10 依赖纪律）
5. 论证目录/docs/solutions/ 全部（0013 课一不静默兜底/0013 课三取证顺序/0009/0010 净态）
6. 论证目录/demo/scripts/gen_ai_edge_cases.py、shadow_report.py、export_weekly_report.py、check_no_skip.py（T02 形状范本）、gate.sh（24 项现状）
7. 论证目录/demo/specs/m4-batch/RETURN.md（M4 终态与 D-env 登记）

【任务】执行 specs/m4f1-batch/tasks.md 的 T00–T06（TDD a/b；每任务一 commit+授权链）。

【完成的定义】T06 出口：真模型边缘集就绪（generator=model_generated，≥10 条自校验通过）+check_doc_numbers 上线（故意错→FAIL/改回→PASS 判据亲测）+gate **25 项** ALL PASS ×2+学习曲线 6 周时间轴（每点带 n+口径版本）+代理指标行登记+影子报告燃料刷新+数据源清单节+pytest 全量+run_eval 零回归 ×2+RETURN.md+**停止，交审计**。

【自检方式】key 核对不打印值；真模型逐条自校验留痕；对账判据双向亲测；曲线两轨一致（同参可复现）+注入修复变化如实；影子新库数值断言重算核对；时钟注入 grep（新增脚本零 datetime.now）。

【范围边界】判定四级铁律/安全层/路由零触碰；run_eval 主口径 60 条零改动；labels/靶子/main.py 拆分不做（冻结后批次）；阈值表只登记新增行不改既有行；报告叙事禁写占位串字面量；合成标注全覆盖。

【停止条件】①key NOT SET 或执行中失效 ②spec 歧义 ③修后仍 FAIL ④清单外依赖 ⑤对账真值与白名单结构性冲突（如活文档已无计数可对）→ 停交计划会话。
```

## 用户操作清单

1. 终端注入 key：`launchctl setenv MODEL_API_KEY <上次那个key值>`（**key 值不要粘进聊天**）
2. 开新执行会话粘贴本指令
3. RETURN 回计划会话核验 → 派审计（审计指令-m4f1-batch.md，用户亲自）→ 签收
