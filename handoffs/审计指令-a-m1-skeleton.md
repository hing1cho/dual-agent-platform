# 审计指令 — A M1 切片（骨架+行业权限）

> 开新会话粘贴（**派发口径=用户亲自**）；修复后用复审。时序：lsof 查并发→停。**取证须无沙箱隔离环境**。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读】AGENTS.md、specs/a-m1-skeleton/ 四件、demo/specs/a-m1-skeleton/RETURN.md、PRD-A FR-A01 行、底座规格 F-01 行、底座v1.0冻结记录.md、docs/solutions/0001/0009/0013、demo/base/tenants/rbac.py。

【白名单】① specs.md S1–S5 逐条；② 铁律 6（B 侧矩阵零改动/期望零改动）/2/5（A 只装 factory 包）；③ tasks.md T00–T06 出口。
【发现资格】三要素，缺一→建议区。

【取证命令】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿（B 既有+factory 新族）
  cd demo && bash scripts/gate.sh                                     ← 25 项 PASS
  cd demo && .venv/bin/python scripts/run_eval.py                     ← 60/60（B 主口径零改动佐证）
  git diff ref1-signoff..HEAD -- apps/service/judge.py                ← 判定主干零 diff
  grep -rn "datetime.now\|from apps.service" apps/factory base/ --include=*.py | wc -l   ← 双零判据
  grep -n "platform" apps/factory/packs/machining_query.json          ← factory 归属+schema v1
专项：
- 跨租户 0 泄漏：A↔B 互访全组合亲测（404 逐字节+denied 审计）；A/B 数据物理隔离（库文件分离）；
- 矩阵穷举：knowledge_engineer/approver 全组合+B 三角色零改动（test_rbac 断言守恒）；
- 四级同构：escalated/intents config/fallback 顺序亲测+语义同构测试证明（非共享代码的独立实现）；
- 零计量裁定：A chat-lite 零 billable_events 行亲测；
- 控制面：新文件登记 manifest/哈希一致；F-13 验收语义（新增场景只加包与数据）。
输出：AUDIT.md 写入 论证目录/specs/a-m1-skeleton/，两态结论（签字门槛=Critical=0 且 Important=0）。
```

## 复审指令（如需）

```text
你是复审 agent，只读。必读：specs/a-m1-skeleton/AUDIT.md + 修复补充。范围：逐条核验上轮 Critical/Important 修复（亲自复跑）+ 全量回归。不重审、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。输出：追加「复审记录」节，两态结论。
```
