# 审计指令 — B M1 切片 1（行走骨架）· 独立文件

> 用法：执行 agent 交回 RETURN.md 后，用户开一个**全新会话**（审计 agent），把下面整段粘贴进去。审计会话不需要本对话任何上下文。
> 本文件是切片 1 审计指令的唯一来源（交接指令中的旧嵌入版已废止，以本文件为准）。
> 设计目标：审计是**有边界的合规核验**，不是开放式代码评审。防"审计/修改过度、兜圈子改没用的东西"的机制全部内嵌在指令里，审计 agent 无需读 PLAYBOOK 也受约束。

---

## 审计指令（整段粘贴给审计 agent）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14（下称论证目录）。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、specs/b-m1-skeleton/ 四件（proposal/specs/design/tasks）、demo/specs/b-m1-skeleton/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审这三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S9 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T12 的出口定义（含依赖白名单、commit 粒度）。
不审：架构优雅度、命名风格、"将来可能用到"的扩展性、spec 没要求的性能优化、任何新功能建议。

【发现资格（三要素缺一不可，否则不是发现，是意见）】
每个问题必须同时给出：a) 违反的 spec 条款/铁律编号（精确到 Sx/第几条）；b) 可复现命令+实际输出（亲自跑，不采信 RETURN.md 的结论）；c) 代码位置（文件:行）。
给不出三要素的 → 写进"建议区"，不分级、不阻塞、本切片不修。

【取证命令（在论证目录执行）】
  cd demo && .venv/bin/python -m pytest tests/ -q
  cd demo && .venv/bin/python scripts/accept_skeleton.py
另：抽查 ≥5 行诚实矩阵与代码实况一致，**其中必查「写操作=未做（桩话术）」一行——不得把 resolved 写成退款已执行**（specs.md S3/S9；真实执行器属 B-S8 范围外，不得据此提 Critical）；核验 T05/T06 红绿证据；**判定顺序逐条核验四级**（escalation 优先于包级 block；包级 block 优先于 intent；block 命中即 `escalated`、answer 取 `block_answer`、`detail.intent=null`、不渲染任何意图模板；都不中走 fallback）——取证用检查 3 / 3b / 4 与 `tests/test_judge.py`，缺 block 拦截即属 S2 FAIL（**Critical**）；每个 request_id 审计日志恰好 3 行（resolved=metered，其余=responded，specs.md S5）；requirements.lock.txt 无清单外依赖；无网络出站代码；无 key 落盘；合成标注全覆盖；测试无 skip/无被改期望值/无被删断言（防假绿灯）。

【分级与处置绑定（分级不是形容词，是处置指令）】
Critical = S1–S9 任一 FAIL / 铁律违反 / 假绿灯 → 阻塞，必须修。
Important = 有证据的真实缺陷但不违反 S/铁律（如错误处理漏洞会被下切片踩到）→ 本切片修，逐条给三要素。
**签字门槛：Critical=0 且 Important=0；若 Important 未清零，必须由用户书面豁免并写入 AUDIT.md，否则不得给“可签字”结论。**
Minor = 风格/可读性/吹毛求疵 → 只登记一行，不展开论述、不要求修、不进复审。
拿不准 Critical 还是 Important → 按 Important。拿不准 Important 还是 Minor → 按 Minor。

【防兜圈子纪律（对你自己的硬约束）】
1. 你不修任何东西，也不给"修复方案代码"——只给问题+证据。修复是执行 agent 的事。
2. 第二段代码质量评审只允许产出 Critical/Important；Minor 合并登记，总量不设下限也不凑数。
3. 不许提 spec 之外的重构/加功能/换依赖要求；这类想法全部进"建议区"，由计划会话在下一切片规划时裁决，本切片一律不动。
4. 时间盒：以跑命令+定点抽查为主，不逐行通读全部代码；审计不是重新实现一遍。
5. 你的结论只有两种：「Critical=0 且 Important=0，可提交用户签字」或「仍有 Critical/Important，清单如下」。不存在"基本可以但建议再打磨"这种第三态。

【输出】
写入论证目录/specs/b-m1-skeleton/AUDIT.md，结构固定：
① S1–S9 逐条 PASS/FAIL+证据（命令+输出）；② Critical 清单（三要素齐全）；③ Important 清单（三要素齐全）；④ Minor 一行一条；⑤ 建议区（不阻塞、本切片不修）；⑥ 结论（两种之一，且 Important 必须清零）。
写完即停止。不修复、不复审、不等待回复。
```

---

## 复审指令（仅当有 Critical/Important 修复后，开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/b-m1-skeleton/AUDIT.md（上一轮）+ 执行 agent 的修复 RETURN 补充。
范围严格限定：① 逐条核验上轮 Critical/Important 是否已修复（亲自跑命令取证）；② 全量回归（pytest + accept_skeleton.py）确认修复没弄坏别的。
不重新通读代码、不重新做全量审计、不产出新 Minor。新发现只有 Critical 且三要素齐全才允许提出；否则一律进建议区。
输出：追加到 AUDIT.md「复审记录」节：每条上轮问题 已修复/未修复+证据；回归结果；结论（可签字=Critical=0 且 Important=0；仍有 Critical 或 Important）。
```

---

## 轮次上限与裁决（用户与计划会话遵守）

- **每切片最多 2 轮"修复→复审"**。第 2 轮后仍有 Critical/Important → 不再循环，交回计划会话，由计划会话给用户**具体选项**（改实现方案 / 经用户批准改 spec / 缩小本切片范围），用户拍板。禁止第 3 轮自发循环。
- 争议裁决唯一依据=spec 文本。spec 歧义 → 问用户，不许执行/审计/计划三方互相说服兜圈；spec 变更必须用户批准（不许"改 spec 迁就代码"，也不许"改 spec 迁就审计意见"）。
- Minor 与建议区的内容：本切片一律不修。计划会话在下一切片规划时统一裁决"采纳进 spec / 明确不采纳（写扬弃记录）"，不许悬而未决地反复提起。
- 计划会话（我）同样受约束：不因审计"建议"追加任务、不重写已派发 spec、不追求审计报告"好看"。审计的目的是放行判定，不是产出改进清单。

## 提醒机制

用户带 RETURN.md 回到计划会话时，计划会话**第一动作=提醒派审计**（粘贴本文件「审计指令」），然后才谈签收。无 AUDIT.md 不进入签字环节。