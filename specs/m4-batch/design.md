# Design — M4 合并批次技术设计

> 依赖白名单：零新增第三方依赖（ADR-007 若判薄层；AI 边缘场景用既有 litellm/deepseek 通路）。时钟注入铁律全程生效（契约 §3）；**D2=B 时端到端可替换时钟继续挂起生产口径**（诚实矩阵标注，装配层取钟豁免维持）。

## 1. 计费计量（base/billing/meter.py + apps/service/recompute.py 扩展）

- **BE- 事件 ID**（契约 §1 替换点）：billable_events 加列 `billing_id TEXT`（只增列，ALTER TABLE 迁移函数+幂等）；record_event 生成 `BE-<uuid4.hex[:12]>`；自增 PK 保留（兼容既有行）。断言影响面：test_meter 行形状断言更新（proposal 盘点）。
- **可计费重算器**（纯函数，apps/service/recompute.py 扩展 `billable_count(audit_path, tenant_id, now, reopen_rolled_back=None)`）：可计费=judged resolved（tenant 匹配）∧ request 不在重开回滚集合 ∧ 该 request 计量行 created_at+24h≤now。24h 口径=**严格 ≥**（与 M3 23h59m/24h00m 边界同构）。注入 now（契约 §3）；防刷=计量表 request_id 唯一（UNIQUE 索引，迁移幂等）。对账=重算数 vs 计量表认账行数 **误差 0**（PRD-B FR-B09 收紧口径，F-08 ≤1% 平台加严）。
- **对账单**：端点 GET /api/billing/statement?month=YYYY-MM（dashboard:view）；月度窗口=自然月（design 决策）；CSV 逐条（BE id/session_id/request_id/判定 ts/计量 created_at/24h 认账时点/状态）+状态机：billable（已认账）/pending_24h（未到期）/rolled_back（重开回滚）/disputed（disputes 表关联）；汇总=阶梯计价（pricing_tiers JSON：[{"up_to":N,"unit_cents":X}]，超额档递减；demo 只计价不收费）；他租户=404 存在性不泄漏（既有口径）；响应含合成标注字段。
- **影子期免费**：chat 链 shadow_mode=1 时 record_event 前拦截（零计量）；对账单月度含影子期说明行。

## 2. 看板（apps/service/templates/dashboard.html + main.py render_dashboard）

- 新增块（服务端渲染，string.Template 延续，不引模板引擎——ADR-007 裁决记录落 demo/docs/adr/ADR-007-看板.md：Superset 依赖数/部署体积/断网打包评估→预设规则命中即薄层延续，预期裁决记录化）：自动办结率/转人工率（judged 统计推导，带分母）、会话量、首响时长中位（audit received→judged ts 差中位，注入 now 不需要——统计量非时效判定，取审计 ts 差值纯计算）、**转人工原因分布**（judged detail.escalation_reason 四类分组计数）。
- 指标口径文档：/api/dashboard/metrics（dashboard:view）返回每指标 {definition, denominator, window, source}+合成标注；dashboard 页内同源渲染。
- **看板数=重算数**：新 accept_dashboard 检查=页面渲染值 vs 独立重算逐项相等；检查 8 跨租户 absence 扩展（对账单端点他租户 404+响应零他租户字符串）。
- 断言影响面：accept_skeleton 检查 5 精确行断言更新为含新列的严格化版本（值=审计重算推导，仍逐字节精确）。

## 3. 影子模式（base/workflow/shadow.py 新模块 + main.py 端点）

