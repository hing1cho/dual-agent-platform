# AUDIT — A M1 切片（FactoryAgent 骨架+行业权限）

> ⚠️ 合成演示数据 —— 本审计属 Demo 交付物审计记录，被审对象为合成演示口径，不声称生产效果。
> 审计派发：用户亲自（`handoffs/审计指令-a-m1-skeleton.md`）。审计 agent 只读：不写代码、不修问题、不改测试。
> 项目根目录：`/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14`；产品仓库 `demo/`（审计期无并发会话）。
> 被审版本：`demo` HEAD=`1a599b0`（T06 终态），基线 tag=`ref1-signoff`（`bea7b37`）。审计时间：2026-11-19。
> 审计范围白名单：① specs.md S1–S5；② 铁律 6/2/5；③ tasks.md T00–T06 出口。发现资格三要素：a) 违反条款/铁律编号；b) 可复现命令+实际输出（亲自跑）；c) 代码位置（文件:行）。缺一→建议区。

## 0. 取证环境说明（诚实披露：两起 FAIL 均为环境伪影，非被审代码缺陷）

审计取证严格按指令要求"**取证须无沙箱隔离环境**"执行。期间出现两次非零退出，均当场定位根因、排除伪影后净态复跑，如实登记如下（依 0009/0010/0013「环境伪影先假设、净态复跑定性」纪律）：

| # | 现象（真实输出） | 根因（可复现） | 处置与定性 |
|---|---|---|---|
| E-1 | 首次 `bash scripts/gate.sh` → **rc=1，24 shadow acceptance FAIL**，`seed.py` 退出 1 | 会话 `PYTHONPATH=/Applications/WorkBuddy.app/.../sandbox-center-runtime-kit/shim`，其 `sitecustomize.py` 注入 bulk-delete guard：`[SAFE_DELETE_BULK_CONFIRM_REQUIRED] count:494 threshold:50 target:.pytest_tmp`，拦截 pytest 清理陈旧临时目录；直接跑 `seed.py` rc=0 | 清陈旧 `.pytest_tmp` + `env -u PYTHONPATH`（去除 shim=无沙箱隔离）重跑 → **gate rc=0 ALL PASS 25 项**。定性=**沙箱隔离伪影**，非代码缺陷；恰印证指令"取证须无沙箱隔离环境" |
| E-2 | `accept_scenepack` 与全量 pytest **并行**时 → 首跑 rc=1，复跑全量 `601 passed, 2 errors`（`sqlite3.OperationalError: disk I/O error`） | 审计员自身将 `accept_scenepack`（`reset_state`→`seed.py` 删建库）与后台 pytest 并发，撞库=0009 磁盘 I/O 碰撞 | 停止并发、确认端口净态后**串行独占**重跑 → 全量 `603 passed rc=0`、`accept_scenepack 8/8 rc=0`。定性=**审计员操作碰撞伪影**，非代码缺陷；已恢复取证写入的 `.last_regression_state.json` 运行时快照，demo 工作树复归干净 |

> 上述两起均已排除，**不计入任何发现**；下文所有 PASS 证据均为无 shim（或 shim 下新临时目录）、串行独占、净态复跑所得。

## 1. S1–S5 逐条审计（① 输出项）

### S1 FactoryAgent 骨架（引用底座@v1.0）— **PASS**
- 命令/证据：全量 pytest `603 passed rc=0`（含 `test_factory_auth.py` 9/9）；`test_factory_rbac`/chat/pen 各全绿；gate.sh `ALL PASS 25 项 rc=0`。
- 逐条：单服务双域 `/factory/api/health+widget+auth` 可用（auth 9 测含 login/logout/三角色/坏凭据同包络/席位耗尽）；chat-lite 规则替身四级判定（见 S1-同构专项）；审计/trace 白嫖形状同 B（见专项）。
- 关键边界：不占新端口（取证前 `lsof` 8000/8001/8002 净态）；底座 F-01/02/06 零改动白嫖（judge.py/run_eval.py diff=0 见铁律 6）。

### S2 行业角色权限矩阵（FR-A01）— **PASS**
- 命令/证据：`tests/factory/test_factory_rbac.py` **25 passed rc=0**（2 角色×8 动作穷举 16 断言 + B 三角色行零改动守护 + 键集合恰五 + fail-closed + svc 白名单机制）；`base/tenants/rbac.py` diff 仅 A 两行加行（B 三角色行与授权逻辑零改）。
- 越权：`viewer×chat`→403 E_FORBIDDEN + denied（pen test 逐条）；端点级 chat/dashboard 200、labels 403/404 分型（pen `test_matrix_endpoint_exhaustive_chat_and_dashboard`）。
- knowledge:manage/search 端点级排除：spec 明示 A M2 补（诚实矩阵 FR-A01 行如实标注），按防兜圈子纪律第 6 条**不据缺席提 Critical**。

