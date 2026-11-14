# 审计指令 — B M1 切片 3（可观测真实化）

> 派生自 docs/process/切片审计指令-模板.md（母版不直接使用，本派生件=唯一来源）。执行完成后开新会话粘贴「审计指令」；修复后粘贴「复审指令」。

---

## 审计指令（整段粘贴给审计 agent）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、docs/plan/横切技术契约-v0.1.md（§2/§6）、docs/process/CHANGE-PLAN-B3B4-ADJ-v1.md（C01/C02/C03/C04）、specs/b-m3-observability/ 四件、demo/specs/b-m3-observability/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S8 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T10 出口定义（含依赖白名单、commit 粒度、judge"只加字段不改逻辑"、S7 迁移"只增不减"）。
不审：架构优雅度、命名风格、扩展性、spec 没要求的优化、任何新功能建议（含"应该上 Langfuse/哈希链/告警"——C01 已裁决，建议区都不收）。

【发现资格（三要素缺一不可，否则不是发现，是意见）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN 结论）；c) 代码位置（文件:行）。缺一→建议区，不阻塞。

【取证命令（在论证目录执行）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && .venv/bin/python scripts/accept_observability.py         ← 8/8 PASS
  cd demo && .venv/bin/python scripts/accept_skeleton.py              ← 11/11 PASS
  cd demo && .venv/bin/python scripts/accept_tenant.py                ← 8/8 PASS
  cd demo && bash scripts/gate.sh                                     ← 16 项 PASS
切片 3 专项取证（从 specs.md 判据反推）：
- trace 形状：抽 ≥3 个 request_id，逐行对照契约 §6 C02（行级五键+answer_source；主/子 span 形状；gateway span 骨架值 usage/cost null）。
- 主 span 投影不变式：任取 ≥3 request_id，过滤子 span 后 step 序列==审计序列（received→judged→metered/responded）。
- 判定依据回溯：block 对抗文本（"我要退这个已拆封的商品"）→ trace 含 judge:block 子 span hit=true+命中词、judged intent=null；escalation 命中时无后续层命中 span。
- judge 零改动核验：对照 protected_baseline 与既有 test_judge 断言（不得变更既有断言，只允许新增 hits 相关测试）。
- denied 双写：无 token→401+denied 审计 1 行+denied trace 1 行；422/404(E_TENANT_UNKNOWN)→审计 0 行 trace 0 行。
- trace 端点：admin_1 查本租户→200；查 tenant2→404 与不存在逐字节一致；svc→403；denied 审计 1 行。
- verify_traces 篡改反向：复制 trace.jsonl→删/改 1 处→--trace 指副本→红。**不采信 RETURN，亲自跑**。
- 无 Langfuse：grep 仓库无 langfuse 依赖/导入（C01 改判合规）。
必查通用项：诚实矩阵 ≥5 行且必含 F-06 行与边界标注行（无 Langfuse/无哈希链/无告警/检索与真模型回溯待后续）；requirements 无清单外依赖（零新增）；无 key 落盘；合成标注全覆盖（README/IMPLEMENTATION_STATUS 首部）；测试无 skip/无被删断言（T09 基线更新是否仅限授权文件）；审计 3 行不变式未被削弱（test_audit/accept_skeleton 原样全绿）；range 外越界改动=0。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反 / 假绿灯（含 judge 判定逻辑被改动/删断言/trace 形状偏离 C02）→ 阻塞，必须修。
Important = 有证据的真实缺陷但不违反 S/铁律 → 本切片修，逐条给三要素。
Minor = 只登记一行，不展开、不要求修、不进复审。
签字门槛：Critical=0 且 Important=0；Important 未清零须用户书面豁免并写入 AUDIT.md。
拿不准 Critical 还是 Important → 按 Important；拿不准 Important 还是 Minor → 按 Minor。

【防兜圈子纪律】
1. 不修任何东西，不给修复方案代码——只给问题+证据。
2. Minor 合并登记，总量不设下限也不凑数。
3. 不许提 spec 之外的重构/加功能/换依赖；全部进"建议区"，下一切片规划时裁决。
4. 时间盒：跑命令+定点抽查为主，不逐行通读全部代码。
5. 结论只有两种：「Critical=0 且 Important=0，可提交用户签字」或「仍有 Critical/Important，清单如下」。无第三态。
6. 桩与范围外：specs 明示"本切片不做"的能力（Langfuse/哈希链/告警/检索回溯/模型调用回溯/可视化 UI）不得据其缺席提 Critical；核实诚实矩阵如实标注即可。

【输出】
写入论证目录/specs/b-m3-observability/AUDIT.md，结构固定：
① S1–S8 逐条 PASS/FAIL+证据（命令+输出）；② Critical 清单（三要素齐全）；③ Important 清单（三要素齐全）；④ Minor 一行一条；⑤ 建议区（不阻塞、本切片不修）；⑥ 结论（两态之一）。
写完即停止。不修复、不复审、不等待回复。
```

---

## 复审指令（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/b-m3-observability/AUDIT.md（上一轮）+ 执行 agent 的修复 RETURN 补充。
范围严格限定：① 逐条核验上轮 Critical/Important 是否已修复（亲自跑命令取证）；② 全量回归（pytest + accept_observability + accept_skeleton + accept_tenant + gate.sh 16 项）确认修复没弄坏别的。
不重新通读代码、不重新全量审计、不产出新 Minor。新发现仅 Critical 且三要素齐全才受理；否则进建议区。
输出：追加 AUDIT.md「复审记录」节：每条上轮问题 已修复/未修复+证据；回归结果；结论（可签字=Critical=0 且 Important=0；仍有 Critical 或 Important）。
```

## 轮次上限（随派生件生效）

- 每切片最多 2 轮"修复→复审"；第 2 轮后仍有 Critical/Important → 交计划会话给用户具体选项，禁止第 3 轮自发循环。
- 第 2 轮后新 Important：用户书面豁免记入 AUDIT.md，或经批准转下一切片并写扬弃记录，二者必居其一。
- 争议裁决唯一依据=spec 文本；spec 歧义问用户，不许三方互相说服。
