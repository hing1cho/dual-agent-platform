# Design — A M4-1 技术设计

> 依赖白名单：**零新增第三方依赖**（stdlib+Decimal；fastapi/pytest 既有）。零网络出站；零模型调用（CPQ 全链路确定性代码+成本引擎，铁律 9 不涉——引擎即数字来源，PRD §9"报价数字必须来自成本引擎"结构性满足）。
> 单服务双域延续：新逻辑落 apps/factory（/factory/api 前缀），不新建端口；judge_lite/判定铁律/场景包零触碰（judge_lite.py 对 a-m3-signoff 零 diff+machining pack 零 diff 为每任务 grep 守恒判据）。
> 底座 v1.1.0→**v1.2.0**（加法演进）：base/tenants/rbac.py 两行加 action+base/billing/meter.py 事件白名单加值+__version__ bump；B 三角色行零 diff+B 消费面零 diff；两侧消费者契约测试 PASS（变更单③授权）。

## 1. 文件布局（新 6+改 3）

- 新：`apps/factory/ratecard.py`（费率卡 DDL+publish+latest_published）、`apps/factory/costing.py`（五层引擎+快估档位，纯函数）、`apps/factory/quotes.py`（报价/询盘/outcome DDL+状态机 reducer+签名/验签+审批绑定校验）、`apps/factory/recompute.py`（A 侧重算器）、`apps/factory/routers/cpq.py`（CPQ 端点；factory.py 302 行近 files_over_400 约束→新文件）、`scripts/gen_factory_cpq_data.py`（生成器，内嵌独立真值算式）+`scripts/accept_a4_cpq.py`（验收）。
- 改：`apps/factory/routers/factory.py`（chat 计量段+widget 文案）、`scripts/eval_factory_metrics.py`（步序双常量）、`base/{__init__,tenants/rbac,billing/meter}.py`（v1.2.0）。
- 测试：tests/factory/{test_factory_ratecard,test_factory_costing,test_factory_quotes,test_factory_cpq_api,test_factory_metering}.py 新族+既有族严格化同步（proposal 影响面清单）。

## 2. DDL（factory_demo.db，seed.py FACTORY_SCHEMA 增补，apps/factory 自持）

```sql
CREATE TABLE IF NOT EXISTS factory_rate_cards(
  version TEXT PRIMARY KEY, tenant_id TEXT, status TEXT, params TEXT,
  published_at TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_inquiries(
  id TEXT PRIMARY KEY, tenant_id TEXT, part_no TEXT, qty INTEGER,
  requirements TEXT, status TEXT, created_by TEXT, created_at TEXT,
  synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_quotes(
  id TEXT PRIMARY KEY, tenant_id TEXT, inquiry_id TEXT, part_no TEXT,
  qty INTEGER, status TEXT, rate_card_version TEXT, total_cents INTEGER,
  created_by TEXT, created_at TEXT, issued_by TEXT, issued_at TEXT,
  signature TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_quote_layers(
  quote_id TEXT, tenant_id TEXT, layer TEXT, name TEXT,
  amount_cents INTEGER, inputs TEXT, refs TEXT, synthetic INTEGER,
  PRIMARY KEY(quote_id, layer));
CREATE TABLE IF NOT EXISTS factory_quote_outcomes(
  quote_id TEXT PRIMARY KEY, tenant_id TEXT, won INTEGER, reason TEXT,
  actual_minutes INTEGER, actual_yield TEXT, recorded_by TEXT,
  recorded_at TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_parts(
  tenant_id TEXT, part_no TEXT, name TEXT, blank_l_mm TEXT, blank_w_mm TEXT,
  blank_h_mm TEXT, material_grade TEXT, drawing_no TEXT, synthetic INTEGER,
  PRIMARY KEY(tenant_id, part_no));
CREATE TABLE IF NOT EXISTS factory_processes(
  tenant_id TEXT, part_no TEXT, seq INTEGER, name TEXT, equipment_id TEXT,
  minutes_per_piece TEXT, outsourced INTEGER, synthetic INTEGER,
  PRIMARY KEY(tenant_id, part_no, seq));
CREATE TABLE IF NOT EXISTS factory_equipment(
  tenant_id TEXT, equipment_id TEXT, name TEXT, rate_cents_per_hour INTEGER,
  synthetic INTEGER, PRIMARY KEY(tenant_id, equipment_id));
CREATE TABLE IF NOT EXISTS factory_materials(
  tenant_id TEXT, grade TEXT, unit_price_cents_per_kg INTEGER,
  density_g_cm3 TEXT, synthetic INTEGER, PRIMARY KEY(tenant_id, grade));
```

尺寸/密度/工时存 TEXT（Decimal 字面量透传，浮点不入库——契约 §4 整数分纪律延伸）；fees=分每小时/分每 kg 整数列。ensure 幂等随 replenish 同款 `ensure_*_schema`；**表集合断言严格化**（test_factory_rbac/test_factory_import 精确集合+新表族，T01 预授权只增不减）。

