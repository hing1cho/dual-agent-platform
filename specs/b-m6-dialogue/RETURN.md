# RETURN — B M2 切片 6：对话真实化（FR-B03/04，B-S6）执行报告

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径，不声称生产效果。规则路由判定为非模型判定；真模型口径经 key 轨既验证转发器实测，provisional。

日期：2026-11-15 ｜ 执行：独立执行 agent（本会话）｜ 状态：T00–T09 全部完成，交审计
分支：main（单会话排他，PLAYBOOK §9）；每任务一 commit，见下表。

## 一、逐任务证据

| 任务 | commit | 验证命令与结果 |
|---|---|---|
| T00 文档同步与基线 | `14ef931` | spec 四件+指令对入仓；总汇权威源按 0006 规则回写后整份覆盖副本；AGENTS 阶段段替换；基线 `bash scripts/gate.sh` → **ALL PASS（19 项用例）** |
| T01a 订单服务测试先行 | `3c8d17c` 前 | `pytest tests/test_orders_service.py` → **红**（ModuleNotFoundError: base.orders，10 用例） |
| T01b 订单服务实现 | `3c8d17c` | 绿 10/10；全量 pytest 290 passed 补证（首跑 1 FAIL=test_degrade 瞬时伪影，单独复跑 1 passed，全文见 §五-2） |
| T02a 路由器测试先行 | `98c0a18` | 红（base.dialogue 不存在，20 用例冻结规则路由/模型分类/降级链口径） |
| T02b 路由器实现 | `c5b6b4c` | `pytest tests/test_dialogue_router.py` 绿 18/18；gateway 加 `model_generate`+system/temperature/function 只增参数；search 加 `allow_or_fallback` 只增参数（默认 True=既有行为逐字节不变） |
| T02b-补充 | `e43f81a` | T02b 提交漏 add 的测试绿态修正与 router 联调扩展补交（偏差 D4 申报） |
| T03a 安全层测试先行 | `8e828f4` | 红（safety_check 不存在，7 用例） |
| T03b 安全层前置+重构 | `ad553ee` | 绿 7/7；`apps/service/judge.py` 新增 `safety_check`（规则实现，模型零参与）；main.py 判定路径重构（design §4）；judged trace 主 span 加字段 `segment`（契约 §6）；审计 3 行不变式零改动 |
| T04a/a2 数字核验测试先行 | `0364eaa`/`9793024` | 红（sources_extra 签名缺失 TypeError ×2 + main 接入 lint + RAG 全溯源/篡改降级用例） |
| T04b 数字核验接入 | `2ac565a` | 绿：`validate_numbers` 加 `sources_extra` 可选参数（只增来源、不弱化拒绝）；main finalize 接入 `sources_extra=collect_verification_sources(db)`；23/23 |
| T05 路由评测 | `e2bfa8c` | `scripts/route_eval.py`：**rule 口径 52/52=100.0% ≥90% 判据达标（#9 实测）**；model 对照、数字一致率 100%（n=23） |
| T05-supplement 真端点 model 口径 | `47dfb1e` | 用户派发参数补充（非 spec 变更）：按 key 轨 T08 既验证方式（本地转发器重写模型名转发真端点，demo 网关零改动）→ **真模型口径 52/52=100%，model_decided=3**；实验租户配置复原 match=True + 三验收 11/8/8 全绿取证 |
| T06 一条命令验收 | `6bf4712` | `accept_dialogue.py` **8/8 ×2 一致**（不比 request_id/ts） |
| T07a 既有回归 | `712e36e` | 全量 pytest **321 ×2** + 六验收 **11/8/8/8/8/8** + run_eval **60/60 ×2** 全绿；偏差 D2 修复（见 §三） |
| T07b 诚实矩阵 | `438edfc` | FR-B03/04 行桩→已实现（Demo 口径）+design §8 边界逐条 |
| T08 门禁基线更新 | `f594f21` | gate 用例 20=accept_dialogue；check_network 登记（0007 判定式）；manifest 35 文件（retail_aftersales.json 移出=B-S7 建议区 A 落点，F-13 验收题复跑全绿）；protected 重算 49 文件；gate **ALL PASS（20 项）×3** |
| T09 收尾 | 本 commit | 本报告 + 终态回归 ×2（§四） |

## 二、出口判据对账（tasks T09 出口）

1. **accept_dialogue 8/8 ×2** ✓（检查 1 离线全回归+铁律 9 标注、2 安全层先于路由 model 模式零调用、3 FAQ 直答带引用、4 RAG 数字全溯源+篡改降级、5 订单不存在不编造、6 低置信兜底不计费、7 路由评测 ≥90%、8 数字一致率 100%）。
2. **路由评测 ≥90% 实测** ✓：rule 口径 **100.0%（52/52，可比 n=52，#14 C1 口径：null 期望 8 条不计分母；原始 n=60 双口径并报）**；真模型口径 **100.0%（52/52，model_decided=3）**。→ C04 登记阈值 #9 由计划会话执行（本 agent 不改阈值表）。
3. **数字一致率 100%** ✓（评测集 resolved 快照 n=23 全量比对核验服务口径，offenders=0）。
4. **gate 20 项 ALL PASS** ✓ ×3（用例 20 经 T08 授权）。
5. **既有全验收零回归** ✓（§四）；离线模式铁律 9 标注保留（fallback 文案/规则定段标注逐字）。
6. **安全层模型零参与（结构断言）** ✓：`tests/test_dialogue_safety.py::test_safety_module_never_imports_gateway_or_model`（judge.py 源码无模型通路字样）+ 行为断言（model 模式 block 命中 calls 0 行）。
7. **数字一致率 100% 与安全层结构断言=硬验收** ✓。

## 三、偏差清单（无→写"无"；本切片如下，均已在对应 commit 申报）

