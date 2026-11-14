# Tasks — B M1 切片 1 任务清单（初级工程师标准）

> 执行纪律：按序执行，每任务一 commit（信息格式 `T0x: 标题`）。T05/T06 强制 TDD：先写测试看它失败，再实现看它通过。
> **停止条件（任一触发即停，写报告交回，不许即兴发挥）**：① Python<3.10 或依赖装不上；② spec/design 有歧义或自相矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 验收脚本 FAIL 且修的是实现仍不过；⑤ 发现必须引入清单外依赖。
> **范围纪律**：只做本清单。不做真实隔离/真模型/RAG/组件引入/A 产品/任何顺手优化。
> 路径约定：`论证目录` = /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14；`仓库` = 论证目录/demo。**任务内所有相对路径一律相对仓库根**（T00 建仓步骤除外，其中明确写了论证目录的按字面执行）；服务/脚本/测试从仓库根启动。

---

## T00 建仓与流程地基

1. mkdir 仓库；`git init`；确认 `python3 --version` ≥3.10（不足→停止条件①）。
2. 复制流程与论证文件：论证目录的 `AGENTS.md`、`PLAYBOOK.md`、`CONSTRAINTS.md`、`README.md`、`docs/`（全部：plan/ process/ product/ research/ eval/ solutions/）、`handoffs/`（当前切片一对）、`specs/b-m1-skeleton/`（4 件）→ 仓库对应位置。**目的：仓库 AGENTS.md 文档地图按名引用的条目在 demo/ 内全部可解析**（只复制流程三件套会造成地图断链）。docs/ 与 handoffs/ 为论证快照，其中「工作区脚本」类引用仍指向论证目录，不要求在 demo/ 内可运行。
3. 编辑仓库 AGENTS.md：仅改两处——①「当前阶段」段替换为："**已开工（2026-11-14）。当前切片：B M1 切片 1 行走骨架（specs/b-m1-skeleton/）。执行=独立 agent，审计=新上下文，merge 与验收签字=用户。**"；②「命令」段末尾追加（在仓库根执行）：`.venv/bin/python scripts/accept_skeleton.py`（骨架验收）与 `.venv/bin/python -m pytest tests/ -q`（单测）。**其余内容（含绝对路径的 spike 命令）一字不改。**
4. 按 design §2 建目录与全部 `__init__.py`（占位模块 docstring 写"F-xx 桩/未做，真实化见 design §7"）。
5. 写 .gitignore（design §2 清单）；requirements.txt（fastapi、uvicorn）；requirements-dev.txt（pytest）；**新建 `LICENSE` = MIT（用户 2026-11-14 拍板；版权行只写 `Copyright (c) 2026`，不填任何真实姓名/公司，避免编造主体）**。
6. `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt && .venv/bin/pip freeze > requirements.lock.txt`。
7. 写 `scripts/gate.sh`（chmod +x；最小门禁，先不接 CI）：`.venv/bin/python -m pytest tests/ -q` + `scripts/check_labels.py`（扫 widget/dashboard 的“合成演示数据/非模型判定”）+ `scripts/check_secrets.py`（扫 `sk-`/`api_key=`/私钥头）；两个检查脚本只用标准库，找不到目标文件时 PASS 并在输出注明“尚未生成”。三处全过才 exit 0。**T00 尚无测试，pytest 返回 5（no tests collected）时视为 PASS 并打印提示；T01 起不得再出现 5。**
8. `git add -A && git commit -m "T00: 建仓+流程地基+依赖锁定+最小门禁"`。

验证：`git log --oneline` 有 1 条；`.venv/bin/python -c "import fastapi, uvicorn, pytest"` 无报错。

## T01 种子数据生成器

1. 写 `data/synthetic/seed.py`：**种子数据逐字按 design §3 的表**（ID/名称/价格/库存/状态/固定 created_at，不得自行改名改值加行）；每行 synthetic=1；幂等（先删旧库）；运行结束打印"合成演示数据已生成：2 租户 × 3 商品 × 3 订单"。
2. 写 `tests/test_seed.py`：调 seed 后断言 库文件数=2、每库 products=3/orders=3、synthetic 全 1、重跑行数不变、首行订单号=SO-1-001/SO-2-001，且租户 2 首行商品名=碳钢螺栓 M10、不等于租户 1 的不锈钢螺栓 M8。
3. `.venv/bin/python -m pytest tests/test_seed.py -q` 全绿；`.venv/bin/python data/synthetic/seed.py` 运行成功。
4. commit `T01: 合成种子数据生成器`。

验证：pytest 全绿；data/tenants/ 下 2 个 .db 文件。

## T02 审计日志桩（F-06）

1. 写 `tests/test_audit.py`：连续写 `received`/`judged`/`responded` 三次后文件 3 行、JSON 字段齐全（ts/request_id/tenant_id/session_id/step/detail）、responded 行 detail 形状为 `{"status": ...}`、原有行内容不变（append-only）。
2. 跑测试看它失败（模块不存在）。
3. 写 `base/audit/log.py`：`log_step(request_id, tenant_id, session_id, step, detail, path="logs/audit.jsonl")`，json.dumps ensure_ascii=False 追加，自动建目录。
4. 测试转绿；commit `T02: 审计日志桩`。

