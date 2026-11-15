# IMPLEMENTATION_STATUS.md — 诚实矩阵（切片 4：B M1 模型网关真实化 F-02，Demo mock 口径）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费

> 更新：2026-11-15（M3 批次 B-S8/B-S9：F-04/F-07/FR-B05/06/07 行桩→已实现 Demo 口径；#8 kappa 挂起如实；同日 M3 补充任务包：chat 退款接线落地，F-07/FR-B05 边界句据实更新）｜ 本矩阵逐行对照代码实况，桩行可指出对应 stub 文件。**退款成功路=refunds 表记账已发生（demo 口径），仍非真实支付。**

## 共享底座 F-01..F-13

| 模块 | 状态 | 一句实况 | 真实化于 |
|---|---|---|---|
| F-01 多租户内核 | **已实现（Demo 薄层）** | 身份库 `data/tenants/platform.db`（2 租户/6 用户/2 服务账号，`data/synthetic/seed.py`）+ 登录登出（`base/tenants/auth.py`，pbkdf2）+ Bearer 鉴权中间件与统一错误包络（`apps/service/main.py` `require_auth`）+ RBAC 矩阵（`base/tenants/rbac.py`）+ 数据层强制租户作用域与穿越防护（`base/tenants/db.py`）+ 席位薄层（并发 token 上限）+ service account 动作白名单 + denied 审计（`base/audit/log.py`）；跨租户渗透套件 `tests/pen_test_tenant.py` 15 例全绿。**边界：token 明文存库（生产必须哈希）/无 HTTPS/无 CSRF/密码与 secret 为固定合成演示值（生产禁用，生产换 Keycloak/OIDC）/审批分离=B-S8 已落地（base/workflow/approval.py+admin:approve RBAC+渗透拦截）** | 生产加固与产品化（Keycloak/OIDC、HTTPS/CSRF、token 哈希）留生产设计；多 Agent 编排=FR-A18/F-07（M4） |
| F-02 模型网关 | **已实现（Demo mock 口径）** | 统一网关 `base/gateway/gateway.py`（唯一入口，apps 层不直接 import LiteLLM；stand_in 模式完全委托 `stub.py` 零行为差异）+ tenant_config 两档租户级配置（platform.db `tenant_config` 表：gateway_mode/fast/quality base_url/api_key_ref=环境变量名引用/rate_limit_rps；种子默认 rule_stand_in+rps=5）+ mock OpenAI 兼容端点 `scripts/mock_model_server.py`（标准库、仅 127.0.0.1:8001、零 key 零真实出站、确定性 usage）+ model 模式经 LiteLLM 1.109.1 调用租户端点生成**仅 resolved 答案**（判定仍由规则 judge 承担，非 resolved 不调模型）+ 降级链 fast→quality→rule_stand_in（decide_chain 纯函数；degraded=true+原因码 trace 留痕不静默；key 未设 reason=key_ref_unset）+ 租户级滑动窗口限流（429 E_RATE_LIMIT，计数独立、429 无审计/trace）+ 成本归因 `logs/calls.jsonl`（tenant/function/request tag、整数分）+ 报表 `scripts/cost_report.py`（对账误差实测 0% ≤5% 判据）+ 验收 `scripts/accept_gateway.py`（gate.sh 用例 17）。ADR-006 落档（LiteLLM vs One-API 裁决）。**边界：无真模型/无 key 实测（配置槽位就绪，真端点待 key）；路由阈值两档未冻结（阈值表 #6 ⏸ 待 key，M0 曲线→B-S9 复冻）；配置管理无端点/UI（Demo 直改 platform.db）；单价表为合成演示值；限流窗口=1 秒滑动窗（进程内存，重启即清）；计费不动（F-08 口径不变）** | 真模型=待 key（B-S6/M0）；路由阈值冻结=B-S9；配置端点=后续切片按需 |
| F-03 知识管道 | **已实现（Demo 薄层）** | 版本链/发布态/分块/检索/权限谓词 ✓（B-S5）：`base/knowledge/store.py`（三表+FTS5 虚表、draft→published→deprecated 状态机穷举、版本链追加不改写、KB-ID 契约 §1 C04）、`base/knowledge/chunk.py`（FAQ Q/A 对、政策条款切分冻结样本）、`base/knowledge/search.py`（RETRIEVAL_IMPL=jieba——M0 ADR-004 冻结结论 ①b FTS5+jieba 预分词，单语句 MATCH+published 谓词 JOIN，bm25+确定性 tie-break）、pack 驱动生成器 `scripts/gen_data.py`（seed=20261114，20 商品/50 订单/知识种子 35 published+1 draft+1 deprecated，前 3 项逐字冻结）、七端点 `apps/service/main.py`（C02 RBAC 加行 knowledge:manage/search）+ CSV 批量导入（部分成功语义）+ `scripts/accept_knowledge.py`（gate.sh 用例 18）。**边界：无 OCR 解析层/无同义词归一/知识操作未写审计常规行/管理无 UI**；引用溯源接对话=B-S6 | 同义词归一/解析层/审计接入=后续切片；A 行业化=A-S2（同栈复用 ADR-004） |
| F-04 评测 Harness | **已实现（Demo 口径：G2 回归库+黄金集消费机制）** | G2 仿真回归库（60 条合成用例+期望快照+带鉴权重放，gate 第 14 项）+ **B-S9 黄金集消费机制（base/eval/golden.py：GOLDEN_PATH 仓库外私藏指针/缺文件机制挂起/三态比对/手写 Cohen's kappa/分歧 case_id 定位）+ run_eval --golden 黄金集模式 + Badcase 闭环（base/eval/badcase.py：归因四类/c-blk-005 首条入库）**；**边界：#8 kappa 挂起——G-B100 标注列空（用户标注 12–20h 属 B M3 人力，机制就绪≠标注就绪），挂起如实输出不填估计值；judge 一致率报告接同一机制待标注后出数；黄金集/私藏验收集不进仓库（E4）** | kappa 冻结=G-B100 两遍标注+仲裁完成后（阈值表 #8） |
| F-05 安全三节 | **已实现（Demo 最小集）** | 数值溯源/PII 薄层/注入标记+引用隔离 ✓（B-S5，C01 自研薄层改判：Presidio/LLM Guard 仅生产设计参考不引入）：`base/security/validate.py`（数值 token 全溯源，chat 出口 `finalize_answer` 校验失败=答案降级 fallback 不静默——计量/判定/审计语义不变）、`base/security/mask.py`（四模式常量表：手机号/身份证 GB11643 校验/银行卡 13–19 位+Luhn/邮箱；内容原文入库、出口脱敏）、`base/security/patterns.py`（三类中文注入模式；标记不阻断入库、flag 随引用返回）+ 注入对抗集 `data/synthetic/injection_knowledge_cases.json`（7 条，拦截率 100%）+ 结构断言（知识链路不 import judge）。**边界：模式表覆盖有限/无模型态防护——真模型注入防护随 B-S6 深化** | Presidio/LLM Guard=生产设计；模型态=B-S6 |
| F-06 可观测审计 | **已实现（Demo 薄层）** | 请求号全链路串联=trace span 串联真实化（B-S3）：`base/audit/trace.py` + `logs/trace.jsonl`（契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02 形状：主 span 投影与审计 step 序列逐元素相等；judge 子 span 判定依据回溯=四级命中明细 hit/keyword/intent + `pack_version`；gateway 子 span 成本归因骨架 usage/cost 恒 null）+ denied 路径审计/trace 双写（两侧 request_id 集合相等）+ trace 查询端点 `GET /api/trace/{request_id}`（dashboard:view、本租户限定、404 存在性不泄漏）+ 对账 `scripts/verify_traces.py`（含篡改反向红）+ `scripts/accept_observability.py`（gate.sh 用例 16）+ jsonl 审计 `base/audit/log.py`（append-only，成功每请求 3 行；401/403/跨租户拒绝各 +1 行 `denied`）+ 审计包导出 `scripts/export_audit.py` 与离线复算 `scripts/verify_export.py`（G3）。**边界：无 Langfuse（C01 改判：仅生产设计参考，生产可换）；无哈希链（Demo 口径=append-only+对账）；无告警；"检索片段+模型调用"回溯：检索待 F-03（B M2/B-S5）、模型调用回溯与 usage/cost 填实已由 B-S4 落地（gateway 子 span 填实 model/usage/cost_cents/degraded），检索片段回溯待 F-03；工具调用/人工覆写字段 not_present_in_demo** | 检索片段回溯=F-03（B M2/B-S5）；哈希链/告警=生产设计 |
| F-07 工作流引擎 | **已实现（Demo 薄层：售后状态机+审批分离）** | B-S8：售后状态机 reducer（base/workflow/closure.py 纯函数+穷举测试+时钟注入零系统取时）+ 24h 重开回滚（billable_events 回滚/request_id 粒度/recompute exclude_requests 对账误差 0）+ reopen 端点 + 审批分离（base/workflow/approval.py：admin:approve 仅 admin+svc 机制级硬拒+绑定校验 initiator 缺失 fail closed+自批自签 403 denied 审计）+ 交接单/SLA（base/workflow/handoff.py：escalated handoffs 行+sla_breach 审计）；自动退款执行器（base/orders/refund_executor.py ≤100 元 demo 记账口径/五路/审计 step=refund）。**边界：无低代码编排/无模板版本化/角色化 Agent 编排=FR-A18/F-07（M4）；chat 判定路径已接线退款执行器（M3 补充任务包 T01/D9：resolved+intent=refund→execute_refund 话术按结果分支+trace refund 主 span+超限不进执行器 100% 转人工；判定四级铁律/安全层零触碰，B-S6 交付不变）** | 低代码编排/多 Agent 编排=M4+ |
| F-08 计费内核 | **桩** | `base/billing/meter.py` 仅 resolved 计数入 billable_events；**无席位/无阶梯/无重开回滚/不收费** | B M4（回滚 M3） |
| F-09 POC 工作台 | 未做 | `base/poc/__init__.py` 占位 | B M2 |
| F-10 模板市场 | 未做 | `base/packs/__init__.py` 占位 | P1 |
| F-11 培训包生成 | 未做 | 未开工 | P1 |
| F-12 私有化打包 | 未做 | `base/deploy/__init__.py` 占位；无 Docker Compose | A M5 |
| F-13 场景包与扩展点 | **已实现（Demo 薄层）** | pack schema v1 校验器 `base/packs/schema.py`（标准槽位+可选合规词表/评测集指针/扩展点占位，违规报首个违例字段拒载）、加载器 `base/packs/loader.py`（schema→platform 校验 E6 错装拒载→返回 pack；judge.load_pack 薄委托签名不变，apps 层取包一律经 loader）、多包注册与租户选择（`base/packs/registry.json` id→路径登记 + tenant_config.pack_id 列，chat 端点按 principal 租户 pack_id 加载，演示口径=直改库切换）、retail 包迁移 v1.1.0（判定逐字零回归）、**F-13 验收题（B 侧单考机器判据）**：新增 digital3c 包（`apps/service/packs/digital3c.json`@1.0.0，config-only）+ 种子数据文件 → 只加包与数据，控制面 manifest 哈希不变，loader 可载、切包后功能可跑（正向+反向）——`scripts/accept_scenepack.py`（gate.sh 用例 19）。**边界：扩展点三槽位（documents_adapter/cost_model/approval_chain）仅占位透传无实现；单产品单考（B 侧），异构补验（跨境/导购包）=B M5 前置检查项；无热更新/无管理 UI/无模板市场**；A 侧包=A-S2/M4，A M0 config-only 薄场景正式化未做（登记未定项） | 扩展点实现：文档适配器=A-S2、成本模型=A-S4、审批链=B-S8；模板市场=F-10（P1） |

