# 审计指令 — B M2 切片 5（知识管道）

> 派生自 docs/process/切片审计指令-模板.md（本派生件=唯一来源）。执行完成后开新会话粘贴「审计指令」；修复后粘贴「复审指令」。

---

## 审计指令（整段粘贴给审计 agent）

```text
你是本项目的审计 agent。只读：不写代码、不修问题、不改测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、docs/plan/横切技术契约-v0.1.md（§1/§2/§6）、docs/process/CHANGE-PLAN-B5-ADJ-v1.md、CHANGE-FIX-C1-CLOSE-v1.md（C2 常设规则）、docs/plan/合成数据与评测规划-v0.1.md（§1/§2/§3）、demo/docs/adr/ADR-004-检索栈.md、specs/b-m5-knowledge/ 四件、demo/specs/b-m5-knowledge/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出进建议区】
① specs.md S1–S10 逐条；② AGENTS.md 铁律 1–9（重点：铁律 5 场景包/知识租户隔离、铁律 6 检查不削弱、铁律 9 非模型判定）；③ tasks.md T00–T14 出口（依赖白名单、RBAC 加行仅限 C02 两行、judge 零触碰、TDD 红绿、S10 迁移只增不减）。
不审：检索算法优劣（ADR-004 已冻结，实现符合结论即可）、架构优雅度、spec 外优化。

【发现资格】三要素（条款编号+亲自复跑命令与输出+代码位置），缺一→建议区。

【取证命令（在论证目录执行；sqlite 写权限本轮自测，不可写按 0007 副本并披露，副本须全产出物落盘后重建）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && .venv/bin/python scripts/accept_knowledge.py             ← 8/8 PASS ×2
  cd demo && .venv/bin/python scripts/accept_gateway.py               ← 8/8（单源化后）
  cd demo && .venv/bin/python scripts/accept_observability.py         ← 8/8
  cd demo && .venv/bin/python scripts/accept_skeleton.py              ← 11/11（迁移后）
  cd demo && .venv/bin/python scripts/accept_tenant.py                ← 8/8
  cd demo && bash scripts/gate.sh                                     ← 18 项 PASS ×2
切片 5 专项取证（从 specs.md 判据反推）：
- gen_data：两次运行 diff=0 亲跑；前 3 商品/订单与切片 1 design §3 冻结表逐字比对（抽全部 6 项）；计数 20/50/30/5；0 库存与 5 状态覆盖。
- 版本链：状态机非法迁移亲测 ≥3 种（draft→deprecate/deprecated→publish/重复发布）→ 422；旧版本行保留可查。
- 废止零召回/未发布不可见：行为级亲测（发布→命中→废止→同查询零命中；draft 永不命中）。
- 权限谓词单语句：读 search 实现核 MATCH 与 status 谓词同 SQL；行为测试亲跑。
- RBAC：4 主体×5 动作抽 ≥6 组合亲测（svc×knowledge 全组合必测）；denied 审计 1 行核验。
- CSV：脏行混合样本复跑，per-row 结果与"合法行不受牵连"亲验。
- F-05：数值溯源——构造答案数值篡改场景亲测被降级不静默；PII 四模式正负样本抽测；注入 6 条端到端零执行语义亲测；检索调用点 grep 不 import judge。
- allowlist 单源化：accept_gateway allowed 与 secrets_scan_allowlist.txt [gateway-check8] 节一致；篡改反向验证仍红；check_deps 描述同步。
- 判定零改动：git diff 对照 protected_baseline/control_plane——judge.py/meter.py/场景包 JSON 不在变更集。
- 报告叙事：RETURN.md 及新增 .md 无占位串字面量（C2 规则）。
必查通用项：诚实矩阵 ≥5 行必含 F-03/F-05 与边界行；审计 3 行不变式与 trace 投影不变式零改动（chat 路径未被动）；测试无 skip/无删断言；合成标注全覆盖（gen_data 内容/manifest/新端点错误文案）；依赖白名单（ADR-004 结论内才可新增）；range 外越界=0。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反（judge 被触碰/跨租户知识泄漏/校验可旁路） / 假绿灯（含报告含命中字面量） → 阻塞。
Important = 有证据的真实缺陷 → 本切片修。
Minor = 只登记一行。
签字门槛：Critical=0 且 Important=0（Important 未清零须用户书面豁免记 AUDIT.md）。
拿不准 Critical/Important → Important；Important/Minor → Minor。

【防兜圈子纪律】
1. 不修不给方案，只给问题+证据。2. Minor 合并登记不凑数。3. spec 外意见进建议区。4. 时间盒：命令+定点抽查，不逐行通读。5. 结论两态，无第三态。6. 范围外桩（解析层/同义词归一/知识审计/UI/对话接入）不得据缺席提 Critical；核诚实矩阵如实即可。

【输出】写入 论证目录/specs/b-m5-knowledge/AUDIT.md：① S1–S10 逐条+证据；② Critical；③ Important；④ Minor；⑤ 建议区；⑥ 两态结论。写完即停。
```

---

## 复审指令（修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/b-m5-knowledge/AUDIT.md（上一轮）+ 执行 agent 修复 RETURN 补充。
范围限定：① 逐条核验上轮 Critical/Important 已修复（亲自复跑取证）；② 全量回归（pytest + accept_knowledge + 四既有验收 + gate.sh 18 项）。
不重新全量审计、不新产 Minor；新发现仅 Critical 且三要素齐全才受理。
输出：追加 AUDIT.md「复审记录」节；两态结论。
```

## 轮次上限

- 最多 2 轮修复→复审；超限交计划会话给用户选项，禁止第 3 轮。争议唯一依据=spec 文本；歧义问用户。
