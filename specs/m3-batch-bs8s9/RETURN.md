# RETURN — M3 合并批次：B-S8 办结状态机 + B-S9 评测机制 执行报告

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径，不声称生产效果。判定链路为规则替身（非模型判定）；#8 kappa 挂起（标注列空，不填估计值）。

> 状态：执行中（本文档随任务推进逐段更新，T12 定稿）。会话=M3 执行会话（单会话排他生效）。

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

### T10 诚实矩阵

（待执行）

### T11 门禁基线

（待执行）

### T12 收尾

（待执行）

## 偏差清单

- D1（T00，流程）：论证目录权威源 AGENTS.md 当前阶段段未反映 M2 出口/M3 派发（0006 再现），按 0011 规则执行侧只改 demo 副本并申报，不改权威源。
- D2（T00，授权内）：protected_baseline 对 tests/helpers.py 的重算提前至 T00（而非 T11）——否则 gate 用例 12 自 T00 起即红，与 T00 出口"gate 20 项基线 PASS"矛盾；授权依据=CHANGE-PLAN-M2-B6-ADJ-v1 C4，commit 信息含变更单号。
- 其余任务无偏差（尚未执行）。
