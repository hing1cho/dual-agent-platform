# EXECUTION-NOTES — REF1 重构批次执行交接笔记（边执行边维护）

> ⚠️ 合成演示数据 —— 本笔记属 Demo 交付物工作记录，全部数据为合成演示口径。

- T00（2026-11-18）：spec 四件对入 demo（specs/refactor1-batch/ 四件）+交接指令对入（handoffs/交接指令-refactor1-batch.md）；AGENTS 副本阶段段=REF1 执行中；本档案建档。前置核验：m4f1-signoff tag 在 HEAD（d568ff7）✓、git 干净 ✓、端口 8000/8001/8002 lsof 净态 ✓、gate 25 项基线绿（/tmp/ref1_gate_baseline.log，ALL PASS exit 0；真值快照：specs 目录=12、变更单=12、复利笔记=11、test 文件=52、gate=25）。
- **T00 断言影响面 grep 复核清单（0013 课二；`from apps.service.main` 引用族，拆分=T05–T10 逐项等价迁移授权=specs/refactor1-batch tasks 逐任务行+proposal 盘点）**：
  - tests/test_dialogue_safety.py:247,255,259 — main_mod.finalize_answer（×2）。
  - tests/test_chat_refund_wiring.py:25,157,158,185,188,191 — main_mod._tenant_pack / main_mod._chat_refund_wiring。
  - tests/test_escalation_reason.py:29,103–138 — main_mod._judged_audit_detail（×6 调用）。
  - tests/test_output_validation.py:87–88,96,102,106,141–142 — main_mod.finalize_answer + **两个 lint 级文本断言读 main_mod.__file__ 源码**（test_validation_cannot_be_bypassed_lint：validate_numbers(/mask_pii(/finalize_answer 在源；test_main_passes_verification_sources_extra_lint：collect_verification_sources(db)/sources_extra= 在源）——拆分后该段代码迁 routers/chat.py，断言等价迁移=读源位置随代码走（断言文本/语义零改动，无放宽）。
  - scripts/accept_dialogue.py:196,209 — main_mod.finalize_answer；scripts/accept_knowledge.py:291,293,298 — main_mod.finalize_answer（T11 迁 _accept_lib 时一并考虑引用路径）。
  - uvicorn 装配点 `apps.service.main:app`（main 必须保留 app 属性）：tests/helpers.py:33、scripts/run_eval.py:122、scripts/shadow_report.py:196、scripts/accept_{skeleton,tenant,observability,knowledge,scenepack}.py。
  - base→apps 环 2 处（T04 消环对象）：base/gateway/gateway.py:186 `from apps.service.judge import judge`（reply 内懒加载）；base/gateway/stub.py:13 同（stand_in_reply 内懒加载）。
  - protected 影响面：tests/test_rbac.py、tests/test_gateway.py 等全部 tests/*.py 在 protected 基线（73 文件）——T01/T02/T03/T04 改测→哈希变→基线重算（授权=本 spec tasks 逐任务行+proposal 盘点）；accept_*.py 与 apps/service/main.py 不在 protected PATTERNS（accept 在 T11 迁移不改 protected；main.py 在 control_plane_manifest——拆分改哈希+routers/ 新文件登记，F-13 控制面哈希变化=本单授权）。
  - check_network 白名单：T11 新增 scripts/_accept_lib.py（含 socket./urllib 样板）→ 白名单追加（0007 判定式：同类先例 accept 家族 ∧ 只增不减 ∧ 可一行回滚 ∧ RETURN 申报；迁移后 accept_*.py 既有条目保留不删=只增不减）。
  - check_doc_numbers 真值联动：T01/T03 新增 tests/test_labels.py、tests/test_badcase_target.py → test 文件真值 52→54；specs/refactor1-batch 对入 → specs 目录 12→13（白名单活文档现无"测试文件 N 个/spec 包 N 个"计数行=存在才对账不触发；T12 新增计数行须与真值一致）。
- 偏差登记（D-RBAC-1，0007 判定式）：specs/refactor1-batch design §7 与 tasks T01 行写"RBAC 矩阵 4 主体×**9 动作**"，实测动作全集=7 既有（chat:send/dashboard:view/admin:users/knowledge:manage/knowledge:search/admin:approve/shadow:promote）+labels:write=**8**（M4 批次 tasks T09 后基线，grep 全仓 action 字面量点数）。执行按事实集合=8 动作矩阵（labels:write=admin+agent，svc 403/viewer 403），不发明第 9 动作（清单外扩权禁止）；交审计定性（计数笔误形态，0013 课一同族）。

----

**【主会话停机指令 2026-11-18】用户指令变更：项目转"最快出演示 Demo"优先模式——REF1 非演示关键路径，在 T01 TDD 红阶段停机。处置=T01 未提交 WIP（labels.py/test_labels.py/rbac/main 部分实现）入 git stash（"REF1-T01 WIP…"，恢复=pop 后按 spec 继续）；已提交绿色任务 T00 保留。**剩余任务清单（演示后补充批次）：T01 labels 回写/T02 重放判据/T03 badcase 靶子/T04 消环/T05–T10 main 六步拆分/T11 accept_lib/T12 文本同步/T13 终态**。demo 终态=HEAD d593392（T00 绿）+stash 一枚+端口净态。**下一步=A M1 骨架（演示关键路径）**。

**【主会话恢复指令 2026-11-18】用户更新：先把当前任务（REF1）做完，不打断——上一条停机指令作废，stash 已 pop 还原 T01 WIP（红阶段续作），T01–T13 按 tasks.md 继续，手术纪律与授权链不变。演示优先重排（A M1 等）顺延至 REF1 签收后。**

- T01（2026-11-18）：stash pop 续作完成——WIP 核对=labels.py（四枚举/label/labeler 校验+表幂等+注入钟）/test_labels.py 12 测试（表迁移幂等/行形状/source 越界 ValueError 零副作用/占位常量/reopen 自动回写±reason/approve resolution±/直录 RBAC 全组合/source 非法 422 不写审计/跨租户 404 逐字段一致+denied 各 1/request_id 可空）+main.py 三端点接线（reopen/reopen_reason+approve/resolution+POST /api/labels 存在性不泄漏 trace 端点同款）+rbac.py labels:write（admin+agent，svc/viewer 403）+test_rbac 8 动作矩阵穷举（4×8=32 组合+字面矩阵断言同步）。红→绿证据：恢复时 49 passed（labels+rbac）+反向红亲测（扰动 REOPEN_PLACEHOLDER→1 FAIL→还原 rc=0，hash 30cee9ebc5b4 复原）。manifest/protected 随任务重算（manifest 43=42+base/workflow/labels.py；protected 74=73+tests/test_labels.py；授权=tasks T01 行+proposal 盘点）。偏差 D-T01-1：tasks 写 commit `T01a/b` 两拍——续作 WIP 已含绿态实现（红证据为历史流水），为守"每 commit 全量绿"纪律合并为单 commit T01（保绿优先于分拍形状）；D-RBAC-1（spec"9 动作"计数笔误）按事实集合 8 动作执行如前登记。绿证据：全量 pytest 503 passed+check_control_plane/check_protected/check_doc_numbers PASS+datetime grep 四业务目录=0+端口净态。
