# 审计指令 — M4 合并批次（B-S10 计费 + B-S11 看板 + B-S12 影子 + 底座 v1.0 冻结）

> 开新会话粘贴；修复后用复审。时序：lsof 查端口占用，有并发→停。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读】AGENTS.md、CONSTRAINTS.md、横切技术契约-v0.1.md（§1 BE-/§3 时钟注入/§6 加 step）、CHANGE-PLAN-M3-ADJ-v1.md（C04=M4 强制消费项）、PRD-B FR-B08/09/10 行、共享底座规格 F-04/F-08/F-13 行、specs/m4-batch/ 四件、demo/specs/m4-batch/RETURN.md、demo/IMPLEMENTATION_STATUS.md、docs/solutions/0012/0013、specs/m4-batch/proposal.md 决策点表（D1–D4 拍板值核对）。

【白名单】① specs.md S1–S7 逐条+通用 S8；② 铁律 6（D 拍板范围外期望/阈值零改动）/2/7；③ tasks.md T00–T14 出口；④ C04 强制消费项四件全落（仿真库/周报/escalation_reason 消费/A8）。
【发现资格】三要素，缺一→建议区。

【取证命令（端口先查；sqlite 写权限自测）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿（warnings 0=A8 断言）
  cd demo && .venv/bin/python scripts/accept_closure.py               ← 8/8
  cd demo && .venv/bin/python scripts/accept_billing.py               ← 全 PASS（对账误差 0 亲算）
  cd demo && .venv/bin/python scripts/accept_dashboard.py             ← 全 PASS（看板数=重算数逐项）
  cd demo && .venv/bin/python scripts/accept_shadow.py                ← 全 PASS（台账/发布闸/切正式 RBAC）
  cd demo && bash scripts/gate.sh                                     ← 24 项 PASS
  cd demo && .venv/bin/python scripts/run_eval.py                     ← 60/60（主口径零改动）
  cd demo && .venv/bin/python scripts/verify_traces.py                ← OK
  grep -rn "datetime.now" base/workflow base/orders base/eval base/billing --include=*.py   ← 零命中
专项：
- 计费：24h 窗边界亲测（23h59m59s/24h00m00s 注入 now）；重开回滚排除；BE- ID 全量+唯一；对账单四态/跨租户 404 逐字节/阶梯计价复算；影子期零计量；
- 看板：四指标+原因分布 vs 审计重算逐项亲算；口径文档带分母；ADR-007 记录+裁决命中预设规则；accept_skeleton 检查 5/8 严格化授权链核对；
- 影子：shadow_mode 缺省 0 既有行为逐字（run_eval 60/60 佐证）；零计量/零发送断言；切正式 RBAC 全组合亲测+自批拦截+shadow_promoted 审计形状与契约 §6 登记一致；
- 仿真库：台账 ≥50 亲算；AI 边缘样例合成标注+留痕（D1 拍板值核对）；变更触发台账 FAIL→回归→PASS 循环亲测；
- 底座冻结：__version__=1.0.0；冻结记录证据链+F-13 单考+补验承诺逐字；tests/contract 全绿；
- 通用：manifest/protected 重算授权链注释；判定层（apps/service/judge.py、base/security/、base/dialogue/ 判定主干）diff 复核（m3-supplement-signoff..HEAD 仅既有授权改动）；C04 四件消费逐项核对。
输出：AUDIT.md 写入 论证目录/specs/m4-batch/，两态结论（签字门槛=Critical=0 且 Important=0）。
```

## 复审指令（如需）

```text
你是复审 agent，只读。必读：specs/m4-batch/AUDIT.md + 修复补充。范围：逐条核验上轮 Critical/Important 修复（亲自复跑）+ 全量回归（pytest+四验收+七验收+gate 24+run_eval）。不重审、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。输出：追加「复审记录」节，两态结论。
```
