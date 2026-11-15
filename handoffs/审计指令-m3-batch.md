# 审计指令 — M3 批次（B-S8+B-S9）

> 开新会话粘贴；修复后用复审指令。时序：lsof 查端口占用，有并发→停。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读】AGENTS.md、CONSTRAINTS.md、横切技术契约-v0.1.md（§3 时钟注入/§6 新 step 登记）、CHANGE-PLAN-M2-B6-ADJ-v1.md（C4 超时修复授权）、PRD-B FR-B05/06/07 行、阈值基线表 #8（kappa 挂起）、specs/m3-batch-bs8s9/ 四件、demo/specs/m3-batch-bs8s9/RETURN.md、demo/IMPLEMENTATION_STATUS.md、docs/solutions/0003/0009/0010。

【白名单】① specs.md B-S8 S1–S5 + B-S9 S6–S7 逐条；② 铁律 7（审批分离/数字员工不可绕过）/6/2；③ tasks.md T00–T12 出口（D5 修复仅 helpers.post 超时、时钟注入 grep 断言、#8 挂起不造假）。
【发现资格】三要素，缺一→建议区。

【取证命令（端口先查；sqlite 写权限自测）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && .venv/bin/python scripts/accept_closure.py               ← 8/8 ×2
  cd demo && bash scripts/gate.sh                                     ← 21 项 PASS ×2
  grep -rn "datetime.now" base/ apps/ --include=*.py | grep -v test | grep -v "#"   ← 时钟注入铁律（种子/胶水豁免按既有口径）
专项：
- 状态机穷举亲测（合法全图抽 ≥5 迁移+非法 ≥3 类→拒绝）；
- 重开回滚：23h59m/24h01m 边界亲测（时钟注入构造）；billable 重放=重算（误差 0）亲算；
- 执行器五路亲测：≤100 元成功记账/>10000 分转人工/失败回滚+disputes/幂等拒绝/话术分支与执行结果一致（成功才可话术成功）；
- 审批分离：自批自签全组合亲测拦截；admin:approve 矩阵亲测；
- SLA：注入 now 超 24h → sla_breach 审计事件（detail 形状对照 design）；
- B-S9：黄金集缺文件→挂起输出（不造假）亲测；c-blk-005 在 badcases 表亲查；失败定位输出 case_id+request_id；
- 判定零改动：judge.py 四级/安全层 diff=空（B-S6 交付零回归）；
- 依赖零新增；报告叙事无占位串字面量；range 外越界=0。
必查通用项：诚实矩阵 ≥5 行（FR-B05/06 边界"生产抽检=设计目标"、F-04 升级、#8 kappa 挂起如实）；审计 3 行不变式与 trace 投影不变；无 skip/删断言；合成标注全覆盖；helpers.post 仅超时改动（对照 C4 授权）。

【分级】Critical=S FAIL/铁律违反（审批可绕过/业务代码 datetime.now/执行器静默失败/kappa 造假）→ 阻塞；Important=真实缺陷；Minor 一行。签字门槛 Critical=0 且 Important=0。两态结论。
【输出】写入 论证目录/specs/m3-batch-bs8s9/AUDIT.md：① 分片逐条+证据；② Critical；③ Important；④ Minor；⑤ 建议区；⑥ 两态结论。写完即停。
```

## 复审指令（修复后）
```text
你是复审 agent，只读。必读：specs/m3-batch-bs8s9/AUDIT.md + 修复补充。范围：逐条核验上轮 Critical/Important 修复（亲自复跑）+ 全量回归（pytest + accept_closure + 六验收 + gate 21 项）。不重审、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。输出：追加「复审记录」节，两态结论。
```

## 轮次上限
最多 2 轮修复→复审，禁第 3 轮；争议以 spec 文本为唯一依据。
