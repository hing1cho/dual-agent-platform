# Tasks — REF1 批次

> 前置=M4F1 签收 ✓；**手术纪律：每步全量绿再下一步，任何零回归破功即停机回滚该任务**。授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1（D5/外部 P2 合并）+本 spec tasks 逐行（E8 相关：main.py 拆分哈希变化/accept 迁移 protected 重算/枚举零改动声明）。

## T00 同步+前置
spec 四件+指令对入 demo；AGENTS 副本阶段段=REF1 执行中；**断言影响面 grep 复核**（from apps.service.main 引用族清单落 EXECUTION-NOTES）；前置核验（m4f1 签收/gate 25/端口净态）。commit `T00`。

## T01 labels 表+三处回写（TDD）
tests/test_labels.py（表迁移幂等/reopen_reason 自动回写/approve resolution/直录端点 RBAC 全组合/source 非法 422/跨租户 404）→红；base/workflow/labels.py+三端点增改+RBAC labels:write→绿；test_rbac 9 动作矩阵。commit `T01a/b`。

## T02 重放自动回写+验收判据（TDD）
run_eval/影子回放 escalated/reopened/disputed 写 labels(synthetic=1)→labels 行数=三类计数断言→红→绿。commit `T02a/b`。

## T03 badcase 靶子（TDD）
tests/test_badcase_target.py（五列迁移/transition 三缺一穷举/合法迁移/枚举零改动守护）→红；badcases 五列+transition_badcase→绿。commit `T03a/b`。

## T04 消环（TDD）
tests/test_gateway 更新 judge_fn 注入（缺省 None TypeError/注入等价）→红；gateway+stub judge_fn→绿；`grep -rn "from apps.service" base/` 零命中判据。commit `T04a/b`。

## T05–T10 main.py 六步拆分
每步：拆分→全量 pytest 绿→commit。T05 routers/auth；T06 routers/knowledge；T07 routers/observability+dashboard；T08 routers/billing+shadow；T09 routers/workflow（+labels 端点迁入）；T10 routers/chat（chat 纯函数段化+装配收口 main ≤200 行）。每步断言影响面按盘点清单同步（等价迁移）。

## T11 accept_lib 提取+迁移
_lib.py 提取→accept_tenant 起逐脚本迁移（每脚本一 commit+独立 rc=0）；断言逐条守恒（迁移 diff 审计可复核）；protected 重算。commits `T11.1–T11.11`。

## T12 文本同步
诚实矩阵（labels/靶子/拆分/消环/lib 行）+体检判据登记（files_over_400=0）+总汇。commit `T12`。

## T13 终态回归+收尾
pytest 全量+gate 25+run_eval ×2+十验收（零回归 ×2 窗口）+RETURN（逐任务+断言影响面执行记录）+**停止，交审计**（用户亲自派发）。commit `T13`。