## 3. 五层成本公式（specs.md S3 冻结口径的实现要点）

- `Decimal` 精确算术：费率参数 JSON 字面量→`Decimal(str(v))`；尺寸/密度/工时列 TEXT→Decimal；`cents(x)=x.quantize(Decimal("1"), rounding=ROUND_HALF_UP)` 单点舍入函数（costing.py 头部唯一舍入点；展示层转元=契约 §4 现行规则不在此列）。
- 常量集中：公式结构系数无常量（全部来自费率卡 params）——**引擎零硬编码费率**（参数改值=费率卡对象操作，非代码变更）；档位边界（5000g/3 道/磨削/外协判据）与季节月份集 {11,12} 为 specs.md S4 冻结常量，costing.py 头部单处（变更走变更单）。
- 输入校验 fail closed：qty≤0/良率≤0/缺设备或材料/负尺寸→ValueError（端点映射 422）。
- 快估=同公式默认参数直算（part 本体路线+费率卡 latest_published）×快估系数→`quick_estimate(part, ...)`；档位函数 `quick_tier(part, route) -> "small_easy|large_easy|small_hard|large_hard"`，难档两个值→None（调用方 refused）。

## 4. 状态机与签名（quotes.py）

- reducer：`transition_quote(state, event) -> str`，STATES=("draft","issued")；TRANSITIONS={None:{"create":"draft"}, "draft":{"issue":"issued"}}；其余 IllegalTransition（穷举测试）。apply_event 落库（issue 写 issued_by/issued_at=注入 now）。
- 审批分离：`issue_quote(db, quote_id, approver, now)`——读 created_by；`authorize(approver,"quote:approve")` 失败或 created_by==principal_id 或 created_by 空→ApprovalError（端点映射 403 E_FORBIDDEN+denied 1 行；approval.py 双重防线同构独立实现：端点 require_auth("quote:approve") 先拦+模块再校验）。
- 签名：`quote_signature(quote_row, layers) = sha256(json.dumps([id, rate_card_version, total_cents, [(layer,amount_cents)...]], sort_keys=True).encode()).hexdigest()`（stdlib hashlib，Demo 防篡改指纹）；`verify_quote(...)` 三态 valid/signature_mismatch/rate_card_superseded/not_issued（specs.md S7 逐字）。
- outcome：`record_outcome(...)` UPSERT（quote_id PRIMARY KEY 覆盖更新）。

## 5. 端点与审计（routers/cpq.py；deps 复用）

| 端点 | 动作 | 审计 |
|---|---|---|
| GET /api/rate-cards | dashboard:view | 零额外行（读） |
| POST /api/rate-cards/{v}/publish | knowledge:manage | cpq_event(rate_card_published) 1 行 |
| POST /api/inquiries | quote:write | 零额外行（询盘行自身=trail；B workflow DB-only 先例） |
| POST /api/inquiries/{id}/quick-estimate | quote:write | 零行（纯计算；难档 refused 如实） |
| POST /api/quotes | quote:write | cpq_event(quote_created) 1 行 |
| GET /api/quotes/{id} /explanation /explanation/page /verify | dashboard:view | 零额外行（读） |
| POST /api/quotes/{id}/issue | quote:approve | cpq_event(quote_issued)+metered(quote_issued) 恰 2 行 |
| POST /api/quotes/{id}/outcome | quote:write | cpq_event(outcome_recorded) 1 行 |

- cpq_event 行：`log_step(request_id, tenant_id, None, "cpq_event", detail, path=AUDIT_PATH)`——session_id=null（retested 先例）；**不写 trace**；verify_traces 取证纪律=runner 清场后执行（0013 课三，写进 accept/审计指令取证序列）。
- metered 行（issue）：`record_event(db, request_id, None, "quote_issued", now)`（meter.ensure_schema 幂等迁移对 factory 租户库补 billing_id 列+防刷索引——白嫖）+`log_step(...,"metered",{"event_type":"quote_issued"})`。
- 错误映射=A M1 包络同构：跨租户/不存在=404 E_CROSS_TENANT 逐字节一致；校验失败=422 E_VALIDATION；绑定失败=403 E_FORBIDDEN+denied。
- 快估响应：`{"quick_estimate": <cents>, "quick_estimate_cents_label":"快估参考价，非正式报价，不进签发", "tier": ..., "synthetic": true}`；难档 `{"refused": true, "reason": "difficult_tier_quick_track_disabled", "synthetic": true}`。

## 6. F-08 计量接线（routers/factory.py chat 段+meter.py+recompute.py）

