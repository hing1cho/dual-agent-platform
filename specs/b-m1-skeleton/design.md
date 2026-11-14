# Design — B M1 切片 1 技术设计

> 执行者按本文件落地，不得自行变更契约；发现设计问题→停下报告（见 tasks.md 停止条件）。

## 1. 仓库与运行环境

- 仓库根：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/`（新建，git init）。
- Python：目标 3.12+，最低 3.10。**版本不足→停下报告，不许自行降级规格。**
- 依赖（本切片全部）：fastapi、uvicorn、pytest（dev）。sqlite3/json/urllib 用标准库。**禁止引入其他依赖**（组件引入是后续切片的事）。安装后 `pip freeze > requirements.lock.txt` 锁版本。
- 服务：`uvicorn apps.service.main:app --host 127.0.0.1 --port 8000`。
- **路径约定**：所有运行时相对路径（data/、logs/、apps/…）一律相对仓库根；服务、脚本、测试必须从仓库根启动。文档中"论证目录"= /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14，"仓库"= 论证目录/demo。
- 零网络出站：本切片不调用任何外部 API。

## 2. 目录结构（搭建计划 §2 的子集，本切片只建用到的）

```
demo/
  AGENTS.md  PLAYBOOK.md  CONSTRAINTS.md  README.md   # 从论证目录复制，AGENTS.md 仅改两处
  LICENSE                                    # MIT，T00 新建（用户 2026-11-14 拍板）
  IMPLEMENTATION_STATUS.md
  docs/                                       # 从论证目录复制全部：plan/ process/ product/ research/ eval/ solutions/
  handoffs/                                   # 复制当前切片一对指令
  specs/b-m1-skeleton/                        # 复制本 spec 包四件
  base/
    __init__.py
    tenants/__init__.py                       # F-01 桩占位（docstring 注明）
    gateway/__init__.py  gateway/stub.py      # F-02 规则替身
    knowledge/__init__.py                     # F-03 未做占位
    eval/__init__.py                          # F-04 未做占位（spike 封存另处）
    security/__init__.py                      # F-05 未做占位
    audit/__init__.py  audit/log.py           # F-06 桩
    workflow/__init__.py                      # F-07 未做占位
    billing/__init__.py  billing/meter.py     # F-08 计量桩
    poc/__init__.py  packs/__init__.py  deploy/__init__.py   # 占位
  apps/
    __init__.py
    service/
      __init__.py  main.py                    # FastAPI 装配
      judge.py                                # 三态判定（读场景包桩）
      recompute.py                            # 计量重算（纯函数）
      packs/retail_aftersales.json            # 场景包桩
      static/widget.html  static/widget.js
      templates/dashboard.html                # 服务端渲染（string.Template，不引模板引擎）
  data/
    synthetic/seed.py                         # 种子生成器
    tenants/                                  # 运行时生成，gitignore
  logs/                                       # 运行时生成，gitignore
  scripts/accept_skeleton.py
  tests/
    test_judge.py  test_meter.py  test_seed.py  test_audit.py
  requirements.txt  requirements-dev.txt  requirements.lock.txt
  .gitignore
