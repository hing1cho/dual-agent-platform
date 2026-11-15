# Specs — M3 批次 行为规格（WHEN-THEN）

## B-S8 分片

### S1 售后状态机（F-07 reducer，时钟注入）
- WHEN 任意工单生命周期事件（受理/核验/处理/办结/重开请求）
  THEN reducer(events, now) → 新状态纯函数；**非法迁移拒绝**（如未受理直接办结、办结后直接处理）；全部时效判断用注入 now，**业务代码零 datetime.now**（grep 断言）。
- 验证：tests/test_closure_state.py 穷举（合法迁移全图+非法迁移 ≥6 类）。

### S2 24h 重开回滚
- WHEN 办结后 24h 内（now-办结时刻 <24h）用户重开
  THEN 状态回滚至处理中 + **billable_events 对应事件回滚**（reducer 重放计数=重算计数，误差 0）。
- WHEN 边界（now-办结=23h59m59s / 24h00m00s+1s）
  THEN 前者回滚、后者不回滚（转人工通道）。
- 验证：tests/test_reopen_rollback.py（时钟注入边界两例）+ accept_closure 检查 2。

### S3 自动退款执行器（≤100 元）
- WHEN resolved+退款意图+金额 ≤10000 分（100 元）且无需审批
  THEN 执行器真实扣减（demo 口径=租户库 refunds 表记账）+ 成功话术；**失败→回滚+disputed 入队**（disputes 表）+话术转为"已转人工核对"。
- WHEN 金额 >10000 分
  THEN 100% 转人工（escalated），不进执行器。
- WHEN 重复退款请求（同 request 已执行）
  THEN 幂等拒绝（防刷）。
- 验证：tests/test_refund_executor.py（成功/失败回滚/disputed/幂等/超限五路）。

### S4 审批分离（F-07）
- WHEN 同一主体发起退款申请并尝试自行审批
  THEN 权限层拒绝（403 E_FORBIDDEN，审批动作与发起主体绑定校验——svc 审批/发起人=审批人均 deny）；审批动作独立权限（admin:approve，仅 admin）。
- 验证：tests/test_approval_separation.py（自批自签全组合拦截）。

### S5 转人工交接与 SLA
- WHEN escalated
  THEN 生成交接单（会话摘要+判定依据+历史引用，存 handoffs 表）；SLA 超时（注入 now 超 SLA 阈值）→ 审计事件 sla_breach（detail 形状登记 design）。
- 验证：tests/test_handoff_sla.py。

### S6 B-S9 黄金集消费机制（F-04）
- WHEN 黄金集文件存在（golden/GB100_v0.1.csv，仓库外指针路径配置）
  THEN run_eval 扩展：三态判定 vs 标注比对 + kappa 计算函数就绪（**标注列空 → kappa 输出"待标注"如实挂起**）；judge 一致率报告接同一机制。
- 验证：tests/test_golden_harness.py（空标注=挂起、模拟全标注=比对输出）。

### S7 Badcase 闭环
- WHEN 评测分歧/错误
  THEN 入 badcase 库（id/request_id/归因四类/证据链接）；**c-blk-005 首条入库**（judge 分歧，来源 #14）。
- 验证：tests/test_badcase.py。

### S8 门禁与诚实矩阵
- gate.sh 用例 21=accept_closure（B-S8 八项检查）；B-S9 机制进既有 run_eval（用例 14 强化不削弱）；诚实矩阵 FR-B05/06 行"已实现（Demo 口径）"、F-04 行升级、#8 kappa 挂起如实。
- 验证：gate **21 项** ALL PASS ×2；抽查 ≥5 行。

## B-S9 分片出口（独立判据）
① 黄金集消费+kappa 挂起机制就绪；② badcase 库+c-blk-005；③ 失败定位输出（case_id+request_id）；④ 诚实矩阵据实。
## B-S8 分片出口（独立判据）
① 穷举+边界全绿；② 回滚计数误差 0；③ 执行器五路全绿；④ 审批分离全拦截；⑤ 零回归。
