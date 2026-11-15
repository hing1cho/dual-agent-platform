# RETURN — M3 合并批次：B-S8 办结状态机 + B-S9 评测机制 执行报告

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径，不声称生产效果。判定链路为规则替身（非模型判定）；#8 kappa 挂起（标注列空，不填估计值）。

> 状态：**执行完毕（T00–T12 全部落地，本文档为定稿，交审计）**。会话=M3 执行会话（单会话排他生效）。

## 逐任务记录

### T00 文档同步 + D5 落点

- 文档同步：计划会话已将权威源（AGENTS.md/阈值基线表/CHANGE-INDEX/PRD-B/CHANGE-PLAN-M2-B6-ADJ-v1/0011 复利/B-S6 SIGNOFF）同步入 demo 并逐文件 diff 验证一致（本次 commit 一并入库）；spec 四件 + handoffs 对（交接/审计指令-m3-batch.md）由本任务复制入库。
- AGENTS.md 阶段段：按 0011 规则只改 demo 副本（M2 出口达成 + M3 批次执行中）；**申报**：论证目录权威源 AGENTS.md 阶段段仍为"B-S6 放行待派/M2 进行中（2/3）"旧文案（0006 再现形态），留计划会话处置，执行侧不动权威源。
- D5（C4 授权）：tests/helpers.py post 客户端超时 5s→12s（http 加 timeout 参数默认 5 保持不变，post 显式传 12；断言内容零改动）。protected_baseline 对 tests/helpers.py 一行重算（commit 引用 CHANGE-PLAN-M2-B6-ADJ-v1 C4，E8 更新规则）。
- 全量回归 ×2：`.venv/bin/python -m pytest tests/ -q` —— run A：**321 passed**（145.44s）；run B4：**321 passed**（143.26s）。
- gate 20 项基线：`bash scripts/gate.sh` → **ALL PASS（20 项用例）**，rc=0。
- **环境伪影记录（非代码缺陷）**：run B/B2/B3 三轮出现大规模失败（端口 8000/8001 占用级联 + 热 journal readonly DB，均为 solutions/0009/0010 已记录形态）。根因定位：前一轮被中断/孤儿 uvicorn 进程占端口 + `kill -9` 遗留热 journal；**端口净态确认后启动的单轮全量稳定全绿**（A、B4 两轮），且跑后端口净态。执行纪律沉淀：每轮 pytest/gate 前先 `lsof -iTCP:8000 -iTCP:8001 -sTCP:LISTEN` 确认净态（本批次后续所有回归照此执行）。未改任何检查/断言/期望。

### T01 状态机 reducer（TDD，commit 6d58148/882c8ba）

- 红（6d58148）：tests/test_closure_state.py 先行，红证据=ModuleNotFoundError（base.workflow.closure 收集中断）。覆盖：合法迁移全图/非法迁移 10 类（≥6 达标）/超窗重开拒绝/注入时钟可重放/零系统取时 grep/ensure_schema 四表幂等。
- 绿（882c8ba）：base/workflow/closure.py——design §1 四表 DDL + 纯函数 transition（fail closed）+ apply_event。自指坑一次：模块 docstring 含系统取时字面量被自家 grep 断言扫中，改指代词（0008 教训在写代码侧的应用）。全量回归 328 passed。

### T02 重开回滚（TDD，commit 24fcbf5/e283440）

- 红（24fcbf5）：tests/test_reopen_rollback.py——窗内回滚+误差 0/23h59m59s 与 24h00m01s 注入时钟边界/事件重放重算/未知工单拒绝。
- 绿（e283440）：closure.create_after_sales/reopen_after_sales（迁移成功才动 billable_events；回滚粒度=request_id）；recompute 加 exclude_requests 可选参数（缺省零改动）；main.py reopen 端点（chat:send/窗内 200/超窗 422 走人工通道口径/404 存在性不泄漏）。**修复两处**：ClosureIllegalTransition 别名防 knowledge.store 同名异常遮蔽（kb 端点 422→500 回归被全量测试当场抓住）；control_plane manifest 随任务增量重算（main/recompute 哈希+closure.py 登记）。全量 334 passed。

