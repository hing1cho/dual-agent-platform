# Specs — M4 合并批次 行为规格（WHEN-THEN）

### S1 计费计量（T-S10，B-S10/F-08/FR-B09）
- WHEN 会话判定 resolved 且经防刷（同 request 唯一）
  THEN 计量事件入表（event_type=resolution，**billing_id=BE-<uuid 前 12 位>**，契约 §1 生效）；escalated/unresolved/影子模式（shadow_mode=1）一律不计量。
- WHEN 对"可计费数"做重算（纯函数，注入 now）
  THEN 可计费=计量行存在 ∧ 未被重开回滚 ∧ created_at+24h≤now；重开回滚的 request 不计；**可计费数（重算）=计量表认账行数 误差 0**（#13 对账口径）。
- WHEN 租户请求月度对账单（GET /api/billing/statement?month=YYYY-MM，dashboard:view）
  THEN 逐条 CSV 导出（BE id/session/request/判定 ts/24h 认账时点/状态 billable|pending_24h|rolled_back|disputed）+ 月度汇总；他租户 404 存在性不泄漏；disputed 通道=disputes 表状态列入对账单。
- WHEN 租户配置阶梯定价（tenant_config 新列 pricing_tiers JSON：会话量阶梯单价）
  THEN 对账单汇总按阶梯计价渲染（demo 只计价不收费）；影子期（shadow_mode=1）零计量=免费策略落地。

### S2 看板（T-S11，B-S11/FR-B08）
- WHEN 打开 /dashboard
  THEN 在既有六计数外新增：自动办结率（resolved/判定总数，带分母）、转人工率（escalated/判定总数）、会话量、首响时长中位（received→judged ts 差）、**转人工原因分布**（judged detail.escalation_reason 四类分组）；全部由审计/业务库重算推导，**看板数=重算数**；CSAT=口径文档标注"demo 无采集机制"（D4=A）。
- WHEN 请求指标口径文档（/api/dashboard/metrics 或 dashboard 页内说明）
  THEN 每指标带定义/分母/窗口/合成标注（FR-B08 验收）。
- WHEN ADR-007 评估（Superset 引入成本：依赖数/部署体积/断网打包复杂度）
  THEN 按预设裁决规则出记录（显著变重→薄层延续）；命中规则即闭 ADR。

### S3 影子模式（T-S12，B-S12/FR-B10）
- WHEN 租户 shadow_mode=1 运行 chat
  THEN 响应体 `"shadow": true` 且 answer 明示"影子建议（不对外发送）"；**零计量**（影子期免费）；零对外发送=demo 口径（无真实外发通道+响应标注，诚实矩阵）。
- WHEN 生成影子报告（scripts/shadow_report.py 回放仿真库）
  THEN 反事实统计：自动解决率（判定 resolved 占比）/误判率（判定≠期望占比，期望=仿真库标注）→ 对照正式期办结率 → 输出"是否达标"建议（达标阈值=tenant_config.shadow_threshold 可配）；报告合成标注+分母。
- WHEN 切正式（POST /api/shadow/promote，管理员）
  THEN 仅 admin 角色可确认（RBAC 加行 shadow:promote，授权=本 spec）；svc/agent/viewer 403+denied 审计；自批自签拦截（F-07 双防线）；切换写审计事件。

### S4 仿真库+变更触发回归（T06–T07，C04 强制消费，B-S12 前置）
- WHEN 仿真库台账建立（data/eval/ SIMLIB_MANIFEST）
  THEN 总条数 ≥50 断言（既有 60+AI 边缘场景），每条 synthetic=1、带 expected_status（回放可比对）。
- WHEN AI 边缘场景生成（D1=A：真模型；D1=B：规则模板）
  THEN 新增 ≥10 条边缘样例（改写对抗/边界问法），全部合成标注+逐条留痕；无 key=规则兜底如实登记。
- WHEN 流程（判定/路由代码）/知识/阈值/场景包 任一变更
  THEN 变更触发台账记录四类状态哈希+变更时间+触发回归结果（可比对）；**发布闸：台账缺本次回归记录 → gate 新用例 FAIL**（回归红不许发布，F-04 验收）。

### S5 周报导出（T08，C04/幕 9.6）
- WHEN 生成周报（scripts/export_weekly_report.py）
  THEN badcases 库聚合（归因四类计数+逐条 case_id/证据链接）+知识缺口清单 → exports/weekly_report_<ISO周>.md（合成标注首行）；一条命令可复现。

### S6 底座 v1.0 冻结闸门（T10）
- WHEN M4 出口
  THEN base/__init__.py `__version__="1.0.0"`（semver 打版）；消费者契约测试套件全绿（A 侧=形态就绪如实标注，A M1 起实代码）；底座 v1.0 冻结记录文档（semver/内容清单/契约测试证据/**F-13 单考+补验承诺**逐字——B 侧零售包单考通过，第二场景包异构补验=B M5 前置）。

### S7 文本同步批（T12）
- A3 FR-B07 行"无 CI"歧义指针化；A4 expected.json 末尾换行；验收剧本幕 9 注记（影子落地态）；复用清单 F-04 行状态同步；lab 建议区 1/2 条同步；IMPLEMENTATION_STATUS 大更新（F-08/FR-B08/09/10 行+CSAT 口径+A1 口径澄清（D3=A））。

### S8 通用
- pytest 全量+gate **24 项**+七验收+run_eval 零回归 ×2；manifest/protected 随任务重算（批次级授权，M3 D3 先例）；时钟注入 grep 维持（新增计费/影子模块零 datetime.now——24h 窗/时延统计全部注入 now）；零 datetime.now 口径与 A8 修复不冲突（A8=adapter 显式化非时钟重构，D2=B 时装配层豁免维持）。