验证：`pytest tests/test_audit.py -q` 全绿。

## T03 模型网关规则替身（F-02 桩）

1. 写 `base/gateway/stub.py`：`stand_in_reply(text, pack, db)` → 内部调 judge.judge；**judge 在函数体内懒加载 import，模块顶层不得 import apps.service.judge**（此时 judge.py 尚不存在，顶层导入会让本任务验证失败）；docstring："规则替身，非模型判定。真模型接入仅替换本模块（F-02，B-S4/M1 窗口）。零网络出站。"
2. 本任务只建模块与 docstring，逻辑在 T05 接通；commit `T03: 网关替身占位`。

验证：`.venv/bin/python -c "import base.gateway.stub"` 无报错。

## T04 场景包桩

1. 写 `apps/service/packs/retail_aftersales.json`：**逐字按 design §5**（词表/模板/顺序不得改），含 `escalation_keywords`、`escalation_answer`、**顶层 `block_keywords`**、`block_answer`、`fallback_answer`——**缺一即四级判定不成立**；refund 意图不再挂 `block_keywords`。
2. 写加载函数 `apps/service/judge.py` 内 `load_pack(path)`（json.load + 校验 platform=="service"，不符抛 ValueError——E6 预演）。
3. commit `T04: 零售场景包桩`。

验证：`.venv/bin/python -c "from apps.service.judge import load_pack; p=load_pack('apps/service/packs/retail_aftersales.json'); assert p['platform']=='service'"`。

## T05 三态判定（TDD：先红后绿）

> 范围：本切片实现**完整四级判定** `escalation → block → intent → fallback`（与全局铁律一致，2026-11-14 用户拍板）。实现形态见 design §5：`block` 为包级安全层（场景包顶层 `block_keywords` 在 escalation 之后、intent 之前检查），命中即改判 `escalated`、不渲染任何意图模板。

1. **先写** `tests/test_judge.py`（用 tmp_path 建迷你库，造 1 订单 1 商品）：
   - "我要退款" → resolved，answer 含库中订单号；
   - "我要投诉并退款" → escalated（escalation 优先，S2 铁律用例）；
   - **"我要退这个已拆封的商品" → escalated、`answer` 等于场景包 `block_answer`、不出现订单号（包级 block 拦截，S2 铁律用例）**；
   - **"已拆封" → escalated、`answer` 等于 `block_answer`（无意图也应拦截）**；
   - **"这个商品多少钱" → resolved、走 product 模板（block 不应误伤正常商品问答）**；
   - **"我要退这个商品" → resolved、走 refund 模板（refund 关键词含“退”）**；
   - **"我要投诉已拆封商品退款" → escalated、`answer` 等于 `escalation_answer`（escalation 先于 block/intent）**；
   - "快递到哪了" → resolved；
   - "今天天气如何" → unresolved，answer 等于 `fallback_answer`；
   - answer 中订单号/价格必须等于库中值（断言具体字符串，防编造）。
2. 跑测试**看它失败**（judge 未实现）。
3. 写 `apps/service/judge.py` 的 `judge(text, pack, db)`：先查 `escalation_keywords`；再查包级 `block_keywords`；再按 `intents` 数组序取首个命中；未命中 block 才渲染模板（字段查库，design §5 数据源规则）；都不中走 fallback。三种非 resolved 的 answer 逐字取自场景包，不得编造。返回 {status, answer, intent}。
4. 接通 T03 的 stand_in_reply 转发。
5. 测试转绿；**必须两个 commit**：`T05a: 判定测试（预期红，只提交 tests/test_judge.py）`，`T05b: 判定实现（转绿）`。RETURN.md 记录 `git show T05a` 与红输出。

验证：`pytest tests/test_judge.py -q` 全绿，且第 2 步的失败输出保留在返回报告里（红绿证据）。

## T06 计量与重算（TDD：先红后绿）

1. **先写** `tests/test_meter.py`：resolved→events+1；escalated/unresolved→+0；recompute(audit) 数 = events 行数（构造 3 条 judged 日志其中 2 条 resolved + 2 行 events 断言一致；再构造不一致数据断言重算能发现差异）。
2. 跑测试看它失败。
3. 写 `base/billing/meter.py`（record_event）与 `apps/service/recompute.py`（纯函数，读 jsonl 数 step=judged 且 detail.status=resolved、按 tenant 过滤）。
4. 测试转绿；**必须两个 commit**：`T06a: 计量测试（预期红，只提交 tests/test_meter.py）`，`T06b: 计量实现（转绿）`。RETURN.md 记录红输出。

验证：`pytest tests/test_meter.py -q` 全绿 + 红绿证据入报告。

## T07 FastAPI 装配