### T03 退款执行器五路（TDD，commit 351e33a/bf3385d）

- 红（351e33a）：tests/test_refund_executor.py 五路（成功/失败回滚/disputed 入队+已执行可争议/幂等/超限零写入）+边界 10000 分含等于+审计 step=refund 形状断言。
- 绿（bf3385d）：base/orders/refund_executor.py——幂等先于金额检查；失败=refunds 行 rolled_back（回滚记账）+disputes 入队（话术口径=已转人工核对由调用方渲染）；open_dispute 承接 design §1 status 枚举第三值 disputed；超限零写入（100% 转人工由调用方 escalated）；审计 detail=design §2 逐字 {"order_id","amount_cents","status"}。全量 342 passed。

### T04 审批分离（TDD，commit abfbe7c/c7929d9）

- 红（abfbe7c）：tests/test_approval_separation.py 全组合（同主体/agent/viewer/svc 审批/跨主体放行/initiator 缺失 fail closed/端点 403+denied 审计+他租户 404）。
- 绿（c7929d9）：base/workflow/approval.py 双防线（authorize+绑定校验）；rbac admin:approve 加行（T04 授权）+**svc 机制级硬拒**（service 白名单误配也拒——铁律 7 零例外，authorize 对 service 主体结构性拒绝审批动作）；test_rbac 矩阵授权更新（4 主体×6 动作）；main.py 审批端点；execute_refund 加 initiator 可选参数（加参零破坏）。manifest 重算 38 文件。全量 354 passed。

### T05 交接与 SLA（TDD，commit 0a136d8/e3c052c）

- 红（0a136d8）→ 绿（e3c052c）：base/workflow/handoff.py——escalated 交接单（摘要=文本截断 200 字+pack hits 判定依据入 summary 列，design §1 四列形状零扩展）；SLA 24h 常量注入 now、严格大于才超时、超时写 sla_breach（detail={"session_id","hours_overdue"}，design §4 逐字）、同会话取最早最严。manifest 登记 handoff.py。全量 361 passed。

### T06 黄金集消费机制（TDD，commit c8a6c17/7a66a7e）

- 红（c8a6c17）→ 绿（7a66a7e）：base/eval/golden.py——GOLDEN_PATH env（默认=论证目录/golden/ 仓库外，E4 不进 demo 树）；缺文件=机制挂起；标注列空=kappa 挂起（待标注，不填估计值）；全标注=三态比对（n/一致率/kappa/分歧 case_id 清单）；手写 Cohen's kappa（教科书算例 0.4 精确命中，round 6 位）；三态映射 resolved→已解决/unresolved→未解决/escalated→未判定；judge 报告同源出口 print_report。run_eval --golden=黄金集模式只跑机制不跑重放（无参 60/60 口径零改动+REPO_ROOT sys.path 自举）。kappa 浮点精度与脚本 sys.path 两处测试抓修。全量 374 passed。

### T07 Badcase 闭环（TDD，commit d0388ff/bb0c814）

- 红（d0388ff）→ 绿（bb0c814）：base/eval/badcase.py——归因四类枚举（越界 ValueError 零副作用）/badcases 表运行期幂等/request_id 可空（历史批次案例以证据链接回溯）/c-blk-005 首条入库幂等（判定错+证据链接=m0-lab/reports/judge_eval.md #14 口径：期望 escalated 两轮稳定误判 resolved）。全量 380 passed。

### T08 accept_closure（commit 278646a）

- scripts/accept_closure.py：design §7 八项逐字（穷举/边界回滚/执行器五路/审批分离/交接单/SLA/幂等/零 datetime.now grep）；检查 1-7 委托 TDD 测试文件（单一来源不重写断言）+检查 8 独立复扫；EXPECTED_CHECKS=8；净态端口守护（步骤 0）。
- **8/8 ×2 连跑一致**（run A2/B rc=0，仅耗时抖动）。一次修正：pytest -k 多参数拆分（"file -k expr" 误作单一路径 → no tests ran）。

