# Specs — FE1 行为规格（WHEN-THEN）

### S1 双侧控制台路由与静态托管（唯一后端改动面）
- WHEN 访问 `GET /console`（B 侧）或 `GET /factory/console`（A 侧）
  THEN 返回 `apps/{service,factory}/static/console/index.html`（FileResponse，模式沿用 /widget 先例）；`/console/app.js`、`/factory/console/app.js` 等静态资产可达；未登录可加载页面壳，数据区在 401 时回登录视图。
- WHEN 接线后跑 check_control_plane
  THEN manifest 已按 tasks 授权更新（2 main.py 重算+2 新 router 登记），PASS；gate 31 项全绿零回归。
- WHEN 审查后端 diff
  THEN 全部后端改动=2 个 main.py 各 2 行接线 + 2 个新 router 文件；judge/gateway/rbac/库 schema/既有端点零 diff。

### S2 强制标注与断网口径
- WHEN 渲染任一 console/tour 页面
  THEN 顶栏固定标注条恒在："合成演示数据 · 规则替身（非模型判定）· 只计量不收费"（格式沿用 dashboard.html 先例）；模型真轨下"规则替身"字样按端点返回 `mode` 动态切换为"真模型判定"（B 侧响应无 `answer_source` 字段；依据端点返回，不前端硬编）。
- WHEN 对全部前端资产 grep 外部引用
  THEN 零 `http://`/`https://` 外链（字体=系统字体栈、零 CDN、零外链图片）；断网环境全功能可用。

### S3 登录与鉴权（widget 先例升级）
- WHEN 未登录访问数据区
  THEN 呈现登录视图：下拉含**全部演示账号**（B 侧 8 项=admin_1/agent_1/viewer_1+admin_2/agent_2/viewer_2+svc_after_sales_1/2[service 分支 client_id/secret]；A 侧 5 项=admin_f1/knowledge_engineer_1/approver_1/knowledge_engineer_2/approver_2；凭据合成演示值标注）；B 侧登录调 POST /api/auth/login（service 账号走 type=service 分支），A 侧调 /factory/api/auth/login（**无 service 分支**）；token 只存 JS 内存（不落 localStorage/cookie）。
- WHEN 任意 API 返回 401
  THEN 自动清 token 回登录视图并提示；403 则原页面内提示 `E_FORBIDDEN`+request_id（不清登录态）；429 E_RATE_LIMIT 页面内提示限流（chat 可触发）。
- WHEN 登录成功
  THEN user 主体按 role→ROLE_MATRIX 已知映射渲染可见性（**登录响应无 actions 字段**——user 分支仅返回 role，前端按 role 查内置矩阵表副本渲染，矩阵表与 base/tenants/rbac.py 逐字一致并在测试中断言一致）；service 主体按响应 actions[] 渲染；登出调 logout 并回登录视图。

### S4 RBAC 可见性=权限层呈现（铁律 7 前端化；矩阵真值=base/tenants/rbac.py ROLE_MATRIX）
- WHEN 以 knowledge_engineer 登录 A 侧 CPQ 页
  THEN 签发按钮不可见（无 quote:approve）；以 approver 登录 THEN 可见且可点。**admin 不持 quote:write 亦不持 quote:approve**——admin 的 CPQ 页只读（询盘/报价创建区与签发按钮均隐藏），team/quote-run 发起区对 admin 亦隐藏（发起=403 为后端真值，team.py:53）。
- WHEN 无 admin:approve 的 B 侧用户进售后退款区
  THEN 审批按钮不可见；shadow:promote 同理；服务账号（actions=["chat:send"]）仅见对话台与售后与退款（reopen 后端真值亦为 `chat:send`），且 admin:approve/shadow:promote/quote:approve 三动作=机制级硬拒（rbac.py 不可授权白名单）。
- WHEN 前端隐藏≠后端防线
  THEN 后端 RBAC 照旧拦截（403 由既有测试守护，前端仅做可见性，不发明第二套权限判定）。

### S5 B 侧五功能区
- 对话台：WHEN 发送消息 THEN 带 session_id 续接多轮；响应字段渲染 status 徽标/answer/citations/mode/segment/billable/synthetic（影子态另有 shadow=true 徽标）；request_id 点击→trace 视图；429 限流提示。
- 知识工作台：WHEN 列表/新建（doc_type=faq|policy+title+content）/编辑（content+change_note）/publish（无 body）/deprecate（无 body）/import-csv（content=CSV 文本+doc_type 可选）/search（q） THEN 各对应端点交互；import-csv 逐行报告（{row,ok,doc_id|error}）与 422 全脏行逐字段明细可读渲染；列表端点=require knowledge:search（viewer 可看）。
- 售后退款：WHEN reopen（reopen_reason 可选）/approve（resolution 可选） THEN 展示结果与新状态（rolled_back 徽标）；退款审批走 admin:approve；labels:write 提交入口（source 枚举+label）。
- 影子模式：WHEN promote（report=shadow_report_*.md 文件名） THEN 展示 promote 结果（threshold/recommendation）；未达标 422 hold 如实呈现；操作前置确认。
- 看板：WHEN 加载 THEN 指标卡（/api/dashboard/metrics，metrics[].口径四键+current）+账单表（/api/billing/statement?month=YYYY-MM，**text/csv 三段 rows/summary/disputes 前端解析**，month 必选输入）+trace 查看器渲染 spans（step/name/status 时间线，received→judged→metered/responded 不变式可视化）。

