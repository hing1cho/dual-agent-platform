# Specs — M3 补充任务包 行为规格（WHEN-THEN）

### S1 执行器接线（T1，D9）
- WHEN chat 判定 resolved 且 intent=refund 且金额 ≤10000 分
  THEN 调用 execute_refund → **话术与执行结果分支一致**（成功=登记完成口径；失败=已转人工核对+disputes）；trace 主 span 含 refund step（verify_traces 投影对账 OK）。
- WHEN 金额 >10000 分
  THEN 100% 转人工（escalated），不进执行器（现状语义不变）。
- WHEN 重复请求
  THEN 幂等拒绝，话术明示已登记过。
- 审计：退款路径恰 4 行（received→judged→refund→metered/responded）；失败路径 refunds=rolled_back。
- 验证：tests/test_chat_refund_wiring.py（三路 runtime 级）+ run_eval 新期望 ×2。

### S2 escalation_reason（T2）
- WHEN 产生 escalated 判定
  THEN 审计 detail 增 `escalation_reason ∈ {拦截词, 超权限, 低置信, 客户主动}`（判定链上下文映射；无法归类=「客户主动」缺省并 warn 日志，不许空值）。
- 验证：tests/test_escalation_reason.py 四类逐类+缺省路径；契约 §6 加字段登记（design §2）。

### S3 kappa CI（T3）
- WHEN 黄金集全标注比对输出
  THEN kappa 报告带 n、一致率、kappa、**95% CI**（正态近似）；空标注=全挂起（CI=None）。
- 验证：tests/test_golden_harness.py 扩展（已知算例 CI 数值断言）。

### S4 引用判定（T4）
- WHEN 黄金集标注含引用真值列
  THEN 比对输出引用三态（correct/missing/extra）逐条+汇总；标注列空=挂起。
- 验证：tests/test_golden_harness.py 扩展（构造小样本三态）。

### S5 通用（gate/回归）
- gate 21 项不变（无新用例）；pytest 全量+七验收+run_eval 零回归 ×2；manifest/protected 随任务重算（授权链注释）。