## 平台 B：FR-B01..B17

| 功能 | 状态 | 一句实况 | 真实化于 |
|---|---|---|---|
| FR-B01 多渠道接入 | **已实现（Demo 单渠道，widget 鉴权化）** | 原生 JS Web widget（`apps/service/static/widget.html/js`）：登录表单+token 内存保持+全 fetch 带 Bearer+401/403 显示包络 message；**仅单渠道，无公众号/平台 API** | 其余渠道=后续切片 |
| FR-B02 租户知识接入 | **已实现（Demo 薄层）** | 知识导入/版本链/发布态/检索/CSV 批量导入（B-S5，详见 F-03 行）；知识消费对话回答=B-S6 | 知识端点不写审计常规行（specs 范围注记） |
| FR-B03 意图路由 | **已实现（Demo 口径，B-S6 三段式）** | 三段式路由器 `base/dialogue/router.py`（FAQ 直答/RAG 检索/task+低置信兜底）：安全层（escalation/block，规则，模型零参与）先于路由；task/兜底走既有四级判定链路语义零改动；mode=model 经网关三分类（弱信号才调，强信号规则短路，fast→quality→规则降级留痕）；mode=rule_stand_in 离线规则版（非模型判定，铁律 9）。路由评测 #9 实测 100%（可比 n=52；rule 口径与真模型口径双记：model 口径经 key 轨 T08 同款转发器实测 100%、模型实际定段 3 条弱信号，deepseek-chat/reasoner，provisional） | 路由阈值 #9 B-S9 黄金集复冻；真模型路由按 key 轨既验证方式（转发器）实测，实验租户配置已复原 match=True |
| FR-B04 智能客服对话 | **已实现（Demo 口径，B-S6）** | 带依据回答：FAQ chunk 引用渲染+citations（doc_id/version/seq）；RAG model 版=模型基于片段生成（prompt 禁止新增数字）+规则版降级；数字核验 `base/orders/service.py`（verify_order/verify_product 纯函数，核验服务返回 ∪ 检索片段 ∪ 模板常量喂 validate_numbers sources_extra，模型生成数字禁止出现在答案——validate 失败即降级 fallback）；订单不存在=「未查到该订单」不编造。数字一致率 100%（评测集口径，Demo=合成回放替代）。**边界：生产抽检口径（每周抽检 ≥5% 会话数字类全量比对源系统）=设计目标未经验证（PRD-B 验收分级）；多轮上下文/流式未做** | 生产抽检口径待真实运营补验；多轮/流式=后续切片 |
| FR-B05 工单办结闭环 | **已实现（Demo 口径）** | 四级判定（B-S6）+ **B-S8 售后状态机（受理/核验/处理/办结/重开，穷举测试）+ 24h 重开回滚（办结计数回滚误差 0，23h59m/24h01m 边界）+ 自动退款执行器（≤10000 分自动执行/失败回滚+disputed/幂等防刷/超限 100% 转人工）**；拦截词命中转人工不计费（切片 1 检查 3b）。**边界：chat 判定路径已接线执行器（M3 补充任务包 D9/C04；生产抽检口径=设计目标未经验证，PRD-B 验收分级）；真实订单 API 未接（FR-B04 生产口径）；demo 退款=租户库 refunds 表记账非真实支付；退款上限租户配置化未做（生产口径，≤100 元为平台写死上限，CHANGE-PLAN-M3-ADJ-v1 C04 边界登记）** | 生产口径=M4 按需 |
| **自动退款/改单等写操作** | **执行器模块+chat 判定路径接线=已实现（B-S8/M3 + M3 补充任务包 T01/D9，2026-11-15）** | chat 退款请求 runtime 级走执行器（授权链=CHANGE-PLAN-M3-ADJ-v1 C04+proposal D1 用户拍板=A）：话术与执行结果分支一致（成功=登记完成口径+审计 4 行 received→judged→refund→metered+trace refund 主 span 投影对账；失败=refunds rolled_back+disputes 入队+已转人工核对口径；幂等=明示已登记过+零新写入；超限=judged escalated+escalation_reason=超权限+零 refund 事件不进执行器）；retail 包 1.2.0（refund 模板去桩句+话术分支字段）。**演示口径不变：demo 退款=租户库 refunds 表记账，非真实支付** | expected.json 9 条退款用例期望=执行结果话术（D1=A 授权；c-edg-004 为授权文本计数遗漏同性质申报） |
| FR-B06 转人工 SLA 与兜底 | **已实现（Demo 口径）** | escalated 话术兜底（B-S6）+ **B-S8 转人工交接单（handoffs 表：会话摘要截断+判定依据=pack hits）+ SLA 超时审计事件（24h 常量注入 now，sla_breach detail 形状登记契约 §6）**。**边界：无排队机制（Demo 单会话直转）；SLA 告警=审计事件无主动通知；触发条件配置化未做（包内关键词级）** | 排队/配置化=M4 按需 |
| FR-B07 会话评测 Harness | **已实现（Demo 口径：机制层）** | G2 回归库 60 条（gate 第 14 项）+ **B-S9 黄金集消费机制（三态判定 vs 标注比对/kappa 计算/分歧 case_id 定位）+ Badcase 闭环（归因四类+证据链接，c-blk-005 首条）+ run_eval --golden**。**边界：#8 kappa 挂起（标注列空，同人隔时重标协议待执行——用户人力 12–20h，报告将如实标注标注方式不称人工双标）；judge 协议三方对齐（judge vs 规则 vs 标注）接同一机制待标注后出数；无 CI（判据=本地 gate.sh）** | kappa 出数=G-B100 标注+仲裁完成（阈值表 #8） |
| FR-B08 租户看板与对账 | **桩** | 服务端渲染看板（`apps/service/main.py` render_dashboard），按登录租户单行渲染（`dashboard:view` 鉴权，HTML 不含他租户数据），三态计数与审计日志同源；**手写模板非 Superset** | B M4 |
| FR-B09 席位+用量+按办结计费 | **桩** | 席位薄层已落地（并发有效人类 token 上限，tenant 级 seat_limit，`base/tenants/auth.py` `check_seats`）；计费仍仅 billable_events 计数（只计量不收费）；**无阶梯定价/无订阅产品化/无对账单导出** | B M4（FR-B09 产品化） |
| FR-B10 影子模式 | 未做 | 未开工 | B M3 |
| FR-B11 导购推荐 | 未做 | 未开工 | P1 |
| FR-B12 营销内容生成 | 未做 | 未开工 | P1 |
| FR-B13 A/B 实验 | 未做 | 未开工 | P1 |
| FR-B14 跨境多语言模板 | 未做 | 未开工 | M6 |
| FR-B15 租户健康分/NPS | 未做 | 未开工 | P1 |
| FR-B16 语音客服 | 未做 | 未开工（另行立项） | P2 |
| FR-B17 数字员工·客服小组 | 未做 | 未开工 | P1 设计 |
| **生产加固边界声明** | **未做（Demo 边界）** | 鉴权/RBAC/席位/租户作用域已按 Demo 薄层落地（切片 2）；**token 明文存库、无 HTTPS、无 CSRF、密码与 secret 为固定合成演示值**——生产禁用，生产换 Keycloak/OIDC+哈希存储+传输加密 | 生产设计（引用复用清单 F-01 口径） |
| **无真模型声明** | **未做** | 全链路规则替身，`非模型判定`（切片 1 范围） | B-S4（待 key） |
| **无真办结口径声明** | **未做** | resolved=规则替身命中意图并计数，**非产品三态"已解决"**（无 24h 重开验证） | M3/B-S8 |