- **开关**：tenant_config 加列 shadow_mode INTEGER DEFAULT 0 + shadow_threshold REAL DEFAULT 0.8（只增列，迁移幂等）；chat 链 shadow_mode=1 → 响应体 `"shadow": true`、answer 前缀"影子建议（不对外发送，合成演示数据）"、**零计量**；缺省 0=既有行为逐字（eval 60 条不受影响）。
- **影子报告**：scripts/shadow_report.py（stdlib）回放 data/eval/sessions.json 全库（复用 run_eval 回放形态但离线判定不经 HTTP——直接 judge() 调用？NO——影子=走完整 chat 链路 dry-run；离线复演=TestClient 禁用→起服务回放（run_eval 模式）但**响应不入 messages/不计量**）。反事实统计：自动解决率=判定 resolved 占比；误判率=判定≠expected_status 占比（分母=全库）；对照正式期办结率=当前审计 judged 统计；达标建议=自动解决率≥shadow_threshold 且误判率≤(1-threshold)（口径写入报告）；输出 exports/shadow_report_<date>.md（合成标注+分母+n）。零计量保证：回放走独立租户库副本/或直接影子租户（shadow_mode=1 零计量天然成立）。
- **切正式**：POST /api/shadow/promote（RBAC 新 action `shadow:promote`，仅 admin——RBAC 加行授权=本 spec；svc 机制级硬拒延续）；前置=影子报告存在且达标；确认写审计（step=responded 形状外? 新 step=**shadow_promoted** detail={"tenant_id","threshold","report"}——**契约 §6 加 step 登记**（schema 演进=加 step，design 登记+契约文档同步）；自批自签拦截（发起≠确认——单管理员 demo 口径=发起主体=系统报告、确认主体=admin，绑定校验沿用 approval 模块双防线）。**zero 对外发送**：demo 无真实外发通道+响应标注（诚实矩阵）。
- **RBAC 矩阵更新**：test_rbac 4 主体×7 动作（+shadow:promote）。

## 4. 仿真库+变更触发（C04，B-S12 前置）

- **AI 边缘场景生成器**（D1=A）scripts/gen_ai_edge_cases.py：DeepSeek 双档对既有 60 条做对抗改写/边界问法扩展 ≥10 条（temperature 与口径写入脚本；judge 口径=#14 C1 同款 system+temperature=0 用于自校验产出可判定性）；每条 {case_id:"c-ai-###", text, expected_status, rationale, synthetic:1}；产出 data/eval/ai_edge_cases.json+追加进 sessions 聚合视图（**run_eval 60 条主库零改动**——AI 边缘库独立文件+台账合并计数；run_eval --simlib 参数跑全库? 主口径不变：eval 60 条=gate 用例 14；仿真库全量=新用例 24 shadow acceptance 内跑含 AI 边缘的全库回放）。D1=B：规则模板生成器（改写规则表+模板拼装，可复现）。
- **SIMLIB 台账**：data/eval/SIMLIB_MANIFEST.json {total, sources:{g2:60, ai_edge:N}, generated_at, synthetic:1}；断言 total≥50。
- **变更触发回归机制**：scripts/check_change_trigger.py——四类状态哈希（流程=judge.py+router.py+main.py 判定段哈希聚合；知识=knowledge_docs 版本聚合（runtime 查询）+knowledge_manifest 哈希；阈值=阈值基线表文件哈希；场景包=pack 文件哈希聚合）→ 与 data/eval/.last_regression_state.json（上次全量回归快照，由 run_eval 成功后写入）比对：不一致→FAIL 并输出差异类别（"变更触发回归：X 类变更，须先跑全量回归"）；run_eval 成功路径追加写快照（含四类哈希+时间戳+回归结果 PASS）。发布闸语义：gate 用例=check_change_trigger（run_eval 在 gate 内先行必绿→快照恒新→恒绿；闸的真实价值=台账留痕+独立跑 gate 片段时防跳过）+报告可比对（快照链）。

## 5. 周报导出（scripts/export_weekly_report.py，stdlib）

badcases.db（表结构 B-S9）聚合：归因四类计数+本周新增（created_at 窗口注入）+知识缺口清单（attribution=知识缺口的 case_id+evidence 链接）→ exports/weekly_report_<YYYY-Www>.md（首行合成标注）；一条命令；不触 demo 检查。

## 6. 底座 v1.0 冻结（T10）