### T09 既有回归（本次 commit）

- 全量 pytest：**380 passed**（147.55s）。
- 七验收全绿：skeleton/tenant/observability/gateway/knowledge/scenepack/dialogue 全部 rc=0 验收结论=全部 PASS（前六验收 + tenant，共 7 脚本零回归）。
- run_eval ×2：60/60 全部 PASS ×2（无参调用口径零改动）。
- c-blk-005 正式入库：data/badcases.db（gitignored）行数=1，case_id=c-blk-005，attribution=判定错，evidence=#14 报告链接，synthetic=1，复核 SELECT 命中。

### T10 诚实矩阵（commit ac1ad4d）

- IMPLEMENTATION_STATUS.md 六处据实更新：F-04 行升级（黄金集消费机制+kappa 挂起边界）/F-07 行"未做"→已实现 Demo 薄层（含"chat 判定路径未接线执行器"边界）/FR-B05、FR-B06 桩→已实现 Demo 口径（含生产抽检口径=设计目标未经验证边界）/FR-B07 机制层/kappa 挂起/F-01 边界句（审批分离已落地）；#8 kappa 挂起如实；阈值表 #8 行原文即 ⏸ 待标注（零改动），#14 依据列 c-blk-005 "候选"→"已登记 badcase 库"（事实更新）。

### T11 门禁基线（授权任务，commit cc7509d）

- gate.sh 用例 21=closure acceptance（specs/m3-batch-bs8s9 tasks T11 授权；注释登记授权链）。
- check_network 白名单登记 accept_closure.py——0007 判定式自查：同类先例（B-S3/B-S5/B-S6/B-S7 四例）∧只增不减（白名单 +1）∧可一行回滚∧RETURN 申报（本段）；命中原因=端口探针 socket. 字面量。
- protected_baseline 重算：gate.sh/check_network.py/control_plane_manifest.txt/tests/test_rbac.py 授权改动 + 7 个新测试文件登记（56 文件哈希一致）；control_plane_manifest 补 base/eval/{golden,badcase}.py（41 文件）。
- **gate 21 项 ALL PASS ×2**（rc=0 ×2，/tmp/t11_gateA.log、t11_gateB.log）。

### T12 收尾（本次 commit）

- 终态回归（净态启动、跑后端口净态）：
  - gate.sh **21 项 ALL PASS ×2**（/tmp/t12_gate1.log、t12_gate2.log）；
  - pytest 全量 **380 passed ×2**（gate1 内含 1 轮 + 独立 1 轮）；
  - accept_closure **8/8 ×2**（gate 内 ×2 + 独立 1 轮，三次全 PASS）；
  - run_eval **60/60 ×2**（gate ×2 + 独立 1 轮，三次全 PASS）；
  - 七验收（skeleton/tenant/observability/gateway/knowledge/scenepack/dialogue）经 gate 内两轮全绿，零回归。
- **#8 kappa 挂起声明（如实）**：G-B100 黄金集标注列全空（用户标注 12–20h 属 B M3 人力），base/eval/golden.py 输出 status=suspended、"待标注"、kappa=None——机制就绪≠标注就绪，未填任何估计值；judge 一致率三方对齐报告接同一机制，标注完成后自动出数。运行证据：`GOLDEN_PATH=<私藏目录> run_eval.py --golden` → "kappa 挂起：标注列空（0/100 已标注）"。
- 工作区交付树终态：git status 干净（本 commit 后）、端口净态、gate/pytest/accept/run_eval 全绿。

## 偏差清单

