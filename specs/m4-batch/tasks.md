# Tasks — M4 合并批次

> 前置=M3 补充任务包签收 ✓（tag m3-supplement-signoff）+ ADR-05 lab 签收 ✓（ADR-005 已冻结）+ **D1–D4 用户拍板**（proposal 决策点表，占位符填充后方可派发——0011 前置清单）。TDD a/b；排他会话纪律；每任务一 commit+授权链注释；manifest/protected 重算随任务（批次级授权）。

## T00 文档同步+前置核验
spec 四件+交接/审计指令对入 demo；权威源同步（0006 单向）；demo 前置核验（tag/ADR-005/gate 21 基线绿/端口净态）；**D1–D4 拍板值核对**（缺任一=停止条件⑥）。commit `T00`。

## T01 BE- 事件 ID（TDD）
tests/test_billing.py：BE-<uuid12> 生成/唯一/迁移幂等（只增列 ALTER）+防刷 UNIQUE→红；meter.py billing_id+迁移函数→绿；test_meter 行形状断言严格化更新（盘点清单）。commit `T01a/b`。

## T02 可计费重算器（TDD）
billable_count（注入 now+24h 窗边界 23h59m59s/24h00m00s 严格 ≥+重开回滚排除+影子零计量）误差 0 断言→红；recompute.py 扩展+chat 链影子拦截→绿。commit `T02a/b`。

## T03 月度对账单（TDD）
GET /api/billing/statement?month=：逐条 CSV/四态/阶梯计价汇总/disputed 关联/跨租户 404 逐字节一致→红；端点+pricing_tiers 迁移→绿。commit `T03a/b`。

## T04 看板扩展+ADR-007（TDD）
tests/test_dashboard_metrics.py：四指标+原因分布=审计重算推导/口径文档端点/跨租户 absence→红；dashboard 模板+render+metrics 端点+ADR-007 记录（裁决命中预设规则）→绿；**accept_skeleton 检查 5/8 严格化更新**（盘点清单授权=本 spec）。commit `T04a/b`。

## T05 影子开关+chat 标注（TDD）
shadow_mode=1：响应 shadow=true+影子建议前缀+零计量；缺省 0 零改动（eval 不受影响）→红；迁移+chat 链→绿。commit `T05a/b`。

## T06 仿真库 AI 边缘+台账（D1）
gen_ai_edge_cases.py（D1=A 真模型 ≥10 条留痕+自校验可判定性 / D1=B 规则模板）+SIMLIB_MANIFEST（total≥50 断言测试）→红→绿。commit `T06a/b`。

## T07 变更触发台账（TDD）
check_change_trigger.py 四类哈希/变化→FAIL 差异类别/回归后快照更新→红→绿；run_eval 成功路径写快照（主口径零改动）。commit `T07a/b`。

## T08 周报导出（TDD）
export_weekly_report.py：聚合/知识缺口清单/合成标注/ISO 周命名→红→绿。commit `T08a/b`。

## T09 影子报告+切正式（TDD）
shadow_report.py 反事实统计（自动解决率/误判率 vs 正式期+达标建议 threshold 可配）+POST /api/shadow/promote（RBAC shadow:promote 仅 admin+自批拦截+审计 step=shadow_promoted **契约 §6 加 step 登记**——design §3 形状，契约文档同步+base_schema 常量）→红→绿；test_rbac 7 动作矩阵。commit `T09a/b`。

## T10 底座 v1.0 冻结
base __version__=1.0.0+冻结记录文档（契约测试全绿证据+F-13 单考+补验承诺逐字+A 侧形态就绪声明）；tests/contract 套件核对。commit `T10`。

## T11 端到端可替换时钟（D2=A，TDD）
tests/test_clock.py：CLOCK_SOURCE=fixed 端到端（reopen 24h 窗/对账窗口跨真实日期边界可复现）/缺省 real 逐字→红；base/clock.py（唯一取钟点，fixed 解析失败 fail closed）+main.py 装配层调用点收拢（grep 口径=四业务目录零 datetime.now 维持）→绿。commit `T11a/b`。

## T12 A8 修复
closure.py datetime adapter 显式 ISO（warnings 4→0，断言零改动）。commit `T12`。

## T13 文本同步批（授权=本 spec+M3/lab 建议区归置）
A3 FR-B07 行指针化/A4 expected.json 末尾换行/验收剧本幕 9 影子注记/复用清单 F-04 行/lab 建议区 1、2 条/诚实矩阵大更新（F-08/FR-B08/09/10+CSAT 口径（D4=A）+D3=A 口径澄清+D2=A 时钟源边界声明）。commit `T13`。

## T14 门禁基线（授权任务）
accept_billing/accept_dashboard/accept_shadow ×3（各 EXPECTED_CHECKS 自断言+check_network 白名单登记 0007 判定式）→gate 用例 24 项（gate.sh+G1-gate用例清单.md，protected 重算）；protected/manifest 全量重算。commit `T14`。

## T15 终态回归+收尾
pytest 全量+gate 24+七验收+run_eval 零回归 ×2（净态守护）+RETURN.md（逐任务红绿+偏差清单+断言影响面执行记录）+**停止，交审计**。commit `T15`。