## 平台 A：FactoryAgent（全部未做）

| 功能 | 状态 | 一句实况 |
|---|---|---|
| FR-A01..A18 | **未做** | A 产品零代码；A-S0 选型 spike 与本仓库无代码关联（spike-m0 为封存证据）；A 全线自 B M4 底座 v1.0 冻结后起算 |

## 门禁批次 G1–G3（specs/gates-g1-g3，2026-11-15 落地）

| 项 | 状态 | 一句实况 |
|---|---|---|
| G1 统一门禁 | **已落地（Demo 口径）** | `scripts/gate.sh` 用例 1–13（pytest 全量/无 skip/合成标注/无 key/黄金集 deny/包混装/验收脚本/依赖锁定/无出站/控制面哈希/CI 同脚本/防削弱基线/消费者契约）+ pre-commit hook；反向验证 12 红+1 N/A（specs/gates-g1-g3/RETURN-g1.md）。**边界：CI workflow 结构落地但未实际运行（无远端，推送后生效）；工具层黄金集 deny 无载体未做（仅 git 层双保险）** |
| G2 仿真回归库 | **已落地（F-04 最小版）** | `data/eval` 60 条合成用例（gen_eval_set.py 固定种子，design §8 矩阵）+ expected.json 整串快照 + `scripts/run_eval.py` 带鉴权重放（60/60），gate.sh 第 14 项；反向验证 NEG-14。**边界："变更后自动全量重跑"的 Demo 形态=门禁常跑全量，文件级增量触发器不做；数据分层规则（将来私藏数据只跑本地）登记于 data/eval/README.md 未实现拆分** |
| G3 审计包导出与越权闸 | **已落地（F-06 Demo 口径）** | `scripts/export_audit.py`（--tenant 必填/--session 可选）+ `scripts/verify_export.py`（离线复算四项，仅标准库不依赖仓库模块）+ `docs/retention-policy.md` + pen_test_tenant 纳入 gate.sh 第 15 项；反向验证 NEG-15 与篡改导出包复算红。**边界：无哈希链（Demo 口径=append-only+对账）；答案文本未持久化，导出时按包快照重算（manifest 如实标注）；留存 ≥6 个月为策略文档承诺，无自动清理执行** |
