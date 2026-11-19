# CHANGE-PLAN-A4-CPQ-v1 — A M4-1 随批：gate 28 + D-A2 解除授权 + base v1.2.0 + 契约 §6 第 11 例

> 状态：**proposed（待用户批准——2026-11-20 拍板"先看正文再批"；批准前不得派发执行）**｜ 日期：2026-11-20 ｜ 提案：计划会话（A M4-1 spec 起草）
> 授权依据：路线图 A-S4 行+预研拆两批拍板 §6（A M4-1=A-S4 CPQ+F-08 计量接线[D-A2 解除]，断言影响面集中处置）+A M1 D-A2 登记（"A M4 接 F-08 收口"）+A M1 RBAC approver 行预留（"报价审批动作 A M4 接入时定名"）+底座 §3 加法演进纪律+CONSTRAINTS §3/E8（检查变更须用户批准）+0013 课二（可观察行为变更的断言影响面进 spec+预授权）+gate 扩展先例（A M2 gate 26/A M3 gate 27）。

## 变更内容

1. **gate 27→28**：`scripts/accept_a4_cpq.py` 入列（EXPECTED_CHECKS=9，检查清单=A M4-1 design §8）；gate.sh 追加 run 28（只增不减）；G1 用例清单补第 28 行；check_doc_numbers 真值⑤=28；demo 白名单 gate 总数行同步（CONSTRAINTS/README/IMPLEMENTATION_STATUS/AGENTS 副本/切片路线图/阈值基线表——行含 gate+总数声明词处逐行核对）。
2. **D-A2 解除授权（方案 B，用户 2026-11-20 拍板）**：A chat resolved（pack 答出/RAG 答出）→metered（event_type="resolution"）+报价签发动作→metered（event_type="quote_issued"）——A M1 零计量裁定解除；**零计量断言族严格化同步预授权**（proposal 影响面 A 组逐文件，方向性=只增不减/对齐新契约形状，无一条放宽），其中 `test_zero_metering_invariant_all_factory_requests` 语义反转=**检查加严**（resolved 恰 1 行 metered+escalated/unresolved/denied 恒无 metered）；审计行数算术变更=resolved 路径末步 responded→metered（行数不变）+签发操作恰 2 行（cpq_event+metered）。
3. **base v1.1.0→v1.2.0（加法演进）**：①RBAC 加行——approver 行+`quote:approve`（A M1 预留位兑现）、knowledge_engineer 行+`quote:write`（**B 三角色行零 diff**）；②base/billing/meter.py 事件类型白名单 `BILLABLE_EVENT_TYPES=("resolution","quote_issued")`（BILLABLE_EVENT_TYPE 单值常量保留，B 消费面零 diff）；③__version__ bump+test_base_version 同步+两侧消费者契约测试 PASS+全量回归。
4. **契约 §6 第 11 例登记（cpq_event）**——批准后由计划会话回写工作区《横切技术契约》§6，执行 T00 同步 demo 副本，登记文本逐字如下：
   **`cpq_event`** → `{"event": "<quote_created|quote_issued|rate_card_published|outcome_recorded>", "quote_id": <Q-…|null>, "rate_card_version": <v…|null>, "from": <…|null>, "to": <…|null>}`（第 11 例，A M4-1 新增，specs/a-m4-1-cpq specs.md S9 cpq_event 条/design §5 逐字升格，A M4-1 批次起生效：报价域状态变更操作行，每操作恰 1 行，session_id=null 同 retested 先例、不计入 chat 请求链路不变式、不写 trace——verify_traces 取证纪律=runner 清场后执行；metered 行 detail.event_type 值域加值 quote_issued=加法演进，metered 形状零改动）。
5. **阈值基线表 #13 行补注记**（无新增阈值行——本片全部判据=精确算术/红线类，非统计阈值）：#13 计费误差（F-08）行依据列补「A M4-1 计量接线 A 侧对账：metered 行数==billable_events 行数按 event_type（resolution+quote_issued）误差 0（accept_a4_cpq 检查⑧实测，Demo 口径）」——#13 provisional 语义不变，只补 A 侧实测出处。
6. **check_network 白名单登记**（0007 课二"会撞检查的新文件"预授权）：新增 scripts/{gen_factory_cpq_data,accept_a4_cpq}.py 含 socket/urllib 样板（_accept_lib 同族先例）→check_network 白名单+2、扫描语义零改动、一行可回滚、RETURN 申报。

## 语义与影响

- gate 扩展=检查只增不减（CONSTRAINTS §3 红线不触）；既有 27 项断言零改动（ runner/指标/observability 等被断言方行为变更处的**严格化同步**属第 2 条预授权范围，非削弱）。
- D-A2 解除=A M1 设计裁定的按期收口（A M1 SIGNOFF/AUDIT 早已登记"A M4 收口 F-08"），非口径翻改；escalated/unresolved 不计量=F-08 判定联动逐字；签发计量=方案 B（F-08"办结/签发等"事件例+PRD-A §10 签发抽阶梯价的计量层承载；Demo 只计量不收费不变）。
- base v1.2.0=加法演进（底座 §3：新增字段/值域自动跟随类）；breaking change 零（无改/删既有字段语义、判定顺序、验收口径）。
- quote 操作审计行不写 trace=retested 先例口径；verify_traces 取证序列纪律（0013 课三）随第 1 条进 accept/审计指令。

## 回归义务（批准后强制）

gate 28 ALL PASS ×2+全量 pytest+run_eval_factory 60/60 ×2（步序分支后）+run_eval 60/60 ×2（B 零回归）+两侧消费者契约测试+check_doc_numbers 真值⑤=28 联动 PASS 亲测+反向红亲测（meter 白名单临时剔除 quote_issued→对账红→还原 hash 复位）——随 A M4-1 T10/T11 提供证据。

## 回写义务

- demo 副本（契约 §6/G1 清单/gate 总数行/阈值表 #13）随 T00/T10；**工作区权威源**（横切技术契约 §6 第 11 例/工作区白名单 gate 计数行——含 CONSTRAINTS 工作区副本 25→28 漂移补齐/阈值表 #13 注记）由计划会话在本单批准+签收时按 0006 单向同步纪律回写（先权威源后整份覆盖副本）。

## stop_conditions

①执行期发现需削弱既有 27 项任一断言才能过 → 停机（本单只授权新增+严格化同步，无一条放宽）；②runner 严格化后与 A-EVAL60 期望对不上 → 停机对账，不得改期望迁就；③base v1.2.0 消费者契约测试红 → 停机（加法演进承诺被破坏=疑似 breaking，须回计划会话）；④cpq_event/metered 审计形状与第 4 条登记文本不一致 → 停机对齐，不得自行改形状。
