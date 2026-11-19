# RETURN — A M1 切片（FactoryAgent 骨架+行业权限）执行回执

> ⚠️ 合成演示数据 —— 本回执属 Demo 交付物，全部数据为合成演示口径；判定链路为规则替身（非模型判定）；不声称生产效果。
> 授权链：路线图 A-S1+PRD-A FR-A01/FR-A07+底座 v1.0 冻结记录（A 侧消费授权）+排期原则（2026-11-18 用户拍板=演示优先顺序重排非范围裁剪）。
> 执行：specs/a-m1-skeleton/tasks.md T00–T06（TDD a/b，每任务 commit 链见 git log；执行会话单窗排他）。

## 1. 出口判据逐项（specs.md S1–S5，指令「完成的定义」逐条）

| 出口判据 | 证据 | 结果 |
|---|---|---|
| 跨租户 0 泄漏（A↔B 互访全组合 404 逐字节） | tests/factory/test_factory_pen.py 9 测：A 凭据（knowledge_engineer/approver/admin_f1）×B 资源（session/trace）3 角色×2 探针 404 E_CROSS_TENANT 归一逐字节一致+denied 6；B 凭据（agent/admin/viewer/svc）×A 资源 404 逐字节+viewer 403+svc 分型 404/403；域误用反题两向（A×B chat 新会话=500 E_INTERNAL 零 B 形执行痕迹/B×factory chat 新会话=404 零写入）；labels 分型（无 labels:write=403/B rid 跨租户=404 逐字节/本租户直录=200） | ✅ 全绿 |
| 行业权限矩阵穷举（FR-A01） | tests/factory/test_factory_rbac.py：knowledge_engineer/approver ×8 动作=16 断言穷举+B 三角色行零改动守护+矩阵键恰五角色+fail-closed+svc 白名单机制不变；端点级=pen 矩阵 chat/dashboard 200+labels 403/404 分型（knowledge:manage/search 端点级=A M2 补，排除登记见 pen 文件头） | ✅ 全绿 |
| 四级同构测试证明 | tests/factory/test_factory_chat.py：judge_lite（独立实现）×apps.service.judge（B 主干）同 pack 输入对拍 8 例穷举（escalation 前置/block 不渲染模板/intent 数组序/fallback 终态/hits 形状逐字段）+活包全等；**apps/service/judge.py 零 diff（git diff ref1-signoff=0 行）**；apps/factory 零宿主产品域 import 字面量=0 | ✅ 全绿 |
| 审计/trace 白嫖接线 | chat-lite 恒 received→judged→responded（**零计量裁定：resolved 亦 responded 不计量，无 metered 步**）；denied 三路径审计+trace 双侧 request_id 集合相等（C02 对账不变式，test_factory_observability.py）；verify_traces 混合日志（factory+B）全量对账 **OK（audit 171 行/trace 58 行/request_id 58 个，主 span 投影逐元素相等）rc=0** | ✅ 达成 |
| gate 25 零回归 ×2 | `bash scripts/gate.sh` ×2（/tmp/am1_gate_final_1.log、_2.log）：**ALL PASS（25 项用例）rc=0 ×2**（基线=T00 期 HEAD 态净跑 ALL PASS，/tmp/am1_gate_baseline.log） | ✅ ×2 rc=0 |
| run_eval 60/60 | `scripts/run_eval.py` ×2（/tmp/am1_eval_1.log、_2.log）：**passed=60/60 rc=0 ×2**（主口径零改动：期望库/重放断言/审计步序逐条未动） | ✅ ×2 |
| 十一验收 rc=0 | `scripts/accept_skeleton.py`（/tmp/am1_skeleton.log）：**共 11 项检查，11 项 PASS rc=0** | ✅ |
| 全量 pytest | 终态 **603 passed**（=REF1 签收态 532+A 新测试族 71：auth 9/rbac 25/chat 22/observability 6/pen 9）；既有 B 侧测试除登记的严格化同步外零改动 | ✅ |
| 体检/grep 判据 | check_health：files_over_400=0（170 文件）；grep datetime.now=0/宿主域 import 字面量=0/judge.py diff=0；端口净态（终态取证后 lsof rc=1） | ✅ |
| 停止，交审计 | 本 RETURN+EXECUTION-NOTES 全量偏差登记；**停止，审计由用户亲自派发（handoffs/审计指令-a-m1-skeleton.md）** | ✅ |

## 2. 交付物清单（新增非改判定，F-13 语义）

