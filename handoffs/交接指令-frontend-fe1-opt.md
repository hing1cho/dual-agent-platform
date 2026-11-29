# 交接指令 — FE1-OPT 批次（前端回归防线与口径对齐）

> 用法：新开会话（执行会话），本文件整段粘贴。先读 demo 仓库 AGENTS.md 与 `specs/frontend-fe1-opt/` 四件。
> 权威源=`specs/frontend-fe1-opt/{proposal,specs,design,tasks}.md`；本件只是派发摘要，冲突以 spec 为准。

## 授权与前置

- 用户 2026-11-29 八条全选原话「都做了吧，出执行指令，我开新会话」；变更单=`CHANGE-PLAN-FE1-OPT-v1`（approved_by_user_2026-11-29）。
- 前置：FE1 已签收 tag `fe1-signoff`；demo 工作树净态（HEAD `585bcaa`，开工先 git status 复核）；Node v22.23.4 实测 `node:test` 可用，Python 3.13.12。
- 单会话纪律：同一时刻只许本会话触碰 demo 仓库。

## 本批交付（一句话）

不新增功能面，补八条回归防线与口径对齐：O1 可见性单源化 / O2 完整性断言 / O3 pure.js+Node 纯函数测试 / O4 公共基座一致性断言 / O5 innerHTML 转义收敛 / O6 错误提示常驻 / O7 演示账号生产前移除标记 / O8 FE1 四条 Minor 活文档对齐。零后端逻辑改动、manifest 预期零 diff、gate 31 不扩。

## 执行要点（红线摘要）

1. TDD a/b，每任务一 commit，任务号入 commit 信息；T00–T08 序列与授权点见 `tasks.md`。
2. **后端零改动**：`main.py`/console 路由器/manifest/judge/gateway/rbac/种子/库 schema/既有端点全零 diff；需要改才能支撑 UI=停机申报。
3. **不跨侧共享运行时**：`pure.js` 两侧逐字同构复制（铁律 5），不得抽公共目录或 import；`node:test` 仅开发期验证，前端仍零构建、零外链、零 CDN。
4. **可见性真值唯一**：O1 后 `route()` 不得保留 `zneed` 硬编码；导航 `data-need` 由 `rbac.py` ROLE_MATRIX 派生且有一致性断言（沿用 FE1）；隐藏≠防线，后端 403 照旧。
5. **protected 登记仅限 T02/T03 授权点**（tests/web 新文件），commit 信息含任务号；其余检查/阈值/断言修改=停机（铁律 6）。`AUDIT.md`/`SIGNOFF.md` 历史件零 diff。
6. **反向红两处必做**：O2 完整性断言（删一处 `data-need`→红）、O5 裸插值断言（注入裸插值→红）；均需还原+checksum 复算一致，证据落 EXECUTION-NOTES。
7. O8 对齐只改活文档（`specs/frontend-fe1/{specs,tasks,RETURN}.md`）并两仓双写；审计/签收件不动，Minor 在本批 SIGNOFF 登记兑现。
8. 终态：pytest 全量 ×2 + `node --test` ×2 + gate 31 ×2 + accept_final 6/6 ×2，如实记录 rc；`check_control_plane`/`check_protected`/`check_doc_numbers` 全 PASS；手测抽查≥3 行；RETURN.md 含自省三条+绝对路径清单节；然后**停止，交审计**（用户亲自派发）。

## 操作清单（用户侧）

1. 新开会话粘贴本件→执行至 T08 停机。
2. 执行会话停机后，另开会话粘贴 `handoffs/审计指令-frontend-fe1-opt.md` 派审计。
3. 复审通过后签收打 tag（建议 `fe1-opt-signoff`），SIGNOFF 落 `specs/frontend-fe1-opt/SIGNOFF.md`。

## 已知陷阱（来自 FE1 教训）

- 已登记文件再改动→同 commit 内重算受管哈希（FE1 T04 曾漏，被全量 pytest 抓出）；本批静态资产不入 manifest，但仍需确认 O1/O3 改动不触碰受管文件。
- 静态扫描+手测互补：路由级测试全绿也曾漏掉 A 侧资产路径 404（FE1 T06），O3 新增 script 引用必须手测确认 `/console/pure.js` 与 `/factory/console/pure.js` 实点 200。
- 字段级契约以源码为准；design 是索引不是真值，偏差登记 EXECUTION-NOTES。
