# 审计指令 — M3 补充任务包

> 开新会话粘贴；修复后用复审。时序：lsof 查端口占用，有并发→停。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读】AGENTS.md、CONSTRAINTS.md、横切技术契约-v0.1.md（§3/§6 两例外与加字段规则）、CHANGE-PLAN-M3-ADJ-v1.md（C04=授权链+D9 三硬要求）、PRD-B FR-B05/07 行、specs/m3-supplement/ 四件、demo/specs/m3-supplement/RETURN.md、demo/IMPLEMENTATION_STATUS.md、docs/solutions/0003/0009/0010/0012。

【白名单】① specs.md S1–S4 逐条+通用 S5；② 铁律 6（D1 授权范围外的期望零改动）/2/7；③ tasks.md T00–T06 出口。
【发现资格】三要素，缺一→建议区。

【取证命令（端口先查；sqlite 写权限自测）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && .venv/bin/python scripts/accept_closure.py               ← 8/8（零回归）
  cd demo && bash scripts/gate.sh                                     ← 21 项 PASS
  cd demo && .venv/bin/python scripts/run_eval.py                     ← 60/60（D1=A 为新期望；变更前后双跑留证核对）
  cd demo && .venv/bin/python scripts/verify_traces.py                ← 投影对账 OK（含 refund span 时序列变长）
  grep -rn "datetime.now" base/workflow base/orders base/eval --include=*.py   ← 零命中
专项：
- T1 接线：runtime 亲测三路（成功记账/失败 disputed+回滚/幂等拒绝）话术与执行结果一致；退款路径审计恰 4 行（received→judged→refund→metered/responded）；超限仍零 refund 事件；D1 授权范围核对（expected.json 仅 8 条退款用例变更，变更单=proposal D1 用户拍板记录）；
- T2：escalated 四类 reason 逐类亲测入 judged detail；缺省=客户主动+warn 日志；契约 §6 加字段登记与实现一致；
- T3：kappa CI 算例亲测（n/po/pe 与报告同源）；空标注 CI=None 挂起；
- T4：引用三态（correct/missing/extra）构造样本亲测；列缺省挂起；
- 通用：manifest/protected 重算授权链注释核对；判定层（base/judge.py、base/security/、base/dialogue/ 判定主干）diff=空复核。
输出：AUDIT.md 写入 论证目录/specs/m3-supplement/，两态结论（签字门槛=Critical=0 且 Important=0）。
```

## 复审指令（如需）

```text
你是复审 agent，只读。必读：specs/m3-supplement/AUDIT.md + 修复补充。范围：逐条核验上轮 Critical/Important 修复（亲自复跑）+ 全量回归（pytest+accept_closure+七验收+gate 21+run_eval）。不重审、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。输出：追加「复审记录」节，两态结论。
```
