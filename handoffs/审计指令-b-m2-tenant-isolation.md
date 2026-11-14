# 审计指令 — B M1 切片 2（租户隔离真实化）

> 派生自 docs/process/切片审计指令-模板.md（母版不直接使用，本派生件=唯一来源）。执行完成后开新会话粘贴「审计指令」；修复后粘贴「复审指令」。

---

## 审计指令（整段粘贴给审计 agent）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、docs/plan/横切技术契约-v0.1.md（§2/§6）、docs/process/CHANGE-PLAN-S2-ADJ-v1.md、specs/b-m2-tenant-isolation/ 四件、demo/specs/b-m2-tenant-isolation/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S10 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T14 出口定义（含依赖白名单、commit 粒度、S9 迁移"只增不减"）。
不审：架构优雅度、命名风格、扩展性、spec 没要求的优化、任何新功能建议。

【发现资格（三要素缺一不可，否则不是发现，是意见）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN 结论）；c) 代码位置（文件:行）。缺一→建议区，不阻塞。

【取证命令（在论证目录执行）】
  cd demo && .venv/bin/python -m pytest tests/ -q                     ← 全绿含渗透套件
  cd demo && .venv/bin/python scripts/accept_tenant.py                ← 8/8 PASS
  cd demo && .venv/bin/python scripts/accept_skeleton.py              ← 11/11 PASS（迁移后）
  cd demo && bash scripts/gate.sh                                     ← 13 项 PASS
切片 2 专项取证（从 specs.md 判据反推）：
- 渗透复跑：无 token→401+denied 1 行；viewer 调 chat→403；svc 调 dashboard→403；agent_1 访问 tenant2 session→404 且存在/不存在两响应逐字节一致；admin_1 dashboard HTML 不含 "retail_demo_2"；伪造/revoked token→401；路径穿越 4 例拒绝。
- 权限矩阵：随机抽 ≥5 组合亲自复跑（4 主体×3 动作）。
- 席位：tenant2 第三并发登录→403，登出释放后可登录。
- 错误包络：任一错误响应体恰含 code/message/request_id 三键，message 无堆栈/密钥。
- denied 审计：detail 仅 error_code/reason 两键（契约 §6 C02）；成功路径 3 行不变式。
- 种子逐字：design §2 主体表（2 租户/6 用户/2 服务账号/密码值）与代码一致。
必查通用项：诚实矩阵 ≥5 行且必含 F-01 行与边界标注行；requirements 无清单外依赖；无网络出站代码；无 key 落盘；合成标注全覆盖（README/IMPLEMENTATION_STATUS 首部=C01）；测试无 skip/无被删断言（对照 protected_baseline 与 G1 基线：T13 更新是否仅限授权文件）；既有 4 个测试文件的逻辑断言强度未下降（S9 只增不减——抽查 test_judge/test_meter 断言仍在）；每 request_id 审计行数=specs 约定；range 外越界改动=0。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反 / 假绿灯（含 S9 迁移中删断言/降强度）→ 阻塞，必须修。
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
6. 桩与范围外：specs 明示"本切片不做"的能力（审批分离/用户管理 UI/HTTPS/token 哈希存储/多 Agent 编排）不得据其缺席提 Critical；核实诚实矩阵如实标注即可。

【输出】
写入论证目录/specs/b-m2-tenant-isolation/AUDIT.md，结构固定：
① S1–S10 逐条 PASS/FAIL+证据（命令+输出）；② Critical 清单（三要素齐全）；③ Important 清单（三要素齐全）；④ Minor 一行一条；⑤ 建议区（不阻塞、本切片不修）；⑥ 结论（两态之一，Important 必须清零）。
写完即停止。不修复、不复审、不等待回复。
```

---

## 复审指令（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/b-m2-tenant-isolation/AUDIT.md（上一轮）+ 执行 agent 的修复 RETURN 补充。
范围严格限定：① 逐条核验上轮 Critical/Important 是否已修复（亲自跑命令取证）；② 全量回归（pytest + accept_tenant + accept_skeleton + gate.sh）确认修复没弄坏别的。
不重新通读代码、不重新全量审计、不产出新 Minor。新发现仅 Critical 且三要素齐全才受理；否则进建议区。
输出：追加 AUDIT.md「复审记录」节：每条上轮问题 已修复/未修复+证据；回归结果；结论（可签字=Critical=0 且 Important=0；仍有 Critical 或 Important）。
```

## 轮次上限（随派生件生效）

- 每切片最多 2 轮"修复→复审"；第 2 轮后仍有 Critical/Important → 交计划会话给用户具体选项，禁止第 3 轮自发循环。
- 第 2 轮后新 Important：用户书面豁免记入 AUDIT.md，或经批准转下一切片并写扬弃记录，二者必居其一。
- 争议裁决唯一依据=spec 文本；spec 歧义问用户，不许三方互相说服。
