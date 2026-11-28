# Proposal — FE1 批次：可交互 Web 前端（骨架+B 侧控制台+A 侧控制台+控制面+一键演示动线）

> 日期：2026-11-28 ｜ 状态：spec 起草完成，待用户过目后派发（单开会话执行）
> 授权链：用户 2026-11-28 四项拍板——①技术选型=A（原生 HTML/CSS/vanilla JS 零构建、零 CDN、离线可用）②文件位置=按侧分（`apps/service/static/console/` + `apps/factory/static/console/`，目录对齐铁律 5 场景包不跨产品混装）③控制面与一键演示动线进本批范围④流程=完整切片流程（spec 四件→TDD→审计→签收）。
> 前置事实：总装+审计尾巴收口批已签收（tag `demo-exit` / `protect-tail-signoff`），gate 31 项、accept_final 6/6、pytest 1026、demo 工作树净态（待 T00 复核）。

## 为什么做

后端功能面已完整出口（A/B 双链路全部 HTTP 端点就绪），但前端零散非统一：B 侧仅聊天挂件（widget.html/js，112 行 JS）+ 服务端渲染看板（dashboard.html 32 行）；A 侧有四处 string.Template/内嵌 HTML 薄层（`/factory/api/widget` 内嵌 `_WIDGET_HTML`、ROI `/api/roi/view`（ADR-007）、CPQ 解释页 `explanation/page`、POC `/api/poc/view`）但**无统一控制台**——功能页散落、无导航/无登录壳/RBAC 可见性无 UI 呈现。验收剧本 `docs/plan/验收剧本-v0.2.md` 目前靠 curl 演示。本批给双产品补上"可交互、实现功能"的统一演示控制台，让 demo-exit 后的演示从终端走向浏览器。**既有四处 A 侧 HTML 视图与 B 侧两页=历史件零触碰**（roi.py/cpq.py/poc.py 均在控制面 manifest 登记，改动即触发哈希检查）。

## 范围

1. **B 侧控制台**（ServiceAgent，零售包，`apps/service/static/console/`）：登录（演示账号下拉，沿用 widget 先例）+ 五个功能区——
   - 客服对话台：多轮会话（session_id 续接）、状态徽标（resolved/escalated/unresolved/denied）、citations、回复带 request_id 可点进 trace 视图
   - 知识工作台：文档列表/新建/编辑/publish/deprecate、CSV 导入、检索预览
   - 售后与退款：工单 reopen、退款审批（仅 `admin:approve` 持有者可见按钮）
   - 影子模式：影子流量 promote（仅 `shadow:promote` 持有者可见）
   - 看板：指标卡（/api/dashboard/metrics）+ 账单明细（/api/billing/statement，**响应为 text/csv 三段**，前端解析渲染）+ trace 查看器（spans 时间线渲染，审计不变式 received→judged→metered/responded 可视化）
2. **A 侧控制台**（FactoryAgent，制造包，`apps/factory/static/console/`）：登录 + 五个功能区——
   - 工厂问答：RAG 答案+citations（条件字段：仅 RAG 路径携带，pack 直接命中无 citations 键——渲染按实际字段）、拒答（refused=true+ticket_id）→补录工单入口
   - 知识管道：文档管理（**A 侧无文档列表端点**——列表用 /api/knowledge/search 驱动呈现）、import-batch（rows+dry_run，逐行报告友好展示）、publish 可带 published_processes、补录工单 retest 闭环（数据飞轮可视化）、费率卡版本链查看+publish
   - CPQ 报价：询盘→创建报价→快估（难档 refused 如实呈现）→**签发按钮仅 `quote:approve` 持有者可见——admin 不持 quote:write/quote:approve，发起区与签发按钮对 admin 均隐藏（RBAC 真值核对 2026-11-28）**→解释页（复用既有 `explanation/page` HTML 视图链接）→outcome 回流；team/quote-run（quote:write 发起，approver/admin 发起=403 为后端真值）
   - 设备工单：MW- 状态机看板（reported→diagnosed→fix_confirmed→closed）、双步办结分步按钮（suggest→confirm-fix[需 fix_summary]→close-visit）、backfill 回填（仅 closed 态，产 draft 走知识端点发布）
   - ROI 看板：四指标卡（JSON `/api/roi`；既有 HTML `/api/roi/view` 视图链接共存零重写）
