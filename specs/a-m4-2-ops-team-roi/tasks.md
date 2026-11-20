# Tasks — A M4-2 批次

> 前置=A M4-1 签收 ✓（a-m4-1-signoff）+本 spec 用户批准+CHANGE-PLAN-A4-2-v1 批准（用户随 spec 拍板）。TDD 红绿留证；每任务一 commit；全量 pytest 每 task 绿后再 commit（0005 规则）；**每 commit 前跑 check_protected+check_control_plane 当 lint**（A M3 自省②）。

## T00 同步+前置核验
spec 四件+指令对+变更单入 demo；AGENTS 副本阶段段=A M4-2 执行中（**工作区权威源不动**，0011 课二）；前置核验（a-m4-1-signoff tag/端口净态/git 干净/零 key 需求确认）；断言影响面 grep 复核（proposal 盘点逐项复核+rbac 穷举表/test_seed 表集合/控制面哈希检查清单）落 EXECUTION-NOTES。commit `T00`。

## T01 base v1.3.0 RBAC 加行（TDD）
tests/contract/test_base_version.py 同步 1.3.0（红）→ base/tenants/rbac.py 加 workorder:manage（knowledge_engineer+admin；B 三角色行零 diff）+base bump+冻结记录 v1.3 条目→绿（两侧契约测试+全量 pytest 零回归）。变更单①（已批）。manifest 重算。commit `T01a/b`。

## T02 maintenance pack+种子（TDD）
tests/factory/test_factory_maintenance_pack.py（schema v1/槽位齐全/无成本模型/E6 错装拒载/注册表登记/控制面哈希不变）→红；apps/factory/packs/maintenance.json+注册表+种子设备/语料（seed 固定）→绿。commit `T02a/b`。

## T03 设备工单状态机（TDD）
tests/factory/test_factory_workorder.py（MW- ID/穷举迁移/双步办结反题=未 confirm 不可 close/时钟注入/跨租户 404）→红；apps/factory/workorder.py（DDL+transition 纯函数+seed 系表）→绿（test_seed 表集合断言严格化同步——预授权）。commit `T03a/b`。

## T04 工单 API+检索处置+回填治理（TDD）
tests/factory/test_factory_workorder_api.py（创建/suggest 检索带引用/零命中拒答转补录 WO- 衔接/confirm-fix/close-visit/backfill→draft→publish→回填前/后检索双态/越权矩阵 403/denied）→红；routers/workorder.py（六端点）→绿。commit `T04a/b`。

## T05 报价小组编排+留痕（TDD）
tests/factory/test_factory_team.py（TR- run_id/四站顺序/难档终止如实/合规 fail 终止/draft 终点不签发/team_handover 审计恰 3 行+trace 投影/零宿主域 import）→红；apps/factory/team.py+routers/team.py+**role prompt 文件 apps/factory/roles/{analyzer,compliance}.md（版本库）+角色执行器 mode 参数（rule 缺省/model 经 gateway 降级链）**→绿（含核算员恒 rule 结构断言=team.py 核算段无 gateway 调用 grep）。commit `T05a/b/c`。

## T06 团队对拍+不可绕过反题+model 轨（TDD）
tests/factory/test_factory_team_guard.py（产出 vs 独立 costing 逐层全等/engineer token 调 issue=403/编排响应无 quick 字段=快估不进签发/费率卡版本在位断言）→红；guard 校验器固化→绿；**model 轨**：余额预检亲测（轻量探活）→200=双轨出数（解析特征草稿+合规说明经规则校验器入库+degraded 无发生断言+双口径并记），402/无 key=挂起登记降级 rule（M4F1 D1 先例：留痕+不阻塞）——两分支都要亲测（无 key 分支=结构性可测）。commit `T06a/b/c`。

## T07 ROI 重算+端点（TDD）
tests/factory/test_factory_roi.py（时效中位+截尾样本单列/签发率同屏/采纳率零改动口径/refused runtime 口径/知识命中率恒挂起不填估计值/重算对账误差 0/跨租户隔离）→红；apps/factory/roi.py+routers/roi.py（JSON+口径文档+HTML）→绿。commit `T07a/b`。

## T08 gate 29+阈值 #20+文本同步
scripts/accept_a4_2.py（EXPECTED_CHECKS=9，_accept_lib 复用，检查①–⑨=specs S7）+gate.sh run 29+G1 清单 29 行+**计数行四处同步**（CONSTRAINTS/G1/README/AGENTS 文档地图——A M4-1 签收批漏改教训入 checklist；check_doc_numbers 真值联动双向亲测）；阈值表 #20 新行（A ROI 指标 provisional 带实测 n+知识命中率挂起登记，变更单③）+**#21 新行（团队 model 轨角色质量：解析特征校验通过率/合规说明与规则判定一致性，provisional 带 n；402/无 key=挂起如实）**；诚实矩阵（FR-A12/A18/A08 行+F-07 交接单 chat 接线缺口引用+A-S5/S6/S7 状态）+路线图 A-S5/S6/S7 状态列+总汇 §8 A M4-2 段。commit `T08`。

## T09 终态回归+RETURN+停止
gate 29 ALL PASS ×2+run_eval_factory 60/60 ×2+run_eval（B）60/60 ×2+十一验收 11/11+accept_a4_2 连跑两次+verify_traces（runner 清场后末步=0013 课三）+check_health files_over_400=0+grep 判据全 0+judge_lite/pack/B 消费面对 a-m4-1-signoff 零 diff+check_deps 零新增+**model 轨断言（核算段无 gateway 调用/model 输出经校验器/降级留痕）**+端口净态；RETURN.md（证据+偏差登记+断言同步清单逐处）+**停止，交审计**（用户亲自派发）。commit `T09`。
