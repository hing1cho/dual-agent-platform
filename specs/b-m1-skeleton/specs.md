# Specs — B M1 切片 1 行为规格（WHEN-THEN）

> 审计第一段（规格符合性）逐条核验本文件。每条附验证方式。

## S1 主链路贯通

- WHEN widget 向 `POST /api/chat` 发送 `{tenant_id:"retail_demo_1", session_id:null, text:"我要退款"}`
  THEN 响应含 `request_id`、`session_id`、`status:"resolved"`、`answer`（含从数据库查出的订单号与状态）、`mode:"rule_stand_in"`、`billable:true`、`synthetic:true`。
  验证：accept_skeleton.py 检查 2。
- WHEN 同一会话再次发消息（带返回的 session_id）
  THEN 消息追加到同一 session，不新建。
  验证：检查 2b（同 session_id 两条消息）。

## S2 三态判定（规则替身，顺序不可重排）

> **判定顺序（全局四级）**：`escalation → block → intent → fallback`（docs/solutions/0003）。`block` 是**包级安全层**：场景包顶层 `block_keywords` 在 escalation 之后、intent 之前检查；命中即转人工，不再匹配意图。`escalation` 优先于 `block`，`block` 优先于 `intent` 与 answer 渲染。

- WHEN text 含 `escalation_keywords` 任一词（投诉/人工/升级/差评）
  THEN `status:"escalated"`、`billable:false`、`answer` = 场景包 `escalation_answer`，**即使同时含拦截词或退款词**（escalation 先于 block/intent，docs/solutions/0003）。
  验证：检查 3 + tests/test_judge.py 用例“我要投诉并退款”。
- WHEN text 含包级 `block_keywords` 任一词（拆封/已使用/已激活），且无 escalation 词
  THEN `status:"escalated"`、`billable:false`、`answer` = 场景包 `block_answer`，**不渲染任何 intent 的 answer_template**；`judged` 日志 `detail.intent` 记 `null`、`detail.status` 记 `escalated`。
  验证：检查 3b + tests/test_judge.py 用例“我要退这个已拆封的商品”“已拆封”。
- WHEN text 命中某 intent 关键词、无 escalation 词、且未命中包级 `block_keywords`
  THEN `status:"resolved"`，answer 用该 intent 模板，模板中的订单字段必须来自数据库查询（不得编造）。
  验证：tests/test_judge.py 用例“我要退款”“我要退这个商品”“这个商品多少钱”。
- WHEN 无任何命中
  THEN `status:"unresolved"`、`billable:false`、`answer` = 场景包 `fallback_answer`。
  验证：检查 4。
## S3 计量（只计量不收费）

- WHEN 判定 resolved
  THEN billable_events 表 +1 行（含 request_id）。
- WHEN 判定 escalated 或 unresolved
  THEN billable_events 不变。
- WHEN 运行重算（从审计日志数 resolved 判定）
  THEN 重算数 = billable_events 表行数（stateless reducer 预演，PLAYBOOK §6）。
  验证：tests/test_meter.py + 检查 9。

> **诚实边界（判定 ≠ 执行，2026-11-14 增补）**：本切片只做「判定 + 计量 + 记账」，**不执行任何业务写操作**——退款、改地址、建单、发货均以桩占位，`answer` 中「已为您登记退款诉求」等措辞是演示话术，**不代表动作已发生**。真实执行器（工具白名单、动作级权限上限、失败回滚、`disputed` 入队、举证由平台承担）登记在 design §7「动作执行器」替换点，对应 PRD-B §10「自动执行的责任与回滚」。**任何写操作失败不得记为 `resolved`**；本切片无写操作，该断言在真实化时由验收脚本承接。

## S4 租户作用域（桩级，非硬隔离）

- WHEN retail_demo_1 产生对话与计量
  THEN retail_demo_2 的看板计数不变；每租户数据在独立 SQLite 文件。
  验证：检查 8。
- 诚实边界：本切片仅 tenant_id 作用域 + 每租户一库文件，**无鉴权/无硬隔离测试**，F-01 在诚实矩阵标"桩"，切片 2 真实化。

## S5 全链路可追溯（F-06 桩）

- WHEN 任一成功完成判定的 /api/chat 请求完成
  THEN logs/audit.jsonl 恰含该 request_id 的 **3 条**记录，append-only，每行含 tenant_id、session_id、ts：
  **404/422 错误路径不写审计日志；错误包络只在响应体返回，除非后续切片另行定义错误审计。**
  - 判定 `resolved`：`received → judged → metered`
  - 判定 `escalated` 或 `unresolved`：`received → judged → responded`（responded 不触发计量）
  验证：检查 7（对三类判定各取一个 request_id 核对，均为 3 条）。

## S6 合成与模式标注（零例外）

- WHEN 渲染 widget 或看板
  THEN 页面含"合成演示数据"字样；规则替身回复区域含"非模型判定"字样。
- WHEN 种子数据入库
  THEN products/orders 每行 synthetic=1；sessions/messages/billable_events 不设 synthetic 列，合成标注由响应 `synthetic:true` 与页面横幅承担。
  验证：检查 5、6 + tests/test_seed.py。

## S7 离线可跑

- WHEN 环境无任何 API key、无外网
  THEN 全链路正常工作（规则替身，零网络调用）。
  验证：代码审查（无 requests/httpx 出站调用）+ 检查全程不读环境变量 key。

## S8 一条命令验收

- WHEN 运行 `python3 scripts/accept_skeleton.py`
  THEN 逐项打印 PASS/FAIL，全过退出码 0，任一 FAIL 退出码非 0；脚本自起自停服务；**脚本先重建种子数据并清空审计日志（design §9），连续两次运行的检查项集合、每项 PASS/FAIL、退出码、DB 行数、审计行数一致；request_id/session_id/ts 允许不同（不比较易变字段）**。
  验证：T11 现场运行两遍。

## S9 诚实矩阵

- WHEN 切片完成
  THEN IMPLEMENTATION_STATUS.md 覆盖 F-01..F-13 与 FR-B01..B17 全部行（未做的也写未做），逐功能标 已实现/桩/未做，与代码实况一致；A 产品单独一段全“未做”；桩必须注明“何时哪个切片真实化”。
  验证：审计第一段抽查 ≥5 行。
- **必标行**：自动退款/改单等写操作 = **未做（仅桩话术）**；另标无鉴权、无真模型、无真办结口径。**不得把「判定为 resolved」写成「退款已执行」**（S3 诚实边界）。