- base/__init__.py `__version__ = "1.0.0"`（semver；升级=变更单+消费者契约测试）。
- 冻结记录 docs/plan/底座v1.0冻结记录.md：semver/内容清单（F-01..F-13 逐行现状指针=诚实矩阵）/消费者契约测试全绿证据（tests/contract/ pytest）/A 侧形态就绪声明（A M1 起实代码）/F-13 时序注记逐字（单考+补验承诺：B 侧零售包单考，第二场景包异构补验=B M5 前置）。
- tests/contract/ 套件核对：base_schema 常量=契约 §2/§6 现状（七例+judged 条件字段+refund/sla_breach 已入）；consumer_a/b 全绿。

## 7. A8 修复（T11）

closure.py:88 datetime adapter DeprecationWarning ×4 → 显式 `date_string` 绑定（sqlite3.register_adapter 或参数预转 ISO 字符串）；断言零改动；pytest warnings 4→0。

## 8. 测试策略与门禁

- TDD：计费重算（24h 窗边界 23h59m/24h00m 注入 now/重开回滚/防刷/阶梯计价）、对账单端点（含跨租户 404）、影子（零计量/标注/切正式 RBAC 全组合）、变更触发（哈希变化→FAIL/回归后→PASS）、周报导出、仿真库台账断言。
- 新验收脚本 ×3：accept_billing.py（S1 逐条）/accept_dashboard.py（S2+ADR-007 记录核对）/accept_shadow.py（S3+S4 台账+发布闸）→ gate 用例 22/23/24（gate.sh+G1-gate用例清单.md 授权=本 spec，M3 T11 先例；两文件 protected 重算）。
- 门禁增量后 gate 24 项；EXPECTED_CHECKS 各脚本自断言；check_network 白名单新增脚本登记（0007 判定式：同类先例∧只增∧可回滚∧RETURN 申报）。
- 全量回归 ×2+run_eval 零回归 ×2（shadow 缺省 0 保证）；accept_skeleton 检查 5/8 严格化更新随 T04（授权=本 spec+盘点清单）。

## 10. 端到端可替换时钟（D2=A，A5 采纳；T11）

- **base/clock.py（新增，唯一取钟点）**：`now() -> datetime`——env `CLOCK_SOURCE`（缺省 real；=fixed 时读 `CLOCK_FIXED_TS` ISO 字符串，解析失败=启动即错 fail closed）；业务层既有注入参数零改动（reducer/执行器/交接单不变）。
- **装配层收拢**：main.py 全部 datetime.now() 调用点（_now_ts/会话与消息时间戳/reopen/approve/退款接线/对账单端点）改调 clock.now()；grep 口径=四个业务目录（workflow/orders/eval/billing）零 datetime.now **维持不变**，base/clock.py=时钟源边界（不在 grep 目录内，地位同装配层豁免但集中单点；设计注释载明）。
- **测试价值**：pytest/验收以 env 固定钟端到端可复现（审计取证用）；real 缺省=既有行为逐字（run_eval/七验收零回归）。
- 断言影响面：无既有断言变化（ts 值 real 模式不变）；新测试=固定钟端到端（reopen 窗/对账 24h 窗跨真昼边界用固定钟演示）。

## 9. 任务序列

T00 同步+前置核验；T01–T03 计费（BE- ID/重算器/对账单，TDD a/b）；T04 看板+ADR-007；T05 影子开关+chat 标注；T06 仿真库 AI 边缘+台账（D1）；T07 变更触发台账；T08 周报导出；T09 影子报告+切正式；T10 底座 v1.0 冻结；T11 A8 修复；T12 文本同步批；T13 诚实矩阵+门禁基线（gate 24）——终态序列以 tasks.md 为准（D2=A 增 T11 可替换时钟，A8/文本/门禁/终态顺延至 T12–T15；M4 签收建议区③指针化修复）。~15 任务，预估与 M3 批次同量级。