```

.gitignore：`.venv/ __pycache__/ *.pyc .pytest_cache/ data/tenants/ logs/ *.db`

**复制 docs/ 全量的理由**：仓库 AGENTS.md 文档地图按名引用 docs/plan、docs/product、docs/process、docs/research 下十余个条目；只复制流程三件套会让地图在 demo/ 内大面积断链。docs/ 为论证快照，其中「工作区脚本」类引用仍指向论证目录，不要求在 demo 内可运行。handoffs/ 同理（派发指令快照）。

## 3. 数据模型（每租户一个 SQLite：data/tenants/{tenant_id}.db）

```sql
products(id TEXT PK, name TEXT, price_cents INTEGER, stock INTEGER, synthetic INTEGER DEFAULT 1)
orders(id TEXT PK, product_id TEXT, status TEXT, amount_cents INTEGER, created_at TEXT, synthetic INTEGER DEFAULT 1)
sessions(id TEXT PK, tenant_id TEXT, created_at TEXT)
messages(id INTEGER PK AUTOINCREMENT, session_id TEXT, role TEXT, text TEXT, request_id TEXT, created_at TEXT)
billable_events(id INTEGER PK AUTOINCREMENT, request_id TEXT, session_id TEXT, event_type TEXT, created_at TEXT)
```

种子（**逐字定义，不得自行改名/改值/加行**）：2 租户 retail_demo_1 / retail_demo_2，各 3 商品 3 订单，按 ID 升序插入。租户 1 数据如下；租户 2 使用不同商品名/价格/库存/订单状态（用于检测跨租户内容泄漏，不允许镜像）：

products：
| id | name | price_cents | stock |
|---|---|---|---|
| P-1-001 | 不锈钢螺栓 M8 | 1200 | 500 |
| P-1-002 | 铝合金型材 6061 | 8500 | 120 |
| P-1-003 | 深沟球轴承 6204 | 3500 | 0 |

orders：
| id | product_id | status | amount_cents |
|---|---|---|---|
| SO-1-001 | P-1-001 | 已发货 | 2400 |
| SO-1-002 | P-1-002 | 已签收 | 8500 |
| SO-1-003 | P-1-003 | 待发货 | 7000 |

租户 2 数据（与租户 1 不同，防止镜像导致泄漏不可测）：

products：
| id | name | price_cents | stock |
|---|---|---|---|
| P-2-001 | 碳钢螺栓 M10 | 1500 | 300 |
| P-2-002 | 不锈钢型材 304 | 9900 | 80 |
| P-2-003 | 圆锥滚子轴承 30204 | 4200 | 0 |

orders：
| id | product_id | status | amount_cents |
|---|---|---|---|
| SO-2-001 | P-2-001 | 待发货 | 3000 |
| SO-2-002 | P-2-002 | 已签收 | 9900 |
| SO-2-003 | P-2-003 | 已发货 | 8400 |

规则：全部 synthetic=1；created_at 一律固定 `"2026-11-14T00:00:00"`（禁用 datetime.now，保证确定性）；种子脚本幂等（重跑先删旧库文件）；运行结束打印"合成演示数据已生成：2 租户 × 3 商品 × 3 订单"。模板渲染规则：`{price_yuan}` = price_cents/100 保留两位小数（如 12.00）；refund/logistics 取该租户 orders 表第一行（即 SO-x-001），product 取 products 表第一行（即 P-x-001）。

审计日志：`logs/audit.jsonl`，每行 JSON：`{ts, request_id, tenant_id, session_id, step, detail}`，ts 为 ISO8601 本地时间字符串，**step ∈ {received, judged, metered, responded}**。**每个 request_id 恰好 3 行**：resolved 为 `received → judged → metered`；escalated/unresolved 为 `received → judged → responded`（responded 不触发计量）。**detail 形状固定**：received → `{"text_len": <int>}`；judged → `{"status": "<resolved|escalated|unresolved>", "intent": "<intent名或null；escalation/包级block为null>"}`；metered → `{"event_type": "resolution"}`；responded → `{"status": "<escalated|unresolved>"}`。只追加，不改写。recompute 依赖 judged 行的 detail.status，形状不得变更。

## 4. API 契约

### POST /api/chat
请求：`{"tenant_id": str, "session_id": str|null, "text": str}`
响应 200：
```json
{
  "request_id": "req-<uuid4hex前12位>",
  "session_id": "sess-<uuid4hex前12位>",
  "status": "resolved | escalated | unresolved",
  "answer": "str（模板渲染，订单字段来自 DB）",
  "mode": "rule_stand_in",
  "billable": true,
  "synthetic": true
}
```
- tenant_id 不在种子租户列表 → 404 `{"error":"unknown_tenant"}`。
- session_id 为 null → 新建；非 null 但不属于该租户 → 404（作用域校验）。
- 空 text → 422。

> **错误体形状的生效时点**：上面两条 404 与 422 用切片 1 的简化错误体。《横切技术契约》§2 的统一错误包络 `{"error":{code,message,request_id}}` **自切片 2 起生效，本切片不返工**（《文档审计》§七裁决）；`unknown_tenant`/空文本归入哪个错误码只是语义归档，不代表本切片响应体形状已改。替换点见 §7。

### GET /api/health → `{"ok": true}`
### GET /widget → static/widget.html；GET /static/widget.js
**widget.html 的 HTML 源码必须字面包含"合成演示数据"与"非模型判定"两个字符串**（横幅+角标写死在 HTML，不依赖 JS 运行后才出现——验收脚本用静态 grep 检查）。
### GET /dashboard → HTML（string.Template 渲染）：每租户一行（sessions/messages/resolved/escalated/unresolved/billable_events 计数），页首横幅"合成演示数据 · 规则替身（非模型判定）· 只计量不收费"。

### 4.1 status 枚举与产品三态的映射（桩级，防口径漂移）

本切片的英文 `status` 是**规则替身桩**的枚举，不是产品口径的三态（PRD-B §4 S5、附件 D §4 的「已解决/未解决/未判定」）。映射如下，面试与文档统一按此表述：

| 切片 1 `status` | 产品三态 | 本切片含义 |
|---|---|---|
| `resolved` | 已解决 | 规则替身命中意图并自动办结（桩，无真实状态机） |
| `escalated` | 未解决（转人工） | 命中人工专属词，**或命中包级拦截词**（拆封/已使用/已激活）；转人工不计量 |
| `unresolved` | 未判定 | 未命中任何意图，规则替身答不上来 |

M3/B-S8 引入真实状态机时，按产品三态重新定义枚举并走**变更单 + 回归**（CONSTRAINTS §3）；本切片的响应契约、验收脚本、诚实矩阵随之迁移，替换点已登记在 §7。

## 5. 场景包桩（apps/service/packs/retail_aftersales.json）

```json
{
  "platform": "service",
  "scenario": "retail_aftersales",
  "synthetic": true,
  "escalation_keywords": [
    "投诉",
    "人工",
    "升级",
    "差评"
  ],
  "escalation_answer": "已为您转人工客服（合成演示数据，规则替身判定），后续由人工跟进。",
  "block_keywords": [
    "拆封",
    "已使用",
    "已激活"
  ],
  "block_answer": "该商品状态不支持自动退款（合成演示数据，规则替身拦截），已转人工处理。",
  "intents": [
    {
      "name": "refund",
      "keywords": [
        "退款",
        "退货",
        "退"
      ],
      "answer_template": "已为您登记退款诉求（合成演示）。订单 {order_id} 当前状态：{order_status}。后续流程为演示桩，未接真实退款。"
    },
    {
      "name": "logistics",
      "keywords": [
        "物流",
        "快递",
        "发货"
      ],
      "answer_template": "您的订单 {order_id} 状态为 {order_status}（合成演示数据）。"
    },
    {
      "name": "product",
      "keywords": [
        "价格",
        "库存",
        "商品"
      ],
      "answer_template": "商品 {product_name}：价格 {price_yuan} 元，库存 {stock}（合成演示数据）。"
    }
  ],
  "fallback_status": "unresolved",
  "fallback_answer": "这个问题我还答不上来（合成演示，规则替身未命中）。已记录，后续可转人工。"
}
```

判定顺序（全局四级）：`escalation → block → intent → fallback`（docs/solutions/0003）。其中 `block` 是**包级安全层**：场景包顶层 `block_keywords` 在 escalation 之后、intent 之前检查；命中即转人工，不再匹配意图。这样“已拆封/已使用/已激活”单独出现也能转人工，符合 FR-B05“拦截词命中即转人工”。

1. 命中包级 `escalation_keywords` 任一词 → `escalated` + `escalation_answer`，不再向下走。
2. 否则命中包级 `block_keywords` 任一词 → `escalated` + `block_answer`，不再匹配意图；`judged` 日志 `detail.intent=null`、`detail.status=escalated`。
3. 否则按 `intents` 数组序取**首个命中**的意图 → `resolved`，渲染该意图的 `answer_template`；要求字段来自数据库。
4. 都未命中 → `unresolved` + `fallback_answer`。

`block` 是**包级安全层**（红线优先于意图），落在代码里是 escalation 之后、intent 之前的独立检查，不是“意图命中后的拦截”。这使 `escalation → block → intent → fallback` 成为真正的四级顺序。**escalation 优先于 block/intent、block 优先于渲染 answer，均不得重排。**

answer 渲染数据源：refund/logistics 取该租户 orders 表第一行；product 取 products 表第一行。**字段必须查库，禁止硬编码进 answer**。三种非 resolved 的 answer 逐字取自场景包（`escalation_answer` / `block_answer` / `fallback_answer`），执行者不得自行编造；所有 answer 均带合成演示口径。`judged` 日志的 `detail.intent`：命中意图记意图名，未命中记 `null`；包级 block 命中时 `detail.intent=null`、`detail.status=escalated`，此时不再记录意图名；`resolved` 仍记录命中的意图名。

## 6. 模块职责

- `base/gateway/stub.py`：`stand_in_reply(text, pack, db) -> {status, answer}` 的模型替身入口；本切片内部直接调 judge，docstring 注明"真模型接入时仅替换本模块（F-02）"。**judge 必须在函数体内懒加载 import（模块顶层不得 import apps.service.judge）**——T03 先于 judge.py 存在，顶层导入会导致 T03 验证失败。
- `apps/service/judge.py`：`judge(text, pack, db) -> {status, answer, intent}`，纯函数式（db 只读）。
- `base/billing/meter.py`：`record_event(db, request_id, session_id, event_type)`；仅 status=resolved 时由 main.py 调用，event_type="resolution"。
- `apps/service/recompute.py`：`recompute(audit_path, tenant_id) -> int`，数 audit.jsonl 中 step=judged 且 detail.status=resolved 的记录；与 billable_events 行数对账。
- `base/audit/log.py`：`log_step(request_id, tenant_id, session_id, step, detail)`，jsonl 追加。
- `apps/service/main.py`：装配以上，无业务逻辑（控制流是确定性代码，12-factor）。**每次请求恰好写 3 行审计**：`received` → `judged` →（`resolved` 写 `metered`；`escalated`/`unresolved` 写 `responded`）。只有 metered 分支调用 `meter.record_event`；responded 不计量（对应 S5 / 检查 7）。

## 7. 桩替换路线（诚实矩阵用）

| 桩 | 真实化于 |
|---|---|
| tenant_id 作用域 → 硬隔离+RBAC+鉴权 | 切片 2（F-01） |
| 规则替身 → LiteLLM 网关+真模型 | B-S4（M1 窗口，F-02，待 key） |
| 关键词判定 → 三态判定+阈值冻结 | M3（F-04/FR-B05） |
| resolved 计数 → 办结+24h 重开回滚+防刷 | M3（FR-B05/B09） |
| **判定/计量桩 → 动作执行器**（工具白名单 + Agent service account 动作级权限上限 + 失败回滚 + `disputed` 入队 + 举证由平台承担；PRD-B §10 / F-01） | B-S8/M3（FR-B05，**变更单 + 回归**） |
| jsonl 日志 → Langfuse+append-only 对账（哈希链留生产设计） | B-S3（M1 窗口，F-06） |
| 手写看板 → Superset | M4（FR-B08） |
| 场景包桩 → F-13 加载器+platform 校验 | M2 |
| `status` 英文桩枚举 → 产品三态 + 真实状态机（§4.1 映射） | M3/B-S8（**变更单 + 回归**） |
| 简化错误体 `{"error":"unknown_tenant"}` → 统一错误包络（契约 §2） | 切片 2 起生效 |
| `billable_events` 自增 ID → `BE-<uuid前12位>`（契约 §1） | B-S10（M4） |
| 场景包 `apps/service/packs/` → `packs/service/`（搭建计划 §2） | B-S7（M2） |
| 3×3 合成种子 → 20 商品/50 订单生成器（附件 D §2，`scripts/gen_data.py`） | B-S5（M2） |

> **本表是本切片与全局契约全部差异的唯一登记处**。文档审计（16:29）裁决的「新增约定（统一错误包络、时钟注入、WO-/Q-/INQ- 前缀、BE- ID）自切片 2 起生效」仍然成立。**判定顺序已于 2026-11-14 用户拍板改为完整四级（含包级 `block_keywords` 前置层），本切片即实现，不再列为待替换差异**；对应验收条款 specs.md S2、场景包定义 §5、测试策略 §8、任务 T04/T05/T11。凡本表未列的项目，切片 1 与全局口径一律以 design/specs 文本为准，不允许执行者或审计者另行推演出第二套口径。**另：本切片「判定 ≠ 执行」——`resolved` 只表示规则替身判为可办结并记一笔计量，不表示退款/改单已真实发生；answer 的退款话术为桩，真实写操作属上表「动作执行器」替换点。审计者不得要求切片 1 提供真实退款执行证据，也不得据此提 Critical（属范围外）。**

## 8. 测试策略

- 口径层 TDD（PLAYBOOK §6）：judge / meter / recompute **先写失败测试再实现**。
- test_judge.py 必含用例：escalation 优先于 intent（"我要投诉并退款"→escalated）；**block 拦截优先于渲染（"我要退这个已拆封的商品"→escalated、answer=block_answer、不出现订单号）**；四级顺序（"我要投诉已拆封商品退款"→escalation 命中，不走 block/intent）；三态各一；answer 字段来自 DB（用 tmp_path 建库断言订单号出现）。
- test_meter.py：resolved+1 / escalated+0 / unresolved+0 / 重算一致。
- test_seed.py：幂等、synthetic=1 全覆盖、2 租户×3×3。
- test_audit.py：追加不改写、字段齐全。
- UI/装配层不强制 TDD，但 accept_skeleton.py 覆盖。

## 9. 验收脚本执行规则（scripts/accept_skeleton.py）

- **步骤 0（确定性前提）**：先运行 seed.py 重建租户库，再清空 logs/audit.jsonl（删除或截断）。保证连续两次运行结果完全一致。
- **“结果一致”的定义**：比较检查项集合、每项 PASS/FAIL、退出码、`billable_events` 行数、`audit.jsonl` 行数；不比较 `request_id`/`session_id`/`ts`。
- **错误路径不写审计**：404/422 只返回错误体，不写 audit.jsonl；S5 的“任一请求”仅指成功完成判定的请求。
- 启动服务：`subprocess.Popen([sys.executable, "-m", "uvicorn", "apps.service.main:app", "--host", "127.0.0.1", "--port", "8000"], cwd=仓库根)`；轮询 /api/health 至就绪，超时 10 秒判 FAIL。
- 端口 8000 被占用：直接报错退出（打印"端口 8000 被占用，请释放后重跑"），不得自行换端口。
- 结束：无论成败必须终止服务进程（try/finally）。
- 仅用标准库（urllib/json/sqlite3/subprocess）；逐项打印 `PASS/FAIL 检查N 描述`；全过 exit 0，任一 FAIL exit 1。