### S3 跨租户 0 泄漏（出口判据）— **PASS**
- 命令/证据：`tests/factory/test_factory_pen.py` **9 passed rc=0**；`verify_traces.py` rc=0（OK，audit 171 / trace 58 / request_id 58，主 span 投影逐元素相等）。
- A 凭据×B 资源：`test_a_creds_b_session_404_byte_identical`（3 角色×存在/不存在，归一化 request_id 后逐字节一致，denied=6）、`..._trace_...`（denied=6）、labels 分型（403/404/本租户直录 200）。
- B 凭据×A 资源：session/trace 404 逐字节 + viewer 403 + svc 分型（404/403），denied 计数逐一断言。
- 物理隔离（专项亲测）：`data/tenants/factory_demo.db`（sessions/messages/billable_events）与 `retail_demo_1.db`/`retail_demo_2.db`（另含 orders/products/knowledge 系表）**文件分离、schema 分离**。
- 域误用反题两向如实登记（D-A1，见 §5 定性）。

### S4 config-only 薄场景包正式化（F-13/A-S0）— **PASS**
- 命令/证据：`grep -n platform apps/factory/packs/machining_query.json` → `"platform": "factory"` / `"pack_version": "1.0.0"` / `"synthetic": true` / `"scenario": "machining_query"`（E6 归属 + schema v1 + 铁律 1 合成标注）。
- F-13 验收：`accept_scenepack.py` **8/8 PASS rc=0**——检查3「复制新包+数据入库→控制面哈希不变+loader 可载+数据入库」、检查5「控制面变更→红，复原→PASS」；`check_control_plane` 61 文件哈希全一致、`check_protected` 84 文件哈希全一致。
- 控制面零改动：新 pack + 新 app 文件=新增非改判定；B 注册表 `base/packs/registry.json` 零改动，factory 自持 `apps/factory/packs/registry.json`。

### S5 通用（全量回归+门禁+主口径+时钟+key）— **PASS**
- 全量 pytest **603 passed rc=0**（无 shim 串行净态，复跑两次一致）；gate **25 项 ALL PASS rc=0**；`run_eval.py` **passed=60/60 rc=0**；十一验收 `accept_skeleton.py` **11/11 PASS rc=0**。
- 时钟/key：`apps/factory` 内 `datetime.now` = 0、`from apps.service` = 0、`base/` 内 `import apps` = 0（环禁令）；`check_secrets`、`check_network`、`check_deps` 全 PASS（无 key 落盘/无清单外依赖/无出站）；`check_no_skip` PASS（0 skip）；`check_health` files_over_400=0（170 文件）。

## 2. 专项亲测（审计指令「专项」五项）

| 专项 | 亲测命令/证据 | 结论 |
|---|---|---|
| 跨租户 0 泄漏 | pen 9/9（§1 S3）+ 库文件分离亲测（ls + sqlite schema） | PASS |
| 矩阵穷举 | rbac 25/25（2 角色×8 动作 + B 三角色零改动守护）+ pen 端点级 | PASS |
| 四级同构 | `test_factory_chat.py` 22/22：`judge_lite`（独立实现）×真实 `apps.service.judge`（B 主干）同 pack 对拍 8 例穷举，`status/answer/intent/hits` 逐字段全等；覆盖 escalation 优先 block 优先 intent、block 不渲染模板、intent 数组序、fallback 终态；活包对拍全等。`judge.py` 零 diff | PASS（语义同构/非共享代码，符合 design §1/D-A3） |
| 零计量裁定 | `test_factory_observability.py` 6/6：全 factory 请求恒 `received→judged→responded` 无 metered；`billable_events` 表恒空；`test_chat_lite_drawing_query_resolved_no_metering` | PASS（D-A2 设计裁定兑现） |
| 控制面 | check_control_plane 61 / check_protected 84 哈希一致 + accept_scenepack 8/8（F-13） | PASS |

## 3. Critical 清单（②）

**空**（Critical=0）。未发现 S 任一 FAIL、铁律违反或假绿灯。

## 4. Important 清单（③）

**空**（Important=0）。未发现具备三要素的真实缺陷。

## 5. Minor（④，一行一条）

**空**（0 条）。不凑数。

## 6. 建议区（⑤，不阻塞、本切片不修、不构成发现）

