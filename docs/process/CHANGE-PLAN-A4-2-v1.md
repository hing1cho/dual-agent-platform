# CHANGE-PLAN-A4-2-v1 — A M4-2 随批：base v1.3.0 + gate 29 + 契约第 12 例 + 阈值 #20

> 状态：**已批准（2026-11-21 用户拍板：决策点 1=base v1.3 RBAC 加行/决策点 3=本变更单批准；决策点 2=团队角色轨复议中[用户报 key 在位]，角色轨落定后一并生效）**｜ 日期：2026-11-20 ｜ 提案：计划会话（A M4-2 spec 起草）
> 授权依据：底座 §3 加法演进纪律（A M4-1 v1.2.0 先例）+CONSTRAINTS §3/E8（检查变更须用户批准）+契约 §6（新增 step 须登记形状）+阈值表维护纪律（新实测走变更单）+gate 扩展先例（26→27→28）。

## 变更内容

1. **base v1.2.0→v1.3.0**（RBAC 加行）：`base/tenants/rbac.py` A 角色集合加 `workorder:manage`（knowledge_engineer+admin；approver/svc 不持；**B 三角色行零 diff**）；`base/__init__.py` bump；tests/contract 同步；底座冻结记录追加 v1.3 条目。加法演进=只加动作枚举，无新表无语义变更。
2. **gate 28→29**：`scripts/accept_a4_2.py` 入列（EXPECTED_CHECKS=9，检查清单=design §5/specs S7）；gate.sh 追加 run 29（只增不减）；G1 清单 29 行；check_doc_numbers 真值=29；**计数行四处同步**（CONSTRAINTS/G1 清单/README/AGENTS 文档地图——A M4-1 签收批漏改 AGENTS 教训固化进 checklist）。
3. **契约 §6 第 12 例**：`team_handover` → `{"run_id", "from_role", "to_role", "stage", "quote_id"|null}`（A M4-2 新增，specs.md S4/design §3 逐字升格：报价小组角色交接操作行，每交接恰 1 行，session_id=null 同 retested/cpq_event 先例、不计入 chat 请求链路不变式、写 trace 子 span team:<role>）。
4. **阈值基线表 #20 新行**「A ROI 指标（FR-A08）」：报价端到端时效中位（未签发截尾）/签发率/报价采纳率/拒答率（runtime 口径，与 #19 评测口径并记不互算）——依据列=本批 accept 对账实测（带 n），知识命中率=挂起不出数（待 G-A60 标注）；状态 provisional；终值复冻=G-A60 标注后。#19/#13 行不动。
5. **团队 model 轨接线**（2026-11-21 决策点 2 升格双轨，用户拍板；key 在位=钥匙串 exists 探针核实）：解析员/合规审查员经 base gateway（F-02 全套复用；role prompt 版本库化 apps/factory/roles/）；**核算员恒确定性**（F-05 红线：金额永不经过模型）；model 输出经规则校验器才入库、不触碰金额/签发；**阈值 #21 新行**「团队 model 轨角色质量」provisional（解析特征校验通过率/合规说明一致性，带 n；余额预检 402/无 key=挂起登记降级 rule 不阻塞主批——M4F1 D1 先例）；key 注入=Keychain 取用命令（AGENTS 命令节，CHANGE-PLAN-KEYCHAIN-KEY-v1）。#19/#13 行不动。

## 语义与影响

- B 侧零影响：workorder:manage 不入 B 角色集合；B run_eval/accept 零回归义务。
- model 轨=F-02 既有机制复用（apps 层不直连 LiteLLM）；降级留痕不静默；「非模型判定」标注在 rule 轨延续（铁律 9 双口径分列）。
- gate 扩展=检查只增不减；team_handover 为独立链路审计行（不入 chat 4 行/3 行不变式）。
- 知识命中率挂起=机制就绪不出数（#8 先例），看板如实标注不填估计值。

## 回归义务（批准后强制）

两侧消费者契约测试全绿+全量 pytest+gate 29 ALL PASS ×2+run_eval（B）60/60 ×2——随 A M4-2 T01/T09 提供证据；check_doc_numbers 真值 29 亲测（双向：故意错→FAIL/改回→PASS）。

## stop_conditions

①两侧任一契约测试红且修后仍红 → 停机交计划会话；②执行期发现需改/删既有 RBAC 行或 meter 白名单语义 → 停机（本单只授权加行）；③计数行漏改致 check_doc_numbers FAIL 修后仍红 → 停机对账。
