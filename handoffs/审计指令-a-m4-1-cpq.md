# 审计指令 — A M4-1 批次（A-S4 CPQ+F-08 计量接线）

> 派生自 docs/process/切片审计指令-模板.md（派生件=唯一来源）。grep 判据延续 A M3 修正版：分三条扫描。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
取证环境要求：无沙箱隔离（PYTHONPATH 无 shim 注入；先 env | grep PYTHONPATH 自检，有 shim 则 env -u PYTHONPATH 重跑并如实登记）；串行独占（不并发跑任何两个取证命令）；净态（取证前 lsof 8000/8001/8002；发现非本会话进程→停，按伪影假设净态复跑定性，如实登记不计发现）；写权限自检（仓库树内 touch+sqlite 临时库，0007 课三）。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、specs/a-m4-1-cpq/ 四件、docs/process/CHANGE-PLAN-A4-CPQ-v1.md、docs/product/PRD-FactoryAgent-工业知识Agent平台-v0.2.md §4.1+FR-A05 行、demo/specs/a-m4-1-cpq/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S10 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T11 的出口定义（含零依赖白名单、commit 粒度、变更单义务）。
不审：公式"合理性"调参建议、档位边界改进意见、架构优雅度、spec 没要求的优化（公式/档位=specs 冻结口径，争议走变更单不在审计场）。

【发现资格（三要素缺一不可）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN.md 结论）；c) 代码位置（文件:行）。缺一 → 建议区。

【取证命令（在 demo/ 执行；取证序列是口径的一部分不得自行重排——0013 课三）】
  .venv/bin/python -m pytest tests/ -q                       ← 全量（B 零回归+A 新族）
  bash scripts/gate.sh                                        ← 28 项 ALL PASS
  .venv/bin/python scripts/accept_a4_cpq.py                   ← 本批验收（连跑两次 rc=0）
  .venv/bin/python scripts/run_eval_factory.py                ← 60/60+三指标（连跑两次一致；步序分支后）
  .venv/bin/python scripts/run_eval.py                        ← B 主口径 60/60 零改动
  .venv/bin/python scripts/accept_skeleton.py                 ← 十一验收 11/11
  .venv/bin/python scripts/verify_traces.py                   ← 最后一步（run_eval 清场后跑）
专项取证清单（从 specs.md 判据反推）：
  S1/S3/S4 费率卡与引擎：v1.0 参数逐字 10 项+v1.1 draft 利润 0.26 亲测；手算 fixture 三组逐层全等；难档快估 refused 不给假数亲测；快估输出无 layers/签名（不进签发）亲测；QuoteFlow 实跑数字零出现（grep 3636/10161/0.00% 不在 demo 产物）。
  S5/S6 端到端与红线：询盘→草稿→issue 全链亲测；自批 403+denied 1 行亲测；状态穷举测试在位（issued→* 全拒）；未审批 verify=not_issued 亲测；签发审计恰 2 行（cpq_event→metered(quote_issued)）亲测；重复 issue 422 幂等。
  S7 bump 失效+回流验收题：publish v1.1→旧签名 rate_card_superseded 亲测；回流→bump→失效端到端可复现（accept 检查⑥独立复跑）；outcome UPSERT 覆盖语义。
  S8 解释页：逐层下钻字段（费率卡版本/工时定额来源/工艺卡引用或 null 不猜）亲测；HTML 合成标注在场；draft 页"草稿未签发"明示。
  S9 计量：chat resolved=metered(resolution) 恰 3/4 行+billable True 亲测；escalated/unresolved/denied 恒无 metered 亲测；签发 metered(quote_issued) 亲测；对账误差 0（双 event_type==billable_events GROUP BY）独立复算；recompute 对拍测试在位；既有断言同步=只增不减核验（git log -p 影响面 A 组逐处，无断言删除/放宽；test_zero_metering_invariant 反转=加严方向核验）；B 侧 run_eval/judge.py/closure/approval 零 diff。
  S10 通用：gate 28 计数（grep -c "^run " scripts/gate.sh=27 条 run 行+1 内联 pytest=28 项；G1 清单 28 行；check_doc_numbers PASS 真值 28）；base __version__=1.2.0+test_base_version 同步+两侧消费者契约 PASS；B 三角色矩阵行零 diff（git diff a-m3-signoff -- demo/base/tenants/rbac.py 仅 A 两行+注释）；judge_lite/pack 零 diff（git diff a-m3-signoff 为空）；cpq_event detail 形状与变更单§4 登记文本逐字一致。
必查通用项（grep 判据分三条扫描）：
  ①grep -rn "datetime.now\|datetime.utcnow" demo/apps/factory/ | wc -l  → 0（base/clock 例外=设计单点）
  ②grep -rn "apps\.service" demo/apps/factory/ | wc -l  → 0
  ③grep -rn "import apps\|from apps" demo/base/ | wc -l  → 0
  其余：check_secrets/check_network（新脚本白名单+2=变更单⑥登记口径）/check_deps/check_labels/check_no_skip/check_protected/check_control_plane 全 PASS；requirements 无新增（diff a-m3-signoff 为空）；合成标注（CPQ 表族 synthetic/解释页 HTML/manifest+诚实矩阵 ≥5 行必含桩话术行）；测试无 skip/无期望值被改/无断言被删。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反（含未经审批可签发/自批放行/快估假数）/ 假绿灯 / 判定语义被改（judge_lite/pack 非零 diff）/ B 侧回归 / 审计形状与契约第 11 例不一致 → 阻塞必修。
Important = 有证据的真实缺陷但不违反 S/铁律 → 本切片修。
Minor = 一行登记，不展开不修不进复审。
签字门槛：Critical=0 且 Important=0。拿不准 Important/Minor → 按 Minor。

【防兜圈子纪律】
1. 不修不写方案，只给问题+证据。2. Minor 不凑数。3. spec 外建议（含公式结构/档位边界/快估语义改进/端点扩展）全进"建议区"。4. 时间盒=跑命令+定点抽查。5. 结论两态：「Critical=0 且 Important=0，可提交用户签字」/「仍有 Critical/Important，清单如下」。6. specs 明示范围外（A-S5/S6/S7/多工艺域/真模型轨/pack 意图/拒单态/收费/A 影子/剧本更新等）不得据缺席提 Critical，核实诚实矩阵如实标注即可；挂起/留空不猜（process_card null 等）=机制如实输出，不是缺陷。

【输出】
写入论证目录/specs/a-m4-1-cpq/AUDIT.md，结构固定：① S1–S10 逐条 PASS/FAIL+证据；② Critical；③ Important；④ Minor 一行一条；⑤ 建议区；⑥ 结论（两态之一）。取证环境说明（伪影定性）如实前置。写完即停止，不修复不复审。
```

## 复审段（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/a-m4-1-cpq/AUDIT.md（上轮）+修复 commit 清单+demo/specs/a-m4-1-cpq/RETURN.md 修复段。
只核验：上轮 Critical/Important 逐条（亲自复跑三要素命令）+全量回归（pytest/gate 28/accept_a4_cpq/run_eval_factory 60/60/run_eval 60/60）。不重新全量审计；新发现仅 Critical 且三要素齐全才受理。结论两态同上。写入 specs/a-m4-1-cpq/AUDIT-fix1.md。写完即停止。
```