1. 写 `apps/service/main.py`：按 design §4 契约实现 POST /api/chat（`received`→judge→`judged` 起步；`resolved` 则 meter + `metered` 第 3 行；`escalated`/`unresolved` 写 `responded` 第 3 行——**每次请求恰好 3 行审计**，字段与 detail 形状见 design §3、装配见 §6）、GET /api/health、/widget、/static 挂载、/dashboard（T09 渲染函数先占位）。
2. 错误路径：unknown_tenant 404、跨租户 session 404、空 text 422。
3. 手动验证：起服务，
   `curl -s -X POST localhost:8000/api/chat -H 'Content-Type: application/json' -d '{"tenant_id":"retail_demo_1","session_id":null,"text":"我要退款"}'`
   → 响应含 status=resolved、billable=true、mode=rule_stand_in、synthetic=true、订单号 SO-1-001。
   `curl -s localhost:8000/api/health` → {"ok":true}。停服务。
4. commit `T07: API 装配`。

验证：上述 curl 输出原样入报告。

## T08 Widget

1. 写 `apps/service/static/widget.html` + `widget.js`（原生 JS，零构建）：租户下拉（retail_demo_1/2，注明"演示租户切换器，生产为鉴权绑定"）、消息列表、输入框、发送按钮；页首横幅"合成演示数据"；每条回复显示状态徽章（resolved/escalated/unresolved）+ request_id + "非模型判定"角标；session_id 内存保持。
2. 手动验证：起服务，浏览器开 `http://127.0.0.1:8000/widget`，发"我要退款"→看到回复+徽章+request_id；发"我要投诉"→escalated 徽章。截图或 DOM 描述入报告。停服务。
3. commit `T08: widget`。

## T09 看板

1. 写 `apps/service/templates/dashboard.html`（string.Template）+ main.py 渲染路由：每租户一行六计数（design §4），页首横幅"合成演示数据 · 规则替身（非模型判定）· 只计量不收费"。
2. 验证：起服务，先 curl 发 1 条退款 1 条投诉（tenant 1），再 `curl -s localhost:8000/dashboard` → HTML 含 retail_demo_1 行 resolved=1、escalated=1、billable=1，retail_demo_2 行全 0，含横幅字样。停服务。
3. commit `T09: 看板`。

验证：curl 输出关键行入报告。

## T10 诚实矩阵

1. 写仓库根 `IMPLEMENTATION_STATUS.md`：表头 F-01..F-13 + FR-B01..B17（全部 B 功能，未做的也写未做），逐行标 已实现/桩/未做 + 一句实况 + 真实化切片（照 design §7，不得夸大：本切片没有真隔离、没有真模型、没有真办结口径、**没有真实写操作——退款/改单仅桩话术，须单列一行标"未做"**）。A 产品全部"未做"。
2. 自查：逐行对照代码，桩行必须能在代码里指出对应 stub 文件。
3. commit `T10: 诚实矩阵`。

## T11 一条命令验收脚本

1. 写 `scripts/accept_skeleton.py`：**严格按 design §9 执行规则**（步骤 0 重建种子+清空审计日志；sys.executable -m uvicorn 启动、cwd=仓库根、health 轮询 10 秒超时；端口占用报错退出不换端口；try/finally 杀进程；仅标准库）。实现 specs.md 的 S1-S8 全部检查（检查 1 健康、2 退款 resolved+billable、2b 同会话、3 投诉 escalated、**3b 拆封退款 escalated + `answer`=block_answer + billable=false + 计费表不变 + `judged.detail.intent=null`**、4 未命中 unresolved、5 看板标注+计数、6 widget HTML 源码字面含两标注、7 三类判定各取一个 request_id 核对**恰好 3 行**审计日志（resolved=metered，其余=responded）、8 租户 2 计数不变、9 重算一致），脚本入口定义 `EXPECTED_CHECKS = 11`，逐项打印 PASS/FAIL，结尾断言实际检查数 == EXPECTED_CHECKS；全过 exit 0，否则 exit 1。
2. 运行：`.venv/bin/python scripts/accept_skeleton.py` → 全 PASS；**再跑一遍确认检查项集合、计数、退出码一致**（不比 ID/ts）。
3. commit `T11: 一条命令验收`。

验证：脚本完整输出入报告（这是切片出口判据 1）。

## T12 收尾与返回报告

1. 全量回归：`scripts/gate.sh` 全过（pytest + 标注/secret 扫描 + `accept_skeleton.py`），且验收脚本再跑一遍全 PASS。
2. `git add -A && git commit -m "T12: 切片1收尾"`（如有未提交改动）；`git log --oneline` 应含 T00-T12。
3. 写返回报告 **仓库/specs/b-m1-skeleton/RETURN.md**（即 demo/specs/b-m1-skeleton/RETURN.md）：每任务 {task_id, 改动文件, 验证命令, 输出摘要, commit hash}；T05/T06 红绿证据；T11 完整输出（两次运行）；诚实矩阵路径；遇到的歧义/偏差（如有，逐条列出，没有写"无"）。
4. commit `T12: 返回报告`。**停止，交回。不做切片 2 的任何事。**

---

## 返回格式（交回计划会话/用户）

RETURN.md + 一段话总结：完成 T00-T12 / 验收脚本 X/X PASS / 单测 N passed / 偏差清单。审计 agent 将凭 RETURN.md + 仓库做两段评审（规格符合性→代码质量）。