3. **控制面页**（`apps/service/static/console/` 内独立页，admin 专属）：租户/用户/服务账号列表（GET /api/tenant/users，`admin:users`）——只读注册表元数据，**不读任何行业内容**（铁律 5）。
4. **一键演示动线页**（`apps/service/static/tour/`）：按验收剧本-v0.2 编排的引导页——**只对 UI 可演幕（幕 2 B 主链路/幕 4 A 知识管道/幕 5 A 报价小组/幕 6 A 设备工单/幕 9.5 影子模式/幕 9.6 数据飞轮）提供步骤高亮+双侧控制台深链+演示账号/输入话术**；非 UI 幕（幕 1 定位/幕 3 增长类[FR-B11/12/13 未做，诚实矩阵登记]/幕 7 现场加包/幕 8 私有化部署/幕 9 评测脚本/幕 10 收尾+TCO）呈现口播指引与外部脚本提示，**不冒充 UI 能力**（铁律 9 同款诚实纪律）；动线页自身是导航辅助物，不读取行业数据。
5. **公共壳**：双侧各自的布局壳/导航/顶栏固定标注条（"合成演示数据 · 规则替身（非模型判定）· 只计量不收费"，格式沿用 dashboard.html 先例）+ 统一错误包络渲染（`{"error":{code,message,request_id}}`，含 429 E_RATE_LIMIT）+ 401 自动回登录 + token 只存 JS 内存（widget 先例，不落 localStorage）。**登录下拉=全部演示账号**（11 用户+2 服务账号：B 侧 retail_demo_1/2 六账号+svc_after_sales_1/2；A 侧 factory_demo/2 五账号——widget 现只有 6 个 B 账号，A 侧 5 个为新增覆盖；凭据为合成演示值，生产禁用）。

## 范围外

现有 `/widget`、`/dashboard` 两页保持原样零改动（历史件，不迁移不删除）；模型真轨演示界面差异（规则替身标注语义不变）；移动端适配；i18n；自动化浏览器 E2E（手测清单替代，见 specs S9）；单测覆盖 JS 内部逻辑（pytest 只测路由与静态资产属性）；gate 扩项。

## 决策点

无新增（四项已由用户 2026-11-28 拍板；页面/字段级取舍=计划会话按端点真值拟定，异常交审计定性）。**拆批备选**：若评审认为单批过重，可拆 FE1a（骨架+B 侧）/FE1b（A 侧+控制面+动线），沿用 A M4 拆两批先例——默认单批执行，派发前由用户定。

## 真实性审计结论（2026-11-28 全面审计，"主要功能全部真实实现"保证）

逐功能区三要素判定（端点实现+种子可当场演示+验收/测试守护）：**14 项中 11 项真实实现、2 项部分真实、0 项纯桩**。部分真实项（均已在诚实矩阵登记、UI 按挂起如实呈现不给假数）：
- 报价小组 model 轨（真端点 401 挂起）——**rule 轨真实可演**（accept_a4_2 检查⑤⑥⑦），UI 按 mode 徽标呈现双轨口径。
- ROI 知识命中率恒挂起（待 G-A60 标注，`roi.py:34` SUSPENDED_REASON 不填估计值）+采纳率需先回流 outcome——UI 挂起态如实呈现（S6 已载）。
证据=12 个 accept 脚本（gate 用例 18–29）+pytest 1026+诚实矩阵逐行。**无任何功能区映射到桩实现**。

## 演示空态清单（2026-11-28 审计发现，前端必须如实设计）

开箱即有数据：B 知识 35 published/20 商品/50 订单；A processes 19/parts 6/inquiries 10/quotes 20 issued/费率卡 v1.0 published/工单 15（4+3+3+5）；`exports/` 现成 9 份影子报告（promote 开箱可演）。
**开箱为空、UI 必须做空态呈现（不填假数）**：①B 会话/消息/账单行（fresh seed 后为 0——看板空态文案+"先发几轮对话/跑 run_eval 回放"指引）②售后退款（refunds/after_sales 表惰性建、零行）③A published 知识 0 条（RAG 答出路径空态——动线幕 4 先走 publish 或提示 POC 一键装载 machining 模板，F-09 开箱可演判据）④quote_outcomes 0（ROI 采纳率空态+CPQ 回流幕现场记录）⑤补录工单 0（零命中演示时现场建）。

## 断言影响面盘点（0013 课二）

- **接线改动 2 处**：`apps/service/main.py` 与 `apps/factory/main.py` 各 +2 行（import + include_router，console 路由器）；`apps/service/routers/console.py`、`apps/factory/routers/console.py` 两新文件（静态文件 FileResponse 托管，模式沿用 observability.py::/widget 先例）。→ **`scripts/control_plane_manifest.txt` 必须随批更新**（2 个 main.py 哈希重算 + 2 个新 router 文件登记），更新授权=本批 tasks T01/T03 明示（check_control_plane.py 头注释先例："清单仅限对应切片 tasks 明确授权的任务更新"）；manifest 为 protected 文件，更新 commit 信息含任务号。
- **新文件**（2 个 router .py + console/tour 静态资产 + tests/web/ 新测试族）：manifest 增行登记 router 文件；静态资产不入 manifest（现有 widget.html/js 即未登记先例，check_control_plane 仅校验已登记行、无未登记覆盖校验——T00 探针复核）。
- **gate 31 项不扩**：前端验收=pytest 新测试族（tests/web/）+审计手测清单；check_network/断网口径由"零外部引用 grep 断言"守住（specs S9）。
- **零后端逻辑改动**：judge/gateway/rbac/种子/库 schema 全零 diff；chat/knowledge 等既有端点零触碰——前端纯消费。
- **protected_baseline.txt**：若 tests/web/ 新文件命中 `tests/**/*.py` 模式则须登记入基线（check_protected 覆盖校验会抓），T07 随批登记，commit 含任务号。
- **check_doc_numbers / 诚实矩阵 / 路线图 / handoffs/README 索引**：随批文本同步（T07）。
