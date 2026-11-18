# Design — REF1 技术设计

> 依赖白名单：零新增。**手术纪律：五件共享一次全量回归窗口；每任务一 commit；任何一步零回归破功即停机回滚该任务（不跨任务带病推进）。**

## 1. labels 表+三处回写（base/workflow/labels.py 新模块）

- 迁移：`labels` 只增表（ensure_labels_table 幂等，base/workflow/closure.py ensure_schema 同款惯例或独立模块）；reopen 端点 body 增可选 reopen_reason（Pydantic 模型或 dict 校验——既有端点为裸 dict，沿用）；approve 处置 resolution 同理；POST /api/labels（require_auth("labels:write")）；RBAC 矩阵 4 主体×9 动作（+labels:write，admin/agent True）。
- 重放自动回写：run_eval/影子回放工具在 escalated/reopened/disputed 事件处写 labels(synthetic=1)——回放器扩展（消费侧，主口径零改动）。

## 2. badcases 五列迁移+transition 校验（base/eval/badcase.py 扩展）

- ensure_badcase_refactor_columns 幂等（只增列）；`transition_badcase(db, case_id, to_status, fix_target_kind/ref, run_eval_case_result, pack_version_before/after)` 纯函数校验三条件（外部验收判据逐字）；tests/test_badcase_target.py 三缺一情形穷举+合法迁移。

## 3. main.py 拆分（apps/service/routers/ 新包）

- 拆分顺序（每步一 commit+全量绿再下一步，0005）：①routers/auth.py（login/logout/users）②routers/knowledge.py（kb_*）③routers/observability.py（trace/dashboard/widget/static/health）④routers/billing.py+shadow.py ⑤routers/workflow.py（reopen/approve/labels）⑥routers/chat.py（chat+segments+finalize+wiring——chat 纯函数段化：安全层/路由段/判定段/计量段各自成函数）⑦main.py 缩为 app 装配+include_router（≤200 行）。
- 形状守恒守卫：审计/trace/包络/存在性不泄漏断言零改动=拆分正确性的机器证明；judge.py/base/security/router 判定主干 diff=空（允许 router.py 位置移动禁语义改动——router 若移动需在 tasks 申报）。

## 4. 消环（base/gateway 依赖注入）

- reply/request/model_generate/stand_in_reply 增 judge_fn 形参；装配层（routers/chat.py）传 judge；stub.py 同改；`grep -rn "from apps.service" base/` 零命中判据；test_gateway/test_judge 调用点更新（等价迁移）。

## 5. accept_lib（scripts/_accept_lib.py）

- 提取：start_server/stop_server/reset_state（demo 实仓净态）/login/post/get/jbody/audit_rows/check()/EXPECTED_CHECKS 断言/合成标注打印；迁移顺序=从最简（accept_tenant）到最重（accept_skeleton）；每迁移一个→独立 rc=0→commit；迁移 diff=样板删除+lib 调用，断言文本逐条守恒（审计按迁移 diff 复核）。

## 6. 任务序列

T00 同步+前置核验（M4F1 签收+盘点 grep 复核）；T01–T02 labels+靶子（TDD）；T03 消环（TDD）；T04–T09 main.py 分步拆分（六步各 commit+全量绿）；T10 accept_lib 提取+迁移（分步 commit）；T11 文本同步（诚实矩阵/体检脚本判据/总汇）；T12 终态回归 ×2+RETURN+停止交审计。~13 任务，1–1.5 天量级。
