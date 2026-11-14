# Design — B M1 切片 3 技术设计

> 执行者按本文件落地，不得自行变更契约；发现设计问题→停下报告（tasks.md 停止条件）。
> 依赖白名单：**零新增第三方依赖**（全标准库 + 既有 fastapi/uvicorn/pytest）。

## 1. trace 模块（base/audit/trace.py，新增）

```python
class Trace:
    """一次请求的 trace 构建器；flush 时写恰好 1 行 JSON 到 logs/trace.jsonl。"""
    def __init__(self, path, ts, request_id, tenant_id, session_id, answer_source="rule_stand_in")
    def span(self, step, name, detail, status="ok")      # 顺序追加
    def flush(self)                                       # json.dumps 一行，append-only
```

- 行形状/span 形状/子 span 规则/对账不变式：**逐字执行**横切契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02（唯一口径，不在本 design 复制字段清单）。
- ts：ISO8601 本地时间字符串（与审计同口径，契约 §3）。
- 文件：`logs/trace.jsonl`（logs/ 已 gitignore）；append-only，不改写。
- flush 点（恰一次）：①chat 成功路径（末端主 span 写完后）；②401/403/E_CROSS_TENANT 拒绝路径（denied 主 span 写完即 flush）。422/E_TENANT_UNKNOWN 不建 Trace。

## 2. judge 判定依据暴露（加字段，不改逻辑）

- `apps/service/judge.py` 的 `judge()` 返回值**增加一个字段** `hits: [{layer, hit, keyword, intent}]`（layer ∈ escalation|block|intent|fallback）：
  - 只记录**实际被评估**的层：命中层 `hit=true`（keyword=命中的词；intent 层记意图名），被评估未命中 `hit=false`（keyword/intent=null），命中即停、后续层**不产生**记录（四级顺序在 hits 序列中可见）。
  - fallback 层：未命中任何意图时 `{"layer":"fallback","hit":true,...}`（fallback 是终态层，hit=true 表示走到 fallback）。
- **判定逻辑零改动**：四级顺序、答案渲染、`status/intent` 语义逐字保持；既有 test_judge 断言不得变更（新增字段属"加字段"，不破坏既有形状）。
- `pack_version`：`f"{pack['scenario']}@{hashlib.sha256(pack_file_bytes).hexdigest()[:8]}"`，由 main.py 计算，放入 judged 主 span detail。

## 3. main.py 埋点集成（装配层改动，业务逻辑不动）

- chat 成功路径 span 顺序：`received`（detail `{"text_len":N}`）→ judge 子 spans（由 result["hits"] 逐条映射，step="judged"）→ gateway 子 span（name="gateway:stand_in"，detail 按 C02：mode="rule_stand_in"、model=null、degraded=false、degrade_reason=null、usage 两键 null、cost_cents=null）→ `judged` 主 span（detail `{"status","intent","pack_version"}`）→ 末端主 span（metered/responded，detail 同审计）。
- denied 路径：`require_auth` 内（401/403）与 chat 内跨租户拒绝（E_CROSS_TENANT）各在建 Trace 后写 denied 主 span 并 flush；`_log_denied` 旁并列调用，**审计语义零改动**（401 时 tenant_id=null 同步进 trace 行级）。
- 响应体形状零改动（`mode` 字段仍恒 "rule_stand_in"——B-S4 才由网关接管）。
- **审计 3 行不变式与 422/404 不写审计规则零改动**；`base/audit/log.py` 不改。

## 4. trace 查询端点（main.py 新增）

- `GET /api/trace/{request_id}`，`Depends(require_auth("dashboard:view"))`：
  - 在 logs/trace.jsonl 线性查找该 request_id（Demo 尺度可接受；文件索引不做）。
  - 属本租户 → 200 返回该行 JSON（原样，含 spans）。
  - 不存在或属他租户 → 404 `E_CROSS_TENANT`，两响应体**逐字节一致** + 1 行 denied 审计（复用 `_log_denied`）。
  - service account（无 dashboard:view）→ 403（既有矩阵，不加行不改行）。
- 端点白名单/矩阵变更：无（dashboard:view 已在切片 2 矩阵；viewer 可查本租户 trace 是矩阵的自然结果，specs.md S6 已写明）。

## 5. verify_traces.py（scripts/，仅标准库）