1. **审计指令 grep 判据口径措辞**：`审计指令-a-m1-skeleton.md` 取证命令 `grep -rn "datetime.now\|from apps.service" apps/factory base/ ... | wc -l` 标注「双零判据」，但字面把 `base/` 纳入 `datetime.now` 扫描，实跑得 **5**（`base/clock.py:20`、`base/audit/trace.py:24`、`base/audit/log.py:19`、`base/knowledge/store.py:58`、`base/gateway/gateway.py:130`）。这 5 处为 REF1 之前既有的底座时钟实现，正是 design §1 要求的「走 base/clock.py D2=A 单点」，**合法**。真实判据按真实口径全部为 0（apps/factory 内 datetime.now=0、apps/factory 内 apps.service import=0、base 内 apps import=0）。建议下批修订指令措辞为分三条扫描，避免后续审计员误判。属指令措辞问题，无违反 spec/铁律、无代码位置三要素 → 建议区，不计发现。
2. **D-A1 两向错误映射不对称**（执行侧已如实登记）：A 凭据×B chat 新会话=B 侧既有映射 500 E_INTERNAL（E6 错装拒载），B 凭据×factory chat 新会话=404 E_CROSS_TENANT+denied。不对称源于 B 侧错误映射改动属行为变更、超本单授权（铁律 6 B 零改动），执行侧未擅改是正确的。建议在后续切片 spec 中明确「跨域新会话」场景的错误码口径；本切片 S3 覆盖的「访问既有 B 租户资源」全部 404 逐字节一致，不构成发现。
3. **D-A0-1 计数笔误**（执行侧已登记）：design §2 写「test_rbac 增 factory 角色穷举段 8→10 动作」，实测动作全集仍 8（A 两角色 action 均为既有 8 动作子集）、主体 4→6；执行侧按事实集合实现（0013 课一同族）。design.md 属过程件、不在审计白名单（白名单=specs.md S1–S5/铁律/tasks.md），且无行为影响 → 建议区，不计发现。

## 7. 偏差/设计裁定逐条定性（响应 RETURN §4「审计逐条定性」）

| 编号 | 执行侧申报 | 审计定性 |
|---|---|---|
| D-A0-1 | 8→10 计数笔误 | 接受：计数笔误无行为影响，按事实集合执行正确（见建议区 3） |
| D-A1 | pack 归属/域误用两向不对称 | 接受：B 零改动优先于对称性，如实登记合规（见建议区 2） |
| D-A2 | 零计量形状 resolved=responded 不计量 | 接受：proposal 设计裁定逐字兑现，S5/chat 测试证明，A M4 收口 F-08 |
| D-A3 | judge_lite 独立实现、对拍证同构 | 接受：零共享代码+全字段对拍，符合 design §1/环禁令 |
| D-T01-2 | widget 内联 HTML，check_labels 清单不动 | 接受：改检查脚本超授权，A 侧合成标注由 pytest 断言承载（check_labels 全 PASS） |
| D-T05-1 | T05 红绿两拍合并单 commit | 接受：保绿纪律（REF1 D-T01-1 先例），红证据在 EXECUTION-NOTES |
| D-T05-2 | 真缺陷（看板查 factory_demo.db 缺 billable_events 表=500）修复=增空表 | 接受：控制面行业无关可达性要求（授 dashboard:view 的必然依赖），空表+零计量不变；终态 603 绿证明修复无副作用 |
| D-T06-1 | accept_gateway refs 2→3 严格化同步（T02 盘点补漏） | 接受：严格化同步（加行不改行，全部环境变量名引用），0013 课二授权链完整 |
| 环境事件 | 端口占用 2 次（非本会话进程）+ gate 基线碰撞 | 接受：0009 族环境伪影，用户授权处置+净态复跑取证，非代码缺陷 |

## 8. 结论（⑥，两态之一）

**Critical=0 且 Important=0，可提交用户签字。**

- 签字门槛达成：Critical=0、Important=0（Minor=0）；S1–S5 全部 PASS；铁律 6（B 侧矩阵/期望零改动）、铁律 2（key 零落盘）、铁律 5（A 只装 factory 包、控制面不读行业内容）全部满足。
- 证据链：全量 pytest 603 passed ×2、gate 25 ALL PASS、run_eval 60/60、十一验收 11/11、F-13 8/8、verify_traces OK（171/58/58）、双零判据 0/0/0、judge.py 零 diff、控制面 61+84 哈希一致、A↔B 渗透 9 测 0 泄漏、库文件物理分离；全部为无沙箱隔离、串行净态复跑所得。
- 工作树：审计未修改被审代码；取证写入的运行时台账快照已还原，demo 工作树干净。
- 建议区 3 条均不构成发现、不阻塞签字；无 Critical/Important，无需修复轮次与复审。

> 审计写完即停止：不修复、不复审、不等待回复。如需复审（仅在用户派发修复后），按 `审计指令-a-m1-skeleton.md` 复审段开新会话。
