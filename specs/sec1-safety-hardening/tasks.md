# Tasks — SEC1 安全整固批

> 前置=**A M4-2 签收 ✓（派发基线 tag 以其 SIGNOFF 记录为准）**+本 spec 用户批准+CHANGE-PLAN-SEC1-v1 批准（变更单①②③）。TDD 红绿留证；每任务一 commit；commit 前跑 check_protected+check_control_plane 当 lint；**judge.py 零 diff 为全程 grep 判据**。

## T00 同步+前置核验
spec 四件+指令对+变更单入 demo；AGENTS 副本阶段段=SEC1 执行中（工作区权威源不动）；前置核验（A M4-2 签收 tag/端口净态/git 干净）；**影响面 grep 复核**（refund 用例逐 ID 清单=变更单①对账基础/硬拒元组现值/accept_shadow 手工 UPDATE 位置/test_factory_pen 排除清单/audit 探针命令清单转为对抗测试映射表）落 EXECUTION-NOTES。commit `T00`。

## T01 退款守卫+订单解析口径（TDD）
tests/service/test_refund_guard.py（否定/疑问词表命中零执行+审计 3 行 received→judged→responded 无 refund 无 metered/未点名转人工/点名 SO-1-005 退 SO-1-005/跨租户订单转人工包络/pack refund_guard 词表加载）→红；apps/service/refund_guard.py+routers/chat.py 接线（judged 后执行器前）+retail pack refund_guard 键→绿；**expected.json refund 类用例期望变更+对抗用例新增（逐 ID 清单，变更单①边界内）**+EXPECTED_CASES 同步。commit `T01a/b/c`。

## T02 执行器订单守卫+绑定（TDD）
tests/service/test_refund_executor_order.py（同订单二次=duplicate+话术/orders.status 回写/after_sales 绑定消 None/失败路不变/对账误差 0）→红；base/orders/refund_executor.py→绿。commit `T02a/b`。

## T03 rbac 硬拒+base v1.4（TDD）
tests/contract/test_base_version.py 1.4.0+test_rbac service×quote:approve=False 穷举（红）→base/tenants/rbac.py 硬拒元组加值（service 白名单同步移除若有）+bump+冻结记录 v1.4→绿（两侧契约+全量零回归）。commit `T03a/b`。

## T04 shadow promote 真实化（TDD）
tests/service/test_shadow_promote.py（promote 后真实 mode=0/后续 chat 无 shadow 标注/未达标仍拒）→红；routers/shadow.py 同事务 UPDATE+accept_shadow 去手工 UPDATE（检查严格化）→绿。commit `T04a/b`。

## T05 重开回滚归因+口径更正（TDD）
tests/service/test_closure_attribution.py（同 session 两单独立重开只回滚对应单/误差 0）→红；base/workflow/closure.py+recompute 同口径→绿；诚实矩阵 F-08/B05 措辞更正（变更单③）+SIGNOFF 附录登记位预留。commit `T05a/b`。

## T06 域守卫+渗透扩展（TDD）
tests/factory/test_factory_pen.py 解除 knowledge/trace 排除+test_pen_test_tenant 双向跨产品用例（红）→deps.require_platform+四类端点挂守卫→绿。commit `T06a/b`。

## T07 pack schema 加严+既有包合规（TDD）
tests/service/test_pack_schema_strict.py（缺 fallback/非法 status/空 keywords 三拒载反题+四包合规正向）→红；base/packs/schema.py 加严→绿（既有包缺项补包=加法）。commit `T07a/b`。

## T08 A RAG mask+FTS+statement+审计 tenant+导出多包（TDD）
tests（PII 脱敏反题/引号三处 422/fresh 对账 200/退款审计 tenant 在场/export 多包解析）→红；rag_answer mask+search 清洗单源函数+OperationalError 捕获+recompute exists+调用点 tenant+export/verify pack_id 解析→绿。commit `T08a/b`。

## T09 golden+类型校验+seed 确定性+签名/排序+溯源边界+损坏 PDF（TDD）
tests（部分预测 missing 不 KeyError/四类类型 422+零半写入/seed diff=0 严断言/签名覆盖 qty 反题/版本排序 v1.9<v1.10/溯源"3 天"拒绝/损坏 PDF 422）→红；golden.py+eval_golden.py+端点校验+seed FIXED_TS+quotes.py+store latest_published+validate_numbers+parse 异常捕获→绿。commit `T09a/b`。

## T10 CI 修（验证步骤）
ci.yml 重写（venv+lock diff+gate 三步，python 3.12）+check_ci 升级环境断言+--simulate 本地逐步骤模拟 PASS+YAML 语法校验（protected 登记）；GitHub 真跑=登记待推送核对（诚实矩阵）。commit `T10`。

## T11 终态回归+RETURN+停止
审计探针全转绿复跑（否定句/点名/重复/跨产品/引号/PII/shadow/回滚归因——同款命令）×2+gate 全项 ×2+run_eval（B）N/N ×2+run_eval_factory 60/60 ×2+十一验收+accept 家族+verify_traces（runner 后末步）+grep 判据（judge.py 零 diff/零 datetime.now/零宿主域 import）+judge_lite 对拍全等+check_deps 零新增+check_health+端口净态；RETURN.md（逐 ID 对抗清单+期望变更清单+偏差登记）+**停止，交审计**。commit `T11`。
