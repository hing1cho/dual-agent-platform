# Tasks — B-S14 切片

> 前置=REF1 签收 ✓（routers/chat.py 终态）+key 在位（真模型轨）。授权链=CHANGE-PLAN-B14-L1-v1+本 spec tasks 逐行。TDD a/b；手术纪律沿用（每步全量绿再 commit）。

## T00 同步+前置
spec 四件+指令对入 demo；AGENTS 副本阶段段=B-S14 执行中；前置核验（m4f1-signoff tag/gate 25/端口净态/key 预检 SET）。commit `T00`。

## T01 助手回复落库（TDD）
tests/test_multiturn.py（四结局全落/交替历史/审计步序不变式零影响）→红；routers/chat.py 落库段增 assistant 行→绿；messages 计数断言族盘点同步（盘点清单授权=proposal）。commit `T01a/b`。

## T02 窗口装配器（TDD）
tests/test_window.py（同 session 过滤=跨会话 0/预算截断/轮数/确定性重放/轮序号）→红；base/dialogue/window.py→绿。commit `T02a/b`。

## T03 多轮接线+trace（TDD）
tests/test_multiturn_wiring.py（mode=model+resolved 才装配/model_generate history 缺省 None 既有逐字/判定签名不变/安全层反题逐位一致/context_turns 条件字段）→红；model_generate 加参+chat_segments 注入+trace 加字段（契约 §6 加字段登记=本 spec+base_schema）→绿。commit `T03a/b`。

## T04 对照题集（TDD）
gen_multiturn_cases.py --source rules（≥15 条含五类反题）+自校验（逐题 judge 可判定）→test_simlib 形状断言族扩展→红→绿。commit `T04`。

## T05 真模型轨验收
multiturn run（key 钥匙串+转发器先例）→省略实体命中+#16 首值 provisional 登记（n=题数）+trace context_turns 实测。key 中途失效=如实挂起（不静默兜底）。commit `T05`。

## T06 文本同步+收尾
诚实矩阵 FR-B03/04 边界行"多轮未做"→已实现 Demo 口径（护栏 6：不写"已具备长期记忆能力"）+阈值 #16 provisional 首值+总汇一行+gate 25 终态回归 ×2+run_eval ×2+十一验收+RETURN.md+**停止，交审计**。commit `T06`。