- **apps/factory/**：main.py（子应用装配+包络 handler+request_id 兜底中间件）、deps.py（八码包络/鉴权依赖/denied 审计+trace/工厂包加载）、judge_lite.py（四级判定独立实现）、routers/factory.py（health/widget/auth/chat-lite/trace 五域）、packs/machining_query.json+packs/registry.json（pack 正式化+工厂自持注册表）。
- **base/tenants/rbac.py**：+knowledge_engineer/approver 两行（B 三角色行零 diff）；**data/synthetic/seed.py**：factory_demo 租户行+3 用户+tenant_config 行+工厂最小库（sessions/messages/billable_events 空表=D-T05-2；B 种子行零改动）。
- **apps/service/main.py**：mount 两行=唯一 B 侧接线（judge.py/装配行为零改动）。
- **tests/factory/**：test_factory_auth.py（9）/test_factory_rbac.py（25）/test_factory_chat.py（22）/test_factory_observability.py（6）/test_factory_pen.py（9）。
- **控制面登记**：control_plane_manifest 53→61 行（factory 八文件）；protected_baseline 77→84 行（factory 测试五件+同步件重算）。

## 3. 断言影响面严格化同步清单（0013 课二；全部加行不改行/方向严格化，无一条放宽）

| 文件 | 同步 | 授权链 |
|---|---|---|
| tests/test_rbac.py | 字面矩阵断言+A 两角色行（B EXPECTED 32 行零改动） | proposal 盘点+tasks T02 |
| tests/test_seed.py | tenants 2→3/users 6→9/seats+files 列表（×2 处） | 同上 |
| tests/test_pack_selection.py | DEFAULTS 行+platform.db 三行（×2 处） | 同上 |
| tests/test_gateway.py | tenant_config 三处（set 三租户/key_ref 三值/幂等 2→3） | 同上 |
| tests/pen_test_tenant.py | :220 tenants==2→3（穿越守护语义不变） | 同上 |
| scripts/accept_gateway.py 检查 8 | refs 2 行→3 行 MODEL_API_KEY（D-T06-1，T06 期捕获） | proposal 盘点+tasks T02/T06+0013 课二 |
| tests/factory/test_factory_rbac.py | schema 子集断言+billable_events（D-T05-2 配套） | tasks T05+specs S2 |

## 4. 偏差/设计裁定登记（全量，审计逐条定性）

- **D-A0-1 计数口径**：design §2"8→10 动作"——实测动作全集仍 8（A 两角色 action 均为既有 8 动作子集），主体 4→6；按事实集合执行（0013 课一同族，交审计定性）。
- **D-A1 pack 归属/域误用两向不对称**：factory pack 落 apps/factory/packs+工厂自持注册表（base 注册表零改动）；A 凭据×B chat 新会话=B 侧既有映射 500 E_INTERNAL（B 零改动，E6 错装拒载）；B 凭据×factory chat 新会话=factory 侧新代码按 S3 映射 404 E_CROSS_TENANT+denied（包前置=零写入）。两向不对称如实登记（改 B 侧映射=行为变更超本单授权，未擅改）。
- **D-A2 零计量形状**：A chat-lite resolved=received→judged→responded（responded 不计量；billable=false 恒定；billable_events 表恒空；不写 metered）——契约 §6"resolved=metered"三行不变式为 B 侧行业口径，A 侧按 proposal 设计裁定（"骨架期一律 responded 零计量"）豁免，A M4 接 F-08 时收口。
- **D-A3 判定同构机制**：judge_lite 独立实现（零共享代码），同构性由对拍测试证明而非 import 共享——specs/design 逐字授权。
- **D-T01-2 widget 形态**：A widget=内联 HTML（不新增静态文件）——check_labels TARGETS 清单零改动（改检查=超授权），A 侧标注校验由 pytest 断言承载；check_labels 扩列建议=A M2 随批项。
- **D-T05-1 两拍合并**：tasks 写 `T05a/b`——红证据=首跑 2 failed/7 passed，修复后 9/9；保绿纪律合并单 commit（REF1 D-T01-1 先例）。
- **D-T05-2 真缺陷修复**：S2 授予 dashboard:view→B 看板查 factory_demo.db billable_events 缺表=500——seed 增 billable_events 空表（控制面行业无关可达性；零计量不变）；教训①=控制面端点对租户库 schema 隐式耦合，授动作前先查端点依赖表在目标租户库存在（总汇 §8 登记）。
- **D-T06-1 盘点补漏**：gate#1 首跑检查 17 红=accept_gateway refs 钉死 2 行（T02 已同步 tests 侧三处、漏 scripts 内读取者）——严格化同步后 gate ×2 全绿；教训②=断言影响面 grep 按"被改表"维度扫（tenant_config 读取者），不按 `FROM tenants` 字面扫（总汇 §8 登记）。
- **执行环境事件（0009 族，非代码缺陷）**：T03 期 job-workbench 项目 uvicorn（非本会话进程）占 8000 两次——按纪律停机问用户，用户授权处置后净态复跑；T00 期 gate 基线两次污染（python 误跑 bash 脚本/并发 pytest 撞库 disk I/O）均按碰撞伪影处置净态复跑取证。
- **TDD 拍型偏差汇总**：T01/T02/T03/T04=a/b 两拍；T05=单 commit（D-T05-1）。

## 5. 诚实边界（不声称项）

- A chat-lite=规则替身（非模型判定），答案=包内 config 回答；零计量（不接 F-02/F-08，A M4 接入）；知识管道/解析/CPQ/成本引擎/设备工单/报价小组/ROI 未做（A M2–M4）；混合检索未做（v1.1）。
- A 侧 check_pack_platform/check_labels 扫描覆盖缺口以 pytest 断言承载（D-T01-2+T00 扫描域判定），gate 25 项口径未扩（A 验收入 gate=A M2 后随批）。
- knowledge:manage/search 端点级用例待 A M2（factory_demo.db 无知识表）。
- 存量复杂度报告制 47→49 处（A M1 编排函数 2 处，D-T12-1 政策，不入 gate）。
- B 侧行为零改动：judge.py 零 diff/B 三角色矩阵行零 diff/既有 532 测试除登记同步外零改动/run_eval 主口径零改动（60/60 ×2）。

## 6. 停止声明

T00–T06 完成，出口判据全绿，**执行侧停止，交审计（用户亲自派发）**。审计入口=handoffs/审计指令-a-m1-skeleton.md；证据文件=/tmp/am1_*.log（gate 基线+终态×2/eval×2/verify/skeleton/red 三件）+specs/a-m1-skeleton/{EXECUTION-NOTES,RETURN}.md+git log（8be247a 起八 commit）。
