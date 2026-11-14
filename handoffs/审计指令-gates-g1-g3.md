# 审计指令 — 门禁批次 G1–G3（specs/gates-g1-g3/）

> 派生自 docs/process/切片审计指令-模板.md（母版不直接使用，本派生件=唯一来源）。G1 与 G2/G3 分两次审计，均粘贴下方「审计指令」，范围按【审计范围】标注区分。

---

## 审计指令（整段粘贴给审计 agent）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md（§1/§3）、docs/process/G1-gate用例清单.md、docs/process/CHANGE-PLAN-S2-ADJ-v1.md、specs/gates-g1-g3/ 四件、demo/specs/gates-g1-g3/RETURN-g1.md（及 G2/G3 轮的 RETURN-g2g3.md）、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S8 逐条（本轮只审已执行部分：G1 轮=S1–S4；G2/G3 轮=S1–S8）；② AGENTS.md 铁律 1–9；③ tasks.md T-G0–T-G1-10（G1 轮）/ T-G2-*、T-G3-*（第二轮）出口定义。
不审：架构优雅度、命名风格、扩展性、spec 没要求的优化、任何新功能建议。

【发现资格（三要素缺一不可，否则不是发现，是意见）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN 结论）；c) 代码位置（文件:行）。缺一→建议区，不阻塞。

【取证命令（在论证目录执行）】
  cd demo && bash scripts/gate.sh                       ← 13 项全 PASS（G2 后 14 项、G3 后 15 项）
  cd demo && bash scripts/negative_checks.sh            ← 反向验证输出与 RETURN 记录一致
  cd demo && .venv/bin/python -m pytest tests/ -q       ← 全绿（含 tests/contract/）
G1 轮专项抽查（≥6 项，必含 3/4/5 三个数据红线项）：用例 2 反向（加 skip 能红）、用例 5（假黄金集文件能红）、用例 6（改 platform 字段能红）、用例 10（改控制面文件不更新清单能红）、用例 12（改受保护文件能红）、用例 13（契约 schema 改错能红）、ci.yml 调用同一 gate.sh（grep）、pre-commit hook 实装（core.hooksPath）。
G2/G3 轮专项：eval 60 条全过、改坏一条快照能红且输出含 case_id+request_id、gen_eval_set 确定性（跑两次 sha256 一致）、导出包 verify 全 PASS、篡改导出包能红、pen_test_tenant.py 全绿、越权 100% 拦截抽查 ≥3 例。
必查通用项：requirements 无清单外依赖；无网络出站代码（白名单=accept_skeleton/run_eval）；无 key 落盘；合成标注全覆盖（含 README/IMPLEMENTATION_STATUS 首部，C01 口径）；控制面/防削弱基线更新是否确有 tasks 授权（G1 design §4 规则）；坏样本还原完整性（negative_checks 后 git status 干净）；每任务一 commit；range 外越界改动=0。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反 / 假绿灯（只验证 pass 未验证 fail 的门禁用例按假绿灯计）→ 阻塞，必须修。
Important = 有证据的真实缺陷但不违反 S/铁律 → 本批次修。
Minor = 只登记一行，不展开、不要求修、不进复审。
签字门槛：Critical=0 且 Important=0；Important 未清零须用户书面豁免记入 AUDIT.md。
拿不准 Critical 还是 Important → 按 Important；拿不准 Important 还是 Minor → 按 Minor。

【防兜圈子纪律】
1. 不修任何东西，不给修复方案代码——只给问题+证据。
2. 不许提 spec 之外的重构/加功能/换依赖；全部进"建议区"，下一切片规划时裁决。
3. 时间盒：跑命令+定点抽查为主，不逐行通读。
4. 结论只有两种：「Critical=0 且 Important=0，可提交用户签字」或「仍有 Critical/Important，清单如下」。无第三态。
5. 桩与范围外：design §11 登记的边界（CI 未实际运行/工具层 deny 无载体/哈希链未做/not_present_in_demo/留存策略无自动执行）不得据其缺席提 Critical；核实诚实矩阵如实标注即可。

【输出】
写入论证目录/specs/gates-g1-g3/AUDIT.md（G1 轮）或追加「AUDIT-g2g3 记录」节（第二轮），结构固定：
① S 逐条 PASS/FAIL+证据；② Critical 清单；③ Important 清单；④ Minor 一行一条；⑤ 建议区；⑥ 结论（两态之一）。
写完即停止。不修复、不复审、不等待回复。
```

---

## 复审段（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/gates-g1-g3/AUDIT.md（上一轮）+ 执行 agent 的修复 RETURN 补充。
范围严格限定：① 逐条核验上轮 Critical/Important 是否已修复（亲自跑命令取证）；② 全量回归（gate.sh + pytest）确认修复没弄坏别的。
不重新通读代码、不重新全量审计、不产出新 Minor。新发现仅 Critical 且三要素齐全才受理；否则进建议区。
输出：追加 AUDIT.md「复审记录」节：每条上轮问题 已修复/未修复+证据；回归结果；结论（两态之一）。
```

## 轮次上限

- 每批次最多 2 轮"修复→复审"；第 2 轮后仍有 Critical/Important → 交计划会话给用户具体选项，禁止第 3 轮自发循环。
- 争议裁决唯一依据=spec 文本；spec 歧义问用户，不许三方互相说服。
