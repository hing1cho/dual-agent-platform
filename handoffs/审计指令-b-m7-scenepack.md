# 审计指令 — B M2 切片 7（场景包机制）

> 开新会话粘贴；修复后用复审指令。时序：开始前 lsof 查端口占用，有并发→停（审计补充-b-m5 同款规则）。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读】AGENTS.md、CONSTRAINTS.md、docs/plan/横切技术契约-v0.1.md（§1/§2/§6）、CHANGE-PLAN-B5-ADJ-v1.md（C02 RBAC 先例）、CHANGE-FIX-C1-CLOSE-v1.md（C2）、specs/b-m7-scenepack/ 四件、demo/specs/b-m7-scenepack/RETURN.md、demo/IMPLEMENTATION_STATUS.md、docs/solutions/0001/0003/0009。

【白名单】① specs.md S1–S8 逐条；② 铁律 5（包不混装）/6（不削弱）/9；③ tasks.md T00–T08 出口（零新增依赖、F-13 验收题正反向、判定零触碰）。
【发现资格】三要素，缺一→建议区。

【取证命令（端口先查；sqlite 写权限自测）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && .venv/bin/python scripts/accept_scenepack.py             ← 8/8 ×2
  cd demo && .venv/bin/python scripts/accept_knowledge.py             ← 8/8
  cd demo && bash scripts/gate.sh                                     ← 19 项 PASS ×2
专项：
- F-13 验收题：accept 检查 3/5 亲验（复制新包→check_control_plane PASS→租户 2 切包 chat 新包语义→复原）；控制面 manifest 不含 pack/数据文件（cat scripts/control_plane_manifest.txt 核对）。
- E6 错装拒载：factory 包→service loader 拒载亲测；schema 违规拒载亲测（≥2 类违例）。
- retail 迁移零差异：git diff 迁移 commit 的 intents/keywords/话术逐字（应零变化，仅加 schema 字段）；accept_skeleton 零回归。
- 租户选择：租户 2 切包后租户 1 判定不受影响亲测；pack_version 进 trace judged span。
- 结构断言：grep 无 json.load 直读 pack（main.py/judge.py）；扩展点字段仅透传（grep 无执行调用）。
- 判定零改动：judge.py/meter.py/retail_aftersales.json intents 语义 diff=空。
必查通用项：诚实矩阵 ≥5 行含 F-13 边界（扩展点占位/单考+M5 补验承诺/无热更新）；审计 3 行不变式零改动；无 skip/删断言；合成标注（digital3c 话术含"合成演示数据"）；range 外越界=0；报告叙事无占位串字面量。

【分级】Critical=S FAIL/铁律违反（判定被触碰/控制面哈希判据被破坏/跨产品混装放行）/假绿灯 → 阻塞；Important=真实缺陷；Minor 一行。签字门槛 Critical=0 且 Important=0。两态结论。
【输出】写入 论证目录/specs/b-m7-scenepack/AUDIT.md：① S1–S8+证据；② Critical；③ Important；④ Minor；⑤ 建议区；⑥ 两态结论。写完即停。
```

## 复审指令（修复后）
```text
你是复审 agent，只读。必读：specs/b-m7-scenepack/AUDIT.md + 修复补充。范围：逐条核验上轮 Critical/Important 修复（亲自复跑）+ 全量回归（pytest + accept_scenepack + 四验收 + gate 19 项）。不重审、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。输出：追加「复审记录」节，两态结论。
```

## 轮次上限
最多 2 轮修复→复审，禁第 3 轮；争议以 spec 文本为唯一依据。
