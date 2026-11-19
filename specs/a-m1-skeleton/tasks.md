# Tasks — A M1 切片

> 前置=REF1 签收 ✓（routers/ 体系+干净地基）+底座 v1.0（m4-exit）。授权链=路线图 A-S1+PRD-A FR-A01+底座 v1.0 冻结记录（A 侧消费授权）。TDD a/b；每任务一 commit。

## T00 同步+前置
spec 四件+指令对入 demo；AGENTS 副本阶段段=A M1 执行中；前置核验（ref1-signoff tag/gate 25/端口净态）；断言影响面 grep 复核（routers 体系挂载点）落 EXECUTION-NOTES。commit `T00`。

## T01 脚手架+auth（TDD）
tests/factory/test_factory_auth.py（factory login/logout/health/跨租户 404）→红；apps/factory 路由挂载（routers/factory.py auth 域，复用 base.tenants）→绿。commit `T01a/b`。

## T02 角色矩阵+A seed（TDD）
tests/factory/test_factory_rbac.py（knowledge_engineer/approver 穷举/B 三角色零改动守护）→红；rbac 加行+seed factory_demo 用户→绿。commit `T02a/b`。

## T03 pack 正式化+chat-lite（TDD）
tests/factory/test_factory_chat.py（四级同构/intents config 回答/escalated/fallback/合成标注）→红；machining_query.json+factory 判定函数（语义同构独立实现）→绿。commit `T03a/b`。

## T04 审计/trace 白嫖接线（TDD）
审计步序（received→judged→responded）+denied 路径+零计量裁定断言→红；log_step/trace 接线→绿。commit `T04a/b`。

## T05 渗透反题+矩阵穷举（TDD）
tests/factory/test_factory_pen.py（A↔B 互访全组合 404 逐字节/denied 审计/越权矩阵）→红→绿。commit `T05a/b`。

## T06 文本同步+收尾
诚实矩阵（A M1 行：骨架+行业权限=已实现 Demo 口径）+路线图 A-S1 状态列+总汇一行+gate 25 终态回归 ×2+run_eval ×2+十一验收+RETURN.md+**停止，交审计**（用户亲自派发）。commit `T06`。
