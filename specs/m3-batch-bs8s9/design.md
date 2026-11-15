# Design — M3 批次技术设计

> 依赖白名单：零新增第三方依赖。两项已批落点：T00 执行 D5 修复（helpers.post 超时 5s→12s，CHANGE-PLAN-M2-B6-ADJ-v1 C4）；时钟注入铁律全程生效（契约 §3）。

## 1. 状态机（base/workflow/closure.py）

```sql
after_sales(id TEXT PK, session_id TEXT, order_id TEXT, state TEXT,       -- accepted|verifying|processing|closed|reopened
            opened_at TEXT, closed_at TEXT, refund_cents INTEGER, synthetic INTEGER)
refunds(request_id TEXT PK, after_sales_id TEXT, amount_cents INTEGER, status TEXT,  -- executed|rolled_back|disputed
        created_at TEXT)
disputes(id TEXT PK, request_id TEXT, reason TEXT, created_at TEXT)
handoffs(id TEXT PK, session_id TEXT, summary TEXT, created_at TEXT)
```

- reducer：`transition(state, event, now) -> state`（纯函数；合法迁移表写死并穷举测试）；
- 重开回滚：事件重放（events 列表重算 billable——`recompute` 扩展，误差 0 断言）。

## 2. 退款执行器（base/orders/refund_executor.py）

```python
execute_refund(db, order_id, amount_cents, now) -> {executed|failed|over_limit}
```

- 阈值 10000 分常量；失败注入=测试构造（库存/约束冲突），不引入故障框架；
- 与 judge 联动点：main.py resolved+intent=refund → 执行器 → 话术按结果分支（成功=原话术、失败=转人工核对话术+disputes 行）；
- 审计：refund 事件写 audit detail（step=refund，**新 step 形状登记于本 design：`{"order_id","amount_cents","status"}`**，契约 §6 演进=加 step）。

## 3. 审批分离（base/workflow/approval.py）

- RBAC 加 `admin:approve`（admin only）+ 绑定校验：refund 发起主体（session 的 principal）≠审批主体（权限层强制，自批自签 deny）；demo 审批端点 POST /api/refunds/{id}/approve。

## 4. 交接与 SLA（base/workflow/handoff.py）

- escalated → handoffs 行（摘要=会话文本截断+判定依据=pack hits）；SLA 阈值常量（24h，注入 now）超时 → log_step(step="sla_breach", detail={"session_id","hours_overdue"})。

## 5. 黄金集消费（base/eval/golden.py）

- 配置：GOLDEN_PATH 指向 论证目录/golden/（仓库外，**不进 demo 树**——路径常量+存在性检查，缺文件=机制挂起输出）；
- kappa：sklearn 不引入——手写 Cohen's kappa（公式 20 行，纯函数）；
- 三态比对：run_eval 扩展 `--golden` 参数；标注列空 → 输出"待标注"（挂起）。

## 6. main.py/权限增量

- 端点：POST /api/after_sales/{id}/reopen（chat:send 权限）、POST /api/refunds/{id}/approve（admin:approve）；RBAC 加 admin:approve 行（授权=本 spec）。

## 7. 测试策略

- TDD：closure reducer 穷举、refund 执行器五路、审批分离全组合、reopen 边界（注入 now）、golden 空标注挂起、badcase 落库。
- D5 落点：T00 改 helpers.post 12s（授权 C4）+ 全量回归 ×2 取证。
- accept_closure.py：8 项（穷举/边界回滚/执行器五路/审批分离/交接单/SLA/幂等/零 datetime.now grep）。

## 8. 任务序列

T00 同步+D5 修复落点；T01–T05 B-S8（状态机/回滚/执行器/审批/交接 SLA，各 TDD a/b）；T06–T07 B-S9（golden 机制/badcase）；T08 accept_closure；T09 既有回归；T10 诚实矩阵；T11 门禁（用例 21+基线）；T12 收尾 RETURN。
