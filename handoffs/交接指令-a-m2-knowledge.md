# 交接指令 — A M2 切片（知识管道行业化）

> 前置：A M1 签收 ✓（tag am1-signoff）+**本 spec 用户批准**（重大切片过目）+CHANGE-PLAN-A2-BASE-v1 批准。开新会话粘贴；审计用 审计指令-a-m2-knowledge.md。排他会话纪律生效。

## 派发参数

- 模型/key：**本切片零模型调用，无 key 需求**。
- 端口：8000（单服务双域延续，不占新端口）。
- 依赖：新增三项 pdfplumber/reportlab/openpyxl（MIT/BSD，design §依赖白名单；版本=安装时最新稳定+pip freeze 锁定）；**PyMuPDF 禁装**（AGPL 红线）。
- 前置核验：am1-signoff tag 在、git 干净、端口净态——任一不满足=停止条件⑥。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（A M2 切片：知识管道行业化）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律与当前阶段）
2. 论证目录/PLAYBOOK.md、CONSTRAINTS.md
3. 论证目录/docs/plan/横切技术契约-v0.1.md（§6 形状守恒/§7 底座升级/§10 依赖纪律）
4. 论证目录/docs/process/CHANGE-PLAN-A2-BASE-v1.md（已批底座升级变更单）
5. 论证目录/specs/a-m2-knowledge/ 四件（proposal 断言影响面盘点/specs S1–S9/design/tasks T00–T10）
6. 论证目录/demo/docs/adr/ADR-003-影像OCR.md、ADR-004-检索栈.md（解析/检索既定裁决）
7. 论证目录/demo/docs/solutions/ 全部（0002 解析三件套/0012 包内不一致/0013 断言影响面）
8. 论证目录/demo/base/knowledge/{store,chunk,search}.py（底座消费面）+demo/apps/factory/（A M1 既有骨架=挂载模板）

【任务】执行 specs/a-m2-knowledge/tasks.md 的 T00–T10（TDD a/b；每任务一 commit）。

【关键边界】
- **底座升级只加字段**：chunks.metadata 槽位+透传缺省 NULL；B 侧调用点/测试/accept 零改动零回归；变更单义务（两侧契约测试+全量回归）逐项留证。
- **判定零改动**：judge_lite/四级铁律/场景包/chat-lite 不触碰；检索接入 chat=A M3，本片只做管道层。
- **解析不猜值**：文本层缺失=text_layer=False 不抛不编造；影像/OCR 不做（ADR-003 人工补录边界，诚实矩阵登记）；DWG 不做。
- **谓词下推**：效期/工序白名单/租户/status 与 MATCH 同语句（F-03 硬验收，禁止检索后过滤）；now 走 base/clock 注入（apps/factory 零 datetime.now）。
- **脏数据不入库**：invalid 行零入库+per-row 告警报告；CSV/Excel 同一校验函数双格式单口径。
- **依赖白名单制**：只装 design 列明的三项；任何"顺手"依赖=停止条件③。
- B 侧零改动：knowledge 基座机制复用不重写；B 测试/accept_knowledge 零回归。

【完成的定义】T10 出口：解析达标 ≥90%（分版式带 n+反向红）+效期双边界+工序级发布态+废止零召回+导入校验脏数据反题+gate 26 ALL PASS ×2+run_eval 60/60 ×2+十一验收 11/11+pytest 全量零回归+诚实矩阵+RETURN.md+**停止，交审计**（用户亲自派发）。

【自检方式】每步全量 pytest；解析达标亲测+反向红亲测；效期时钟注入双边界亲测；脏数据反题亲测；grep 判据（apps/factory 零 datetime.now/零宿主域 import 字面量/judge.py 零 diff/check_deps 白名单恰+3）。

【范围边界】RAG 问答接入 chat/公开集/黄金集（A M3）；CPQ/工单/ROI（A M4）；影像 OCR/补录工单（诚实边界登记）；DWG（P1）；混合检索/向量库（v1.1）；同义词归一（暂空，诚实矩阵）；常驻定时进程（批量入口+诚实矩阵）。

【停止条件】①spec 歧义 ②修后仍 FAIL ③清单外依赖 ④发现 B 侧行为被 A 改动影响（隔离破坏=立即停机）⑤底座升级两侧契约测试修后仍红 ⑥派发参数缺失/前置不满足。
```

## 用户操作清单

1. 过目批准本 spec 四件+CHANGE-PLAN-A2-BASE-v1（决策点三项：底座升级/依赖三项/gate 26）
2. 开新执行会话粘贴本指令
3. RETURN 回计划会话核验 → 派审计（审计指令-a-m2-knowledge.md，用户亲自）→ 签收
