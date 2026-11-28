# 审计指令 — FE1 批次（前端）

> 用法：执行会话 T07 停机后，新开会话（审计会话）整段粘贴。权威源=specs/frontend-fe1/specs.md；本件为检查单。

## 审计范围

specs/frontend-fe1/ 全部 WHEN-THEN 条款（S1–S9）+ tasks 停止条件 + 铁律 1/5/6/7/9 前端化落实。

## 检查单（S1–S9 逐条取证）

- **S1 托管接线**：/console 与 /factory/console 200+资产可达；路径穿越（`../`）404；后端 diff 面=恰 2 新 router+2 main.py 各 2 行（git diff 取证，多一行即 Important）；manifest 更新=T01/T03 授权点行+2 重复行去重，逐行对账（多登/少登/未授权行变更=Important）；widget/dashboard/A 侧四处既有 HTML 零 diff（git 取证）。
- **S2 标注与断网**：每页标注条文本取证截图/grep；全资产零外链断言复核（测试真红验证：临时注入外链→测试红→还原）。
- **S3 登录鉴权**：token 只存内存（grep localStorage/sessionStorage/document.cookie 零命中，除 tour 进度豁免）；401 回流、403 不清登录态实点验证。
- **S4 RBAC 可见性**：五组实点取证（knowledge_engineer 无签发按钮/approver 有/**admin 无签发按钮且 CPQ 发起区隐藏**[RBAC 真值=rbac.py ROLE_MATRIX，admin 不持 quote:write/quote:approve]/agent 无退款审批/服务账号仅对话台）+前端 role→矩阵表副本与 rbac.py 一致性断言存在+确认前端零权限判定重复发明（按钮隐藏≠绕过，后端 403 照旧）。
- **S5/S6 功能区**：手测清单逐行核对（EXECUTION-NOTES 结果 vs 实点复测抽查≥3 行）+字段形状抽查（A chat citations 条件字段不虚构渲染/billing CSV 三段解析正确/无 kb 与报价列表端点以创建响应或 search 进入）。
- **S7 控制面**：只读+零行业内容（响应体仅注册表元数据取证）。
- **S8 动线页**：零 API 依赖（grep fetch 零命中）+**UI 可演幕/口播幕划分与验收剧本-v0.2 及诚实矩阵一致**（幕 3 必须标"FR-B11/12/13 未做"，冒充 UI 能力=Important）。
- **S9 质量出口**：pytest 全量 ×2+gate 31 ×2+accept_final ×2 双跑记录核验（对照 RETURN，假绿/瞒报=Critical）；manifest/protected 更新与 tasks 授权点一一对应（多登/少登=Important）；widget/dashboard 旧页零 diff（git 取证）；**空态纪律抽查**（proposal 空态清单五项逐个实点：无假数无骨架占位、空态文案+指引呈现、ROI 挂起指标不填估计值）。
- **铁律 6 反向红**：任挑一处新增断言做削弱演练（注释→检查红→还原）。

## 产出

AUDIT.md（specs/frontend-fe1/）逐条 PASS/FAIL+证据路径；FAIL 分级 Critical/Important/Minor；结尾给"可签收/需修复"结论。发现后端逻辑被改动=直接 Critical。