- **D1 路由模型调用的强信号短路（设计内裁定，RETURN 申报）**：design §1 model 模式三分类改为级联——意图关键词/ID/检索强信号由规则定段（不调模型），仅弱信号（检索命中未达标）经模型分类。依据：既有 frozen 验收（accept_gateway 检查 2/7）约束 model 模式 task 请求 calls.jsonl 恰 1 行 + test_model_mode_unresolved_skips_model frozen 无调用约束 + F-02 成本归因完整性（分类调用照常落 calls，function=router_classify）。效果与 #6 快档优先建议一致。审计如定性为需 spec 修订，走计划会话。
- **D2 演示 key 值分离**：B-S6 新文件（accept_dialogue/两个新测试）不含 B-S4 固定演示占位串，改用独立演示值 DEMO-KEY-B6——accept_gateway 检查 8 全仓扫中未授权扩 [gateway-check8] 封闭清单；按 0008「打地鼠」教训改派生侧，避免受保护清单第三次扩张。未改任何检查器。
- **D3 manifest 随任务重算**：T02b/T03b/T04b 各自重算 control_plane_manifest（gateway/search/main/judge/validate 均列管文件），授权=T08「manifest/protected 重算」前置执行，先例=B-S7 T04-pre。
- **D4 T02b 提交漏 add**：测试绿态修正与 router 扩展（retrieval_hits/classify_call）遗留在工作区，T02b-补充（e43f81a）补交。0005 规则执行瑕疵，审计可抽查该 commit 内容完整性。
- **D5 瞬时失败（身份已捕获，先于本切片代码存在的 B-S4 frozen 测试伪影）**：`tests/test_gateway.py::test_degrade_all_down_falls_back_to_stand_in` 在全量 pytest 负载下偶发客户端 socket TimeoutError——根因=tests/helpers.post 客户端超时 5s < 网关双档降级链最坏时长（fast/quality 各 5s 模型超时，DEAD 端口拒绝通常即时，负载/首载分词下越过 5s 窗口）。时间线：T01b 期间首现（先于 main.py 重构）、T09 终态两轮各 1 FAIL、猎捕轮 run3 复现并取证；单独复跑与多轮全量均绿。未改任何测试/阈值/超时常量（改=口径变更须用户批准，登记交计划会话裁决）。T08 gate run A 一次 FAIL 同源（tail 截断未留用例行），随后同树连续三次 gate 全量 ALL PASS。
- **D6 RAG 篡改降级取证口径**：mock 端点回复=片段前缀回显，数字天然可溯源，无法构造 E2E 篡改注入；篡改降级以进程内 `finalize_answer`（chat 出口同函数）取证（accept 检查 4b+pytest 用例），E2E 全溯源路径（包邮门槛→99 元→resolved）已覆盖。
- **D7 真端点经转发器**：用户补充指令按 key 轨 T08 既验证方式执行——本地转发器重写 fast/quality→deepseek-chat/deepseek-reasoner 后转发真端点（ADR-006 直连 400 取证在案）；demo 网关模型名契约零改动；实验租户 retail_demo_2 配置实验后复原 match=True。key 只经环境变量与转发器内存，未落任何文件。
- **D8 检索 OR 兜底的分型规则**：规则路由 faq 信号仅 strict-AND（OR 噪声不直答——eval unr 文本零 AND 命中=离线零回归的机器前提）；rag 允许 OR 兜底顶部 policy 达标（rag 召回）。已用 test_dialogue_router 冻结用例固化（含反向：OR 顶部 faq→None、OR 顶部 policy 未达标→None）。

## 四、终态回归（T09，交付树终态）

- 全量 pytest：共 6 轮——**4 轮 321 全绿**；2 轮各 1 瞬时 FAIL（身份与根因见 D5：B-S4 frozen 测试在负载下的客户端超时伪影，非本切片代码路径，未改任何检查）。
- run_eval ×2：60/60 ×2 全 PASS。
- gate.sh（20 项）×3 ALL PASS（T08 期间，终态树）。
- 六验收：accept_skeleton 11/8/8/8/8/8（skeleton/tenant/observability/gateway/knowledge/scenepack）全 PASS（T07a + 复原后复跑取证）。
- 交付树终态：git status clean；T08 commit 后实跑。

## 五、复利候选（交计划会话裁决，本 agent 不落总汇）

1. **frozen 测试与新增机制的边界判定**：接入新判定层前先扫「既有 frozen 断言是否约束新路径的调用计数/行为」（0007 授权面自查的执行时点=设计期，不只提交前）——本切片 D1 的强信号短路即由此推导。
2. **封闭 allowlist 的派生侧规避**（0008 延伸）：新增文件宁可换演示常量也不扩封闭清单——但两套演示值的一致性成本需计划会话评估是否单源化。
3. **管道掩盖退出码**：`pytest | tail` 会吞 rc，0005「红转绿后全量回归」必须用 rc 判定（本切片 T01b 实际发生，靠补证挽回）。
4. **test_degrade 客户端超时窗口**：helpers.post 5s < 网关双档降级链最坏 10s——负载下偶发假红；修复属 E8 口径变更（调大客户端超时或缩模型超时），交计划会话批准后执行（建议进 B-S9 或门禁治理批次）。

## 六、交回

- 待办移交：C04 登记 #9 实测值（rule 100%/真模型 100%，provisional，B-S9 复冻）；审计派发=handoffs/审计指令-b-m6-dialogue.md；签收即 M2 出口达成（B-S5+S6+S7 三片齐）。
- 挂起项：真模型 RAG 回答生成/FAQ 场景的端到端质量评测（本切片仅路由分类走真模型；RAG model 版经 mock 验证机制，真端点回答质量=生产参考，B-S9/评测剧本口径）。