- chat 编排层：`status=="resolved"` 时 responded 段替换为 metered 段（record_event(resolution)+metered 行+metered 主 span；响应 billable=true）；escalated/unresolved/denied 路径逐位不变；RAG 答出路径 retrieved 行后接 metered（4 行收尾 metered）。
- meter.py：`BILLABLE_EVENT_TYPES = ("resolution", "quote_issued")`；`record_event` 守卫改 `if event_type not in BILLABLE_EVENT_TYPES: return`；**BILLABLE_EVENT_TYPE="resolution" 单值常量保留**（closure.py/B recompute import 零 diff）。
- apps/factory/recompute.py：`recompute_by_type(audit_path, tenant_id) -> dict`（metered 行按 event_type 分组计数；零宿主域 import）；对拍测试=同一 **A 形态 audit fixture（每 judged resolved 恰 1 行 metered，无影子/24h 形态——B 特有形态不在对拍域）** 上 resolution 数==apps.service.recompute.recompute 数（同构证明，judge_lite 先例；B 侧 billable_count 的 24h 认账窗语义属 FR-B09，A 侧不做）；accept 检查⑧=两 event_type 计数==billable_events 表 GROUP BY event_type 计数，误差 0。
- 断言严格化同步：proposal 影响面 A 组逐处（含 test_zero_metering_invariant 语义反转=resolved 恰 1 metered+非 resolved 恒无——**方向性=加严**，变更单②授权；每处 commit 注明授权链）。

## 7. 生成器（gen_factory_cpq_data.py；A M2/T03 先例形态）

- seed=20261120；输出 `data/factory/cpq/`（本体 JSON+历史报价+询盘+manifest）+ seed.py 接线入库（FACTORY_SCHEMA 增补+CPQ 种子装载，T01 预授权）；两次 diff=0 测试。
- **独立真值算式**：生成器内嵌五层算式的独立实现（直写算术，不 import costing.py）计算 40 条历史报价逐层金额存储——引擎重算 vs 存储真值=双实现对拍（judge_lite 先例；D-T06-1"同源恒真假绿"教训预防）；手算 fixture 三组为第三重独立验证。
- 数量边界对账（0013 课一）：40 历史报价/20 询盘逐 ID 点数断言进生成器自检（不凭类别直觉）；本体行数/费率卡 2 行 manifest 声明。
- 应拒单=part_no 不在本体（如 TK-2026-9999 形态）；难档单=含磨削或外协或工序>3 的零件询盘。

## 8. gate 28 入列

- `scripts/accept_a4_cpq.py`（EXPECTED_CHECKS=9，_accept_lib 复用）：①种子在位（费率卡 v1.0 逐字 10 参数+v1.1 draft 利润 0.26+本体行数 manifest 对账）②历史报价 40 逐层引擎重算误差 0（+手算 fixture 单测已护）③快估四档两向亲测（易档值+标注；难档 refused 不给假数）④端到端（询盘→草稿逐层+费率卡版本→issue→issued+签名+metered(quote_issued) 1 行）⑤签发红线（自批 403+denied 1 行；draft verify=not_issued；approver issue 后 verify=valid）⑥bump 失效+回流验收题（outcome→publish v1.1→旧签名 rate_card_superseded 可复现）⑦解释页逐层下钻字段在场+HTML 合成标注 ⑧计量接线（chat resolved=metered(resolution)/escalated+unresolved 恒无 metered+双 event_type 对账误差 0）⑨RBAC 组合（quote:write/approve 四向 403 矩阵）+B 三角色矩阵零 diff+judge_lite/pack 零 diff grep。
- gate.sh 追加 run 28（只增不减）；G1 清单第 28 行；check_doc_numbers 真值⑤=28（demo 白名单 gate 总数行同步：CONSTRAINTS/README/IMPLEMENTATION_STATUS/AGENTS 副本/路线图/阈值表——行含 gate+总数声明词处逐行核对）；工作区权威源副本随签收回同步（CONSTRAINTS 工作区 25→28 漂移补齐）。
- 取证顺序（0013 课三）：accept_a4_cpq 内 verify_traces 不跑；gate 序 accept_observability 步骤 0 reset_state 隔离；T11 终态 verify_traces 置于 run_eval_factory 清场重放之后。

## 9. 测试策略与任务序列

- TDD 全口径任务红绿留证；状态机/签名/引擎/快估=纯函数可重放；测试金字塔照契约 §8；红转绿后全量回归再 commit（0005 规则）。
- T00 同步+前置+影响面 grep 复核落 EXECUTION-NOTES → T01 费率卡+本体 DDL+种子（TDD）→ T02 五层成本引擎（TDD）→ T03 快估四档（TDD）→ T04 CPQ 生成器（TDD）→ T05 报价对象+状态机+签名（TDD）→ T06 base v1.2.0（RBAC+meter 白名单+bump+两测契约）（TDD）→ T07 CPQ 端点+审计行+解释页（TDD）→ T08 chat 计量接线+断言族严格化同步（TDD）→ T09 runner 步序分支 sync（TDD）→ T10 gate 28+accept_a4_cpq+文本同步+契约 §6 demo 副本登记 → T11 终态回归 ×2+RETURN+停止交审计。
- 派发参数：零模型调用（无 key）；端口 8000；零新增第三方依赖；seed=20261120；前置=本 spec 用户批准+CHANGE-PLAN-A4-CPQ-v1 批准（**proposed 待批**）。