- D1（T00，流程）：论证目录权威源 AGENTS.md 当前阶段段未反映 M2 出口/M3 派发（0006 再现），按 0011 规则执行侧只改 demo 副本并申报，不改权威源。
- D2（T00，授权内）：protected_baseline 对 tests/helpers.py 的重算提前至 T00（而非 T11）——否则 gate 用例 12 自 T00 起即红，与 T00 出口"gate 20 项基线 PASS"矛盾；授权依据=CHANGE-PLAN-M2-B6-ADJ-v1 C4，commit 信息含变更单号。
- D3（T02/T04/T05/T11，授权内）：control_plane_manifest/protected_baseline 重算随任务增量提交（每 commit 含任务号），T11 汇总核验（56+41 文件）——否则全量回归自 T02 起持续红（F-13 验收测试），与 0005"红转绿后全量回归再 commit"矛盾；T11"manifest/protected 重算"为批次级授权。
- D4（T04，design 细化）：refunds 表加 initiator 列（design §1 DDL 未含）+ refunds.status 第四值 'approved'（design §1 注释枚举 executed|rolled_back|disputed 之外）——审批绑定校验（发起主体≠审批主体）与审批放行记录所必需，均只增不减；refunds 建表在 closure.ensure_schema（种子脚本零改动，运行期建表）。
- D5-执行（T04，授权内）：base/tenants/rbac.py admin:approve 加行 + tests/test_rbac.py 矩阵更新（4 主体×6 动作）——授权=specs/m3-batch-bs8s9 design §6"RBAC 加 admin:approve 行（授权=本 spec）"。附加强化（非授权面扩张）：authorize 对 service 主体机制级硬拒 admin:approve（铁律 7 零例外，svc 白名单误配也拒）——比"白名单不含"更强，非削弱。
- D6（T02/T04，spec 细化申报）：recompute 加 exclude_requests 可选参数、execute_refund 加 initiator 可选参数——均缺省零改动、加参不破坏既有调用。
- D7（T08，脚本自检）：accept_closure.py 首跑检查 6/7 假红（pytest "-k" 表达式误并入路径参数 → no tests ran），修正为多参数传递后 8/8 ×2——属执行 bug 修实现，检查语义零改动。
- D8（T06，设计口径申报）：run_eval --golden 定义为"黄金集评测模式=只跑机制不跑 60 条重放"（design §5 仅写"--golden 参数"未定语义）；无参调用口径零改动（gate 用例 14 不变）。三态映射（resolved→已解决/unresolved→未解决/escalated→未判定）为机制缺省口径，标注完成后如有出入走变更单。
- D9（T03，design §2 联动点申报）：design §2"main.py resolved+intent=refund → 执行器"联动点本批次未接线进 chat 判定路径——依据：①范围边界"判定四级铁律/安全层零触碰（B-S6 交付）"；②接线将改变审计"恰好 3 行"不变式与 run_eval 8 条 refund 用例期望答案（期望值变更=停止条件③需用户批准）；③tasks.md T03/T04 任务序列未含 chat 接线任务。执行器五路/端点/审计 step=refund 形状均已落地并验收（检查 3/4/7）；接线建议交计划会话裁决（M4 按需）。
- D10（T00，环境伪影记录，非偏差）：全量回归 run B/B2/B3 三轮大规模失败（端口占用级联+热 journal readonly），根因=孤儿 uvicorn 进程+kill -9 遗留（solutions/0009/0010 已记录形态）；净态确认后单轮稳定全绿（A/B4），沉淀"每轮回归前 lsof 端口净态确认"纪律，未改任何检查/断言/期望。

## 铁律自查

- 合成标注：新增 .md 交付物（本 RETURN）首部标注行 ✓；check_labels 全 PASS ✓。
- key 只走环境变量：本批次零新增 key 相关代码；check_secrets 全 PASS ✓。
- 黄金集不入库：测试夹具 CSV 为临时构造于 .pytest_tmp，仓库 0 命中（check_golden_deny 273 tracked 文件）✓。
- 检查不削弱：全部基线更新均有任务号/变更单号授权（D2/D3）；断言内容零改动（D5 修 helpers 超时属 C4 授权的假红根治）✓。
- 审批不可绕过：双防线（端点 require_auth + 模块 authorize/绑定）+svc 机制级硬拒+E7 全组合拦截测试 ✓。
- 时钟注入：业务代码（base/workflow|orders|eval）零 datetime.now（grep 断言+验收检查 8）✓。