- 输入：`logs/audit.jsonl` + `logs/trace.jsonl`（可用 `--audit`/`--trace` 参数指向副本，供篡改反向验证）。
- 校验（逐 request_id，任一违例输出 `FAIL <request_id> <原因>` 并以非 0 退出）：
  1. 两侧 request_id 集合相等（多/少/重复行均报）；
  2. 主 span 投影 step 序列 == 审计 step 序列（C02 对账不变式）；
  3. trace 行级字段齐全（C02 形状：ts/request_id/tenant_id/session_id/answer_source/spans）；
  4. spans 顺序规则（received 首、末端恰其一、子 span 宿主 step 正确）。
- 不 import 仓库业务模块（同 G3 verify_export 精神）；json 解析失败=红。

## 6. accept_observability.py（scripts/，EXPECTED_CHECKS=8）

- 执行规则沿用 accept_skeleton §9：步骤 0 重建种子+清空 logs/（audit 与 trace 一并清空）；自起自停；端口占用报错；try/finally；仅标准库；连跑两次一致（不比 request_id/ts）。
- 检查项：
  1. resolved 成功路径：恰 1 行 trace；主 span 投影=审计序列（received→judged→metered）；
  2. block 命中对抗用例（"我要退这个已拆封的商品"）：escalated；trace 含 judge:block 子 span `hit=true` 且 keyword 为命中词；judged 主 span intent=null、含 pack_version；
  3. 422 与 E_TENANT_UNKNOWN 路径：审计 0 行且 trace 0 行；
  4. 无 token /api/chat：401 + denied 审计 1 行 + denied trace 1 行（单主 span）；
  5. trace 端点：admin_1 查本租户 request_id→200 全 spans；查 tenant2 的→404 与"不存在"逐字节一致；svc_after_sales_1→403；
  6. `python3 scripts/verify_traces.py` 全绿（exit 0）；
  7. 篡改反向：复制 trace.jsonl 为副本→删 1 行→`verify_traces --trace 副本` 红（exit 非 0）；
  8. 成本归因骨架：每成功行含 `answer_source="rule_stand_in"` 与 gateway span（usage 两键 null、cost_cents=null）。
- 逐项打印 `PASS/FAIL 检查N 描述`；全过 exit 0。

## 7. gate.sh 扩展（授权任务，C03）

- 新增用例 16：`run "16" "observability acceptance" python3 scripts/accept_observability.py`。
- 既有用例 1–15 语义零改动；`scripts/control_plane_manifest.txt` 追加 `base/audit/trace.py` 并重算；`scripts/protected_baseline.txt` 重算本切片改动文件。
- 两处更新仅限 tasks T08 一个任务内 commit（授权更新≠削弱检查）。

## 8. 测试策略

- 口径层 TDD：`tests/test_trace.py`（Trace 构建器：span 顺序/子 span 规则/flush 单行/answer_source；judge hits：四级对抗用例各一——escalation 命中停、block 命中 keyword 正确、intent 命中、fallback；judge 既有断言零变更）**先红后绿**。
- `tests/test_trace_api.py`（server 级，tests/helpers.py，禁 TestClient）：S1/S4/S5/S6 全路径（成功 1 行+投影相等、denied 双写、422 双不写、端点鉴权/跨租户/逐字节一致）。
- 既有测试零变更（test_judge/test_meter/test_audit/test_middleware/pen_test_tenant 只增不减）。
- run_eval.py 不动（重放不受影响，trace 埋点被动生效）。

## 9. 桩替换路线（诚实矩阵用）

| 项 | 本切片 | 真实化于 |
|---|---|---|
| 请求号全链路串联（audit 3 行不变式）→ trace span 串联 | ✓ 本切片 | 生产可换 Langfuse（C01 生产参考） |
| 判定依据回溯（规则步骤+场景包版本） | ✓ 本切片 | 检索片段回溯=F-03（B M2/B-S5）；模型调用回溯=B-S4 |
| 成本归因骨架字段 | ✓ 本切片（null 占位） | B-S4 填实（F-02 tag 口径） |
| 审计包导出/复算 | G3 已交付 | —（本切片仅兼容） |
| 哈希链 | 未做（Demo 口径=append-only+对账） | 生产设计 |
| 告警 | 未做 | 生产设计（Demo 不实现） |
