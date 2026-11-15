# 审计指令 — B M2 切片 6（对话真实化）

> 开新会话粘贴；修复后用复审指令。时序：lsof 查端口占用，有并发→停。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读】AGENTS.md、CONSTRAINTS.md、docs/plan/横切技术契约-v0.1.md（§2/§6——judged span segment 加字段规则）、CHANGE-FIX-C1-CLOSE-v1.md（C2）、CHANGE-PLAN-M0-KEYTRACK-v1.md（C1 judge 口径）、PRD-B FR-B03/04 行、阈值基线表 #9/#14、specs/b-m6-dialogue/ 四件、demo/specs/b-m6-dialogue/RETURN.md、demo/IMPLEMENTATION_STATUS.md、docs/solutions/0003/0008/0009/0010。

【白名单】① specs.md S1–S6 逐条；② 铁律 9（非模型判定不冒充）/6（不削弱）/5（隔离）；③ tasks.md T00–T09 出口（judge/安全层零触碰模型、零新增依赖、#9 实测口径=60 条全量）。
【发现资格】三要素，缺一→建议区。

【取证命令（端口先查；sqlite 写权限自测）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && .venv/bin/python scripts/accept_dialogue.py              ← 8/8 ×2
  cd demo && .venv/bin/python scripts/accept_knowledge.py             ← 8/8
  cd demo && bash scripts/gate.sh                                     ← 20 项 PASS ×2
专项：
- 安全层模型零参与（最重）：结构断言亲验（grep 安全层模块无 litellm/网关 import）；model 模式 block 文本仍拦截亲测；四级铁律语义亲测（escalation 优先）。
- 数字核验：篡改数值场景亲测降级不静默；订单不存在不编造亲测；核验服务纯函数抽测。
- 离线模式回归：mode=rule_stand_in 全行为对照（accept_skeleton/knowledge 零回归亲跑）；"非模型判定"标注在位。
- 路由评测：#9 实测复算（评测集 60 条、分母=条数、≥90% 判据）；低置信兜底不计费亲测。
- trace：judged span segment 为加字段（既有字段零改动）；审计 3 行不变式与主 span 投影不变。
- 判定零改动：judge.py/场景包语义 diff=空（路由重构不改判定）。
必查通用项：诚实矩阵 ≥5 行含 FR-B03/04 与"生产抽检=设计目标未经验证"边界行；无 skip/删断言；合成标注全覆盖；依赖零新增；range 外越界=0；报告叙事无占位串字面量。

【分级】Critical=S FAIL/铁律违反（安全层走模型/数字可编造/假绿灯）→ 阻塞；Important=真实缺陷；Minor 一行。签字门槛 Critical=0 且 Important=0。两态结论。
【输出】写入 论证目录/specs/b-m6-dialogue/AUDIT.md：① S1–S6+证据；② Critical；③ Important；④ Minor；⑤ 建议区；⑥ 两态结论。写完即停。
```

## 复审指令（修复后）
```text
你是复审 agent，只读。必读：specs/b-m6-dialogue/AUDIT.md + 修复补充。范围：逐条核验上轮 Critical/Important 修复（亲自复跑）+ 全量回归（pytest + accept_dialogue + 五验收 + gate 20 项）。不重审、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。输出：追加「复审记录」节，两态结论。
```

## 轮次上限
最多 2 轮修复→复审，禁第 3 轮；争议以 spec 文本为唯一依据。
