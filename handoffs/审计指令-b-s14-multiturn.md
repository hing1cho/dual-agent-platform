# 审计指令 — B-S14 切片（L1 多轮上下文）

> 开新会话粘贴（**派发口径=用户亲自**）；修复后用复审。时序：lsof 查并发→停。**取证须无沙箱隔离环境**。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读】AGENTS.md、CHANGE-PLAN-B14-L1-v1.md（立项+七护栏）、specs/b-s14-multiturn/ 四件、demo/specs/b-s14-multiturn/RETURN.md、demo/apps/service/routers/chat.py+chat_segments.py+base/dialogue/window.py、记忆策略 ADR ③（作品库 30-决策/，§4 七护栏逐条对照）。

【白名单】① specs.md S1–S5 逐条；② 铁律 6（期望零改动/#16 只登记首值）/2/7；③ tasks.md T00–T06 出口；④ 护栏 3（判定链零触碰：route/judge/safety 签名语义零 diff）。
【发现资格】三要素，缺一→建议区。

【取证命令】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && bash scripts/gate.sh                                     ← 25 项 PASS
  cd demo && .venv/bin/python scripts/run_eval.py                     ← 60/60（L0 逐位一致佐证）
  cd demo && grep -rn "route(\|safety_check(" base/dialogue/router.py apps/service/judge.py | wc -l   ← 签名未变
  git -C demo diff m4f1-signoff..HEAD -- apps/service/judge.py base/dialogue/router.py   ← 判定语义零 diff
专项：
- 窗口隔离：同 session 取=命中/跨 session 反题=0 亲测（window.py 纯函数直调）；
- 助手落库：四结局（resolved/escalated/unresolved/shadow）全落亲测；审计步序不变式（恰 3/4 行）不受影响；
- 多轮接线：mode 门控（rule/非 resolved 零改动）+context_turns 条件字段（仅多轮生效时）+契约 §6/base_schema 同文；
- 安全层反题：多轮+block 词→escalated 逐字一致亲测（护栏 3）；
- 真模型轨：省略实体命中亲测+usage【厂商自报】+#16 首值 provisional（n=题数）；key 零落盘；
- 七护栏逐条对照 ③ §4（证据指针）。
输出：AUDIT.md 写入 论证目录/specs/b-s14-multiturn/，两态结论（签字门槛=Critical=0 且 Important=0）。
```

## 复审指令（如需）

```text
你是复审 agent，只读。必读：specs/b-s14-multiturn/AUDIT.md + 修复补充。范围：逐条核验上轮 Critical/Important 修复（亲自复跑）+ 全量回归。不重审、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。输出：追加「复审记录」节，两态结论。
```
