# 交接指令 — FE1 批次（可交互 Web 前端：骨架+双侧控制台+控制面+演示动线）

> 用法：新开会话（执行会话），本文件整段粘贴。先读 demo 仓库 AGENTS.md 与 specs/frontend-fe1/ 四件。
> 权威源=specs/frontend-fe1/{proposal,specs,design,tasks}.md；本件只是派发摘要，冲突以 spec 为准。

## 授权与前置

- 用户 2026-11-28 四项拍板：①技术=A 原生零构建零 CDN ②按侧分 `apps/service/static/console/`+`apps/factory/static/console/` ③控制面+一键演示动线进本批 ④完整切片流程。
- 前置：tag `demo-exit`+`protect-tail-signoff` 已签收；开工先复核 demo 工作树净态（git status），不净先停机申报。
- 单会话纪律：同一时刻只许本会话触碰 demo 仓库。

## 本批交付（一句话）

给双产品补可交互演示前端：B 侧控制台五区+控制面页（`/console`）、A 侧控制台五区（`/factory/console`）、一键演示动线页（`/tour`）；后端改动面=2 个新 console 路由器+2 个 main.py 各 2 行接线，**零后端逻辑改动**；manifest/protected 随 tasks 授权点更新。

## 执行要点（红线摘要）

1. TDD a/b，每任务一 commit，任务号入 commit 信息。
2. 页面字段以 routers 源码为准逐端点抄录，不凭 design §3 映射表猜字段；需改后端逻辑才能支撑 UI=停机申报。
3. 强制标注条恒在（沿用 dashboard.html 先例文案）；零外链/零 CDN/零 localStorage 存 token；token 只存 JS 内存。**关键形状真值（2026-11-28 字段级核对）**：user 登录响应无 actions（仅 role）→前端内置 role→矩阵表副本（与 rbac.py 一致并有测试断言）；A chat citations=条件字段；billing statement=text/csv；A 侧无 kb 列表/报价列表/tenant/users 端点；explanation 页面路径=explanation/page；A login 无 service 分支。
4. RBAC 只做可见性（矩阵真值=base/tenants/rbac.py ROLE_MATRIX）：签发按钮仅 quote:approve 持有者（**admin 不持 quote:write/quote:approve，CPQ 发起区对 admin 只读隐藏**）；退款审批仅 admin:approve；影子 promote 仅 shadow:promote；控制面页仅 admin:users（仅 B 侧有此端点）；不发明第二套权限判定。
5. manifest 更新仅限 T01/T03 授权点（2 main.py 重算+2 新 router 登记+T03 顺手去重既有 2 行重复[routers/roi.py/roi.py，已核对登记]）；protected 登记仅限 T07（tests/web/ 新文件）；其余任何检查/阈值/断言修改=停机（铁律 6）。
6. widget.html/js、/dashboard、A 侧四处既有 HTML 视图（/factory/api/widget、/api/roi/view、explanation/page、/api/poc/view）=历史件零触碰（roi.py/cpq.py/poc.py 在 manifest）。
7. 动线页诚实纪律：UI 可演幕（2/4/5/6/9.5/9.6）实链；非 UI 幕（1/3/7/8/9/10）口播指引，幕 3 明确标注 FR-B11/12/13 未做——不冒充 UI 能力（铁律 9 同款）。
8. 终态：pytest 全量 ×2+gate 31 ×2+accept_final ×2 双跑一致，如实记录；手测清单全过；RETURN.md 含自省三条+绝对路径清单节；然后**停止，交审计**（用户亲自派发）。

## 操作清单（用户侧）

1. 新开会话粘贴本件→执行至 T07 停机。
2. 执行会话停机后，另开会话粘贴 `handoffs/审计指令-frontend-fe1.md` 派审计。
3. 复审通过后签收打 tag（建议 `fe1-signoff`）。
