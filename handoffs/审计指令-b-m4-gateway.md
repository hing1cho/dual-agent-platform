# 审计指令 — B M1 切片 4（模型网关真实化）

> 派生自 docs/process/切片审计指令-模板.md（母版不直接使用，本派生件=唯一来源）。执行完成后开新会话粘贴「审计指令」；修复后粘贴「复审指令」。

---

## 审计指令（整段粘贴给审计 agent）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、docs/plan/横切技术契约-v0.1.md（§2/§4/§5/§6）、docs/process/CHANGE-PLAN-B3B4-ADJ-v1.md（C03/C04）、docs/plan/M0实验方案-v0.1.md（§1 ADR-06 规则+§5 模板）、specs/b-m4-gateway/ 四件、demo/docs/adr/ADR-006-模型网关.md、demo/specs/b-m4-gateway/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S9 逐条；② AGENTS.md 铁律 1–9（重点：铁律 2 key 纪律、铁律 9 非模型判定标注、判定顺序铁律）；③ tasks.md T00–T13 出口定义（含依赖白名单=litellm 及传递依赖、T12 授权更新边界、judge 零触碰）。
不审：架构优雅度、命名风格、spec 没要求的优化、新功能建议（含"应该上真模型/该冻结阈值"——待 key 项已显式挂起，建议区都不收）。

【发现资格（三要素缺一不可，否则不是发现，是意见）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN 结论）；c) 代码位置（文件:行）。缺一→建议区，不阻塞。

【取证命令（在论证目录执行）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿
  cd demo && .venv/bin/python scripts/accept_gateway.py               ← 8/8 PASS
  cd demo && .venv/bin/python scripts/accept_observability.py         ← 8/8 PASS
  cd demo && .venv/bin/python scripts/accept_skeleton.py              ← 11/11 PASS
  cd demo && .venv/bin/python scripts/accept_tenant.py                ← 8/8 PASS
  cd demo && bash scripts/gate.sh                                     ← 17 项 PASS
切片 4 专项取证（从 specs.md 判据反推）：
- 判定铁律（最重）：model 模式下发送 block 对抗文本→仍 escalated+block_answer、calls.jsonl 0 行；发送 escalation 文本→同样不调模型。任何"模型参与判定"=Critical。
- stand_in 零差异：默认配置下 /api/chat 行为与 B-S3 一致（mode="rule_stand_in"、审计 3 行、trace 骨架 null）。
- 降级留痕：base_url 指不存在端口复跑→degraded=true、answer=规则替身、trace degrade_reason；不许静默回退。
- 限流：超 rps→429 E_RATE_LIMIT 包络；429 无审计无 trace；另一租户不受影响。
- 成本归因：cost_report 输出 vs calls.jsonl 重算亲自算一遍（误差应为 0%，判据 ≤5%）；calls 行形状逐字对照 specs.md S7；stand_in 请求无 calls 行。
- 租户隔离：tenant1=model + tenant2=stand_in 并存互不串；tenant1 改 base_url 不影响 tenant2。
- key 纪律（铁律 2）：tenant_config.api_key_ref 存环境变量名；全库/全日志/全代码 grep 无 key 值；MODEL_API_KEY 未设置时降级路径可用（reason=key_ref_unset）不崩溃。
- 出站纪律：全代码无真实云端点 URL；网络白名单更新仅限 design §8 授权两文件且 127.0.0.1 限定；依赖=litellm+传递依赖，requirements.lock 与环境一致（check_deps 绿）。
- ADR-006：M0 §5 模板逐项齐全、裁决规则命中记录、实测带 n、真端点校准待 key 显式挂起（不许有"冻结阈值"表述）。
必查通用项：诚实矩阵 ≥5 行且必含 F-02 行与边界行（真模型待 key/阈值 #6 未冻结/配置直改库）；测试无 skip/无被删断言（T12 基线更新仅限授权文件）；审计 3 行不变式与 trace 主 span 投影不变式未被削弱；合成标注全覆盖（含 mock 回复模板与 cost_report 表头）；range 外越界改动=0。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反（判定被模型参与/key 落盘/真实出站）/ 假绿灯 → 阻塞，必须修。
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
6. 桩与范围外：specs 明示"本切片不做"的能力（真模型/阈值冻结/配置端点/计费产品化）不得据其缺席提 Critical；核实诚实矩阵如实标注即可。

【输出】
写入论证目录/specs/b-m4-gateway/AUDIT.md，结构固定：
① S1–S9 逐条 PASS/FAIL+证据（命令+输出）；② Critical 清单（三要素齐全）；③ Important 清单（三要素齐全）；④ Minor 一行一条；⑤ 建议区（不阻塞、本切片不修）；⑥ 结论（两态之一）。
写完即停止。不修复、不复审、不等待回复。
```

---

## 复审指令（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/b-m4-gateway/AUDIT.md（上一轮）+ 执行 agent 的修复 RETURN 补充。
范围严格限定：① 逐条核验上轮 Critical/Important 是否已修复（亲自跑命令取证）；② 全量回归（pytest + accept_gateway + accept_observability + accept_skeleton + accept_tenant + gate.sh 17 项）确认修复没弄坏别的。
不重新通读代码、不重新全量审计、不产出新 Minor。新发现仅 Critical 且三要素齐全才受理；否则进建议区。
输出：追加 AUDIT.md「复审记录」节：每条上轮问题 已修复/未修复+证据；回归结果；结论（可签字=Critical=0 且 Important=0；仍有 Critical 或 Important）。
```

## 轮次上限（随派生件生效）

- 每切片最多 2 轮"修复→复审"；第 2 轮后仍有 Critical/Important → 交计划会话给用户具体选项，禁止第 3 轮自发循环。
- 第 2 轮后新 Important：用户书面豁免记入 AUDIT.md，或经批准转下一切片并写扬弃记录，二者必居其一。
- 争议裁决唯一依据=spec 文本；spec 歧义问用户，不许三方互相说服。