### S6 A 侧五功能区
- 工厂问答：同对话台形态；**citations=条件字段**（仅 RAG 路径携带，pack 直接命中无 citations 键——渲染按实际字段，缺键不显示引用区）；拒答（refused=true+citations 空数组+ticket_id）呈现拒答理由与"转补录工单"入口；**无数字溯源响应字段（该机制为 B 侧实现）——不得虚构该字段渲染**。
- 知识管道：**文档列表无列表端点——用 /api/knowledge/search（q 必选）驱动呈现**；新建（JSON 直存：title+content+fields 必含"工序路线"）与 base64 PDF 上传（content_b64，422 逐字段 missing_fields 报告渲染）双形态；publish 可带 published_processes（缺省=全部工序）；import-batch（rows 必选 list+dry_run 可选，report 渲染）；补录工单列表（GET /api/replenish）+retest 关闭闭环；费率卡版本链（GET /api/rate-cards=dashboard:view）+publish（knowledge:manage）。
- CPQ：询盘创建（part_no+qty>0）→快估（难档 refused=true+reason 如实呈现，不给假数）→team/quote-run（inquiry_id+mode 可选 rule|model，TR- run_id 台账，终点 draft+待审）→创建报价（inquiry_id→draft+layers 五层明细）→报价详情（**无列表端点——经创建响应/输入 quote_id 进入**，GET /api/quotes/{id} dashboard:view）→verify 三态（not_issued/signature_mismatch/rate_card_superseded）→解释页（JSON explanation 与**既有 HTML explanation/page 链接打开**）→签发（POST issue，仅 approver 可见，billable=true 徽标）→outcome 回流（won 必填+reason/actual_minutes/actual_yield 可选）。四站编排以步骤条呈现；难档=编排终止如实。
- 设备工单：列表（GET /api/workorders）+状态徽标（MW- 前缀，reported→diagnosed→fix_confirmed→closed）；suggest（无 body，带 citations≤3 与 refused+reason+ticket_id 拒答形态）→confirm-fix（fix_summary 必填）→close-visit（无 body，**未 confirm 直接 close=422 禁用态**）双步办结分步呈现；backfill（无 body，仅 closed+有 fix_summary，产出 draft 文档+publish 链接走知识端点）。
- ROI 看板：四指标卡渲染（GET /api/roi JSON，since/until 可选；口径四键同屏；挂起指标如实呈现不填估计值）；既有 HTML /api/roi/view 链接共存。

### S7 控制面页（admin 专属，零行业内容）
- WHEN admin 登录进控制面页 THEN 呈现租户列表+用户+服务账号+席位（GET /api/tenant/users）；只读，零写操作。
- WHEN 非 admin 访问 THEN 403 提示并隐藏入口。

### S8 一键演示动线页
- WHEN 打开动线页 THEN 呈现验收剧本-v0.2 幕序步骤清单：**UI 可演幕（2 B 主链路/4 A 知识管道/5 A 报价小组/6 A 设备工单/9.5 影子模式/9.6 数据飞轮）=每幕目标说明+登录账号+输入话术/操作指引+对应控制台深链，支持手动逐步勾选推进，当前幕高亮**；非 UI 幕（1 定位/3 增长类/7 现场加包/8 私有化部署/9 评测脚本/10 收尾+TCO）呈现口播指引+外部脚本/文档提示（幕 3 明确标注"FR-B11/12/13 未做（诚实矩阵），口播+引用文档"）——**不冒充 UI 能力**。
- WHEN 动线页自身 THEN 零 API 数据依赖（纯静态导航辅助物，幕序数据内联）；标注条恒在。

### S9 质量出口（pytest 新族+手测清单）与空态纪律
- **空态纪律（proposal 空态清单五项）**：任何无数据功能区呈现明确空态文案+下一步操作指引（如"先发布知识文档""先跑几轮对话"），**零假数零骨架占位**——挂起指标（ROI 知识命中率）沿用后端挂起语义呈现。
- pytest tests/web/ 新族全绿（**目录带 __init__.py，tests/factory 先例**）：①双侧 console/tour 路由 200+标注条文本存在②静态资产可达+路径穿越 404③零外链 grep 断言④JS 内禁 token 落 localStorage 的静态扫描⑤**前端内置 role→矩阵表与 base/tenants/rbac.py ROLE_MATRIX 一致性断言**⑥main.py 接线后既有全量零回归（pytest 1026+gate 31+accept_final 双跑 rc=0）。
- 手测清单（审计执行）：每功能区一行的操作验证（登录→操作→结果呈现），落 AUDIT.md 附录。
