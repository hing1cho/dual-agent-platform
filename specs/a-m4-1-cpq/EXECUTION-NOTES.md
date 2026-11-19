# EXECUTION-NOTES — A M4-1 批次执行交接笔记（边执行边维护）

> ⚠️ 合成演示数据 —— 本笔记属 Demo 交付物工作记录，全部数据为合成演示口径。

- T00（2026-11-20）：spec 四件对入 demo（specs/a-m4-1-cpq/ 四件）+指令对入（handoffs/交接指令-a-m4-1-cpq.md+审计指令-a-m4-1-cpq.md）+变更单入（docs/process/CHANGE-PLAN-A4-CPQ-v1.md）；AGENTS 副本阶段段=A M4-1 执行中（工作区权威源不动，0011 课二）；本档案建档。前置核验：a-m3-signoff tag 在基线（HEAD=fe77e06=tag 后 3 个 docs 镜像 commit）✓、git 干净（仅 T00 同步新文件+AGENTS 副本阶段段一行）✓、端口 8000/8001/8002 lsof 净态 ✓、零 key 依赖确认（本片零模型调用无 key 需求；依赖白名单零新增——fastapi/pytest/uvicorn 既有，stdlib+Decimal 足够）✓。
- **变更单状态行注记（如实登记，交审计）**：CHANGE-PLAN-A4-CPQ-v1.md 文件头与 CHANGE-INDEX.md 状态列仍为"proposed（待批准）"机械状态行，**派发指令明示"已批 gate 28/D-A2 解除/base v1.2.0/契约第 11 例变更单"**——用户批准以派发指令为准（用户=唯一批准人，批准动作已完成）；状态行翻转+工作区权威源回写=变更单「回写义务」指派计划会话在批准+签收时执行（本执行侧不动工作区、不自行改登记状态行）。若审计认定状态行未翻转构成前置缺口，按停止条件⑥处置。
- **T00 断言影响面 grep 复核清单（0013 课二；proposal A–F 组逐项亲验，本切片行为变更=chat resolved 步序 responded→metered+签发操作恰 2 行+CPQ 新表族+base v1.2.0+gate 27→28）**：
  - **A 组零计量断言族（逐行行号亲验=T00 时点，严格化同步=T08 预授权[变更单②]，方向性只增不减）**：
    - tests/factory/test_factory_chat.py：L205 `billable is False`（intent resolved 用例）→True；L210 步序 `["received","judged","responded"]`→`["received","judged","metered"]`；L282-299 trace 投影用例 main_steps 断言同步；L221（escalated）/[L232（unresolved）] billable False 不变；文件头 docstring D-A2 段同步。
    - tests/factory/test_factory_chat_rag.py：L4 docstring；L103 billable→True（RAG 答出）；L106/L120 答出步序末位 metered；L142/L156 拒答 4 行不变；L190 pack intent resolved 3 行→metered 收尾；L205 pack escalated 3 行不变。
    - tests/factory/test_factory_observability.py：L10 docstring+L149-163 `test_zero_metering_invariant_all_factory_requests` **语义反转**（resolved 恰 1 行 metered+escalated/unresolved/denied 恒无 metered=检查加严，E8 授权=变更单②）。
    - tests/factory/test_run_eval_factory.py：L49/L56 fixtures audit_steps；L126 billable 字面量；L140/L147/L154/L160 步序期望参数（compare_case 步序分支随 T09）。
    - scripts/eval_factory_metrics.py：L19 RAG_STEPS 单常量→answered/refused 双常量；L49-50 compare_case 分支。
    - scripts/run_eval_factory.py：docstring L16 步序描述（逻辑走 metrics 层）。
    - apps/factory/routers/factory.py：chat 编排层计量段+docstring L12-14+widget HTML L56"骨架期零计量"文案。
    - data/synthetic/seed.py：L203-205 "本表恒空"注释同步（billable_events 不再恒空）。
  - **B 组表集合断言族**：`tables ==` 全仓 grep=2 处（test_factory_rbac.py L141+test_factory_import.py L274，无 test_seed.py 命中——A M3 起表集合断言仅此两处）；T01 增 CPQ 表族后严格化同步（预授权=proposal B 组+tasks T01，只增不减）。
  - **C 组 base v1.2.0**：base/tenants/rbac.py（approver 行+quote:approve/knowledge_engineer 行+quote:write+注释行授权链；B 三角色行零 diff）、base/billing/meter.py（BILLABLE_EVENT_TYPES 白名单+record_event 守卫改白名单判断；BILLABLE_EVENT_TYPE 单值常量保留=closure.py L22 import 零 diff）、base/__init__.py __version__ 1.1.0→1.2.0、tests/contract/test_base_version.py 断言+docstring 同步。消费面核验：closure.py import BILLABLE_EVENT_TYPE（单值常量保留故零 diff）；apps/service/recompute.py 不 import meter 常量（零影响）；tests/test_meter.py B 语义（非白名单事件类型静默忽略——白名单语义下 "resolution" 行为逐字不变）。
  - **D 组 gate 27→28（T10）**：gate.sh run 28+头注/echo 27→28；G1 清单第 28 行+头注演进链末值；check_doc_numbers 白名单 gate 总数行 demo 命中恰 3 处（demo AGENTS L112 文档地图行/CONSTRAINTS L31 落地注记/G1 清单 L5 演进链；demo README/IMPLEMENTATION_STATUS/路线图/阈值表 grep 复核 0 总数声明行）；protected 重算（gate.sh+G1 清单行）；工作区权威源副本（含 CONSTRAINTS 工作区 25→28 漂移补齐）=计划会话签收批回写（0006，本侧不动）。
  - **E 组 manifest/protected 基线（T00 时点快照）**：control_plane_manifest.txt 70 行（apps/factory 全家+base 全家在册；新增 6 文件 ratecard/costing/quotes/recompute/routers/cpq.py 逐个登记+factory.py/eval_factory_metrics.py 行重算；scripts/ 不在扫描域）；protected_baseline.txt 98 行（tests/**/*.py+scripts/gate.sh+check_*+G1 清单在册；新测试族逐文件登记；accept_a4_cpq.py 在 scripts/ 但 check_* 模式外——**accept 脚本无 protected 模式命中，A M3 accept_a3_qa 先例同款不登记**）。
  - **F 组核对零改动项（亲验 ✓）**：scripts/verify_traces.py TERMINALS 已含 metered（L23）；tests/contract/base_schema.py AUDIT_STEPS 已含 metered（L15，cpq_event 新 step 登记=T10 demo 副本契约 §6 追加，base_schema 是否加键=cpq_event detail 必含键集逐字→T10 随登记评估，登记文本含 event/quote_id/rate_card_version/from/to 五键）；accept_skeleton.py（B 域）/run_eval.py（B）/judge_lite.py/judge.py/machining pack/closure.py/approval.py 对 a-m3-signoff 零 diff（git diff --stat 实测空）。
  - **grep 判据基线（T00 实测）**：apps/factory 零 datetime.now/utcnow=0；apps/factory 零 apps.service import=0；base/ 零 import apps=0；judge_lite.py sha256=2610dac0500464e27d01733638bc1e2e7e57f76f7e0f10e43b6f9f929c0cf5c8（=manifest 在册值，每任务守恒判据 git diff a-m3-signoff 为空）。
  - **check_network 白名单现状**：ALLOWLIST_FILES=1 项（_accept_lib.py）；T04 起 +2（gen_factory_cpq_data.py/accept_a4_cpq.py 含 socket/urllib 自起自停样板，变更单⑥登记授权，_accept_lib 同族先例，0007 判定式四要件全满足：accept/生成器家族同类 ∧ 白名单只增不减 ∧ 一行可回滚 ∧ RETURN 申报）。
  - **真值快照（check_doc_numbers 基线）**：specs 目录=16、变更单=14、复利笔记=14、test 文件=57、gate=27——T00 后 specs 16→17、变更单 14→15（白名单无该两真值计数行，不触发）；test 文件 57→65 随新测试族（白名单无计数行）；gate 27→28 随 T10（白名单命中 3 行同步）。
- 设计裁定登记（执行侧按 spec 文本落地，交审计定性）：随任务追加。
