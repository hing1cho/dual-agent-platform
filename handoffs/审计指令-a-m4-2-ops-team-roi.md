# 审计指令 — A M4-2 批次（设备工单+报价小组+ROI 看板）

> 派生自 docs/process/切片审计指令-模板.md（派生件=唯一来源；模板已含取证序列纪律=对账类取证紧邻重放 runner——A M4-1 建议 1 固化）。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
取证环境要求：无沙箱隔离（PYTHONPATH 自检，有 shim 则 env -u PYTHONPATH 重跑并如实登记）；串行独占；净态（取证前 lsof 8000/8001/8002；非本会话进程→停，按伪影假设净态复跑定性）；**取证序列纪律：verify_traces 等对账类取证紧邻重放 runner（runner 步骤 0 同时清 audit+trace），两者之间不插入其他取证命令**（0013 课三+A M4-1 建议 1 模板固化；假红先按伪影假设净态复跑定性）。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、specs/a-m4-2-ops-team-roi/ 四件、docs/process/CHANGE-PLAN-A4-2-v1.md、demo/specs/a-m4-2-ops-team-roi/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S7 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T09 的出口定义（含零依赖白名单、commit 粒度、变更单义务）。
不审：架构优雅度、指标公式调参、扩展性建议、spec 没要求的优化。

【发现资格（三要素缺一不可）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN.md 结论）；c) 代码位置（文件:行）。缺一 → 建议区。

【取证命令（在 demo/ 执行）】
  .venv/bin/python -m pytest tests/ -q                       ← 全量（B 零回归+A 新族）
  bash scripts/gate.sh                                        ← 29 项 ALL PASS
  .venv/bin/python scripts/accept_a4_2.py                     ← 本批验收（连跑两次 rc=0）
  .venv/bin/python scripts/run_eval_factory.py                ← 60/60+三指标（连跑两次一致）
  .venv/bin/python scripts/run_eval.py                        ← B 主口径 60/60 零改动
  .venv/bin/python scripts/accept_skeleton.py                 ← 十一验收 11/11
  .venv/bin/python scripts/verify_traces.py                   ← 紧邻 run_eval 之后执行
专项取证清单（从 specs.md 判据反推）：
  S1 pack：maintenance 加载亲测+E6 错装拒载亲测+控制面哈希不变亲测（accept_scenepack 既有检查零回归）。
  S2 工单：状态机穷举亲测+双步办结反题亲测（未 confirm 直接 close=422）+时钟注入（grep ①）+MW- ID 与 WO- 不撞核验+零命中拒答转补录（WO- 衔接）亲测。
  S3 回填：回填前检索不命中→draft→publish→命中 双态亲测；无旁路直写核验（grep 路由表仅六端点）。
  S4 团队：team_handover 审计行数==交接次数亲测+trace 主 span 投影==team_handover 序列+难档终止如实亲测+**不可绕过反题亲测（engineer token 调 issue_quote=403）**+产出 vs 独立 costing 逐层对拍误差 0 亲测+TR- ID 契约+**model 轨**：核算员恒确定性结构断言亲测（team.py 核算段无 gateway 调用 grep）/role prompt 在版本库（apps/factory/roles/ 不在代码字符串）/model 输出经规则校验器才入库（篡改反题：非法枚举被拒）/降级留痕（无 key 分支 reason=key_ref_unset）亲测/双口径并记与铁律 9 标注核验/余额预检留痕（402=挂起登记不阻塞主批）。
  S5 ROI：四指标带 n/分母/窗口/来源在场+独立 SQL 复算对账误差 0 亲测+截尾样本单列+知识命中率恒挂起（响应含 suspended 不含估计值）亲测+拒答率口径文档注明与 #19 不互算。
  S6 base v1.3：grep '"1.3.0"' demo/base/__init__.py；两侧契约测试全绿；rbac diff=仅 A 角色加行（B 三角色行零 diff 逐行核验）；底座冻结记录 v1.3 条目在场。
  S7 通用：gate 29 计数（26 条 run 行+1 内联=29；G1 清单 29 行；check_doc_numbers PASS）；阈值表 #20 新行与变更单③一致带 provisional；**计数行四处同步核验**（CONSTRAINTS/G1/README/AGENTS 文档地图）。
必查通用项（grep 判据**分三条扫描**）：
  ①grep -rn "datetime.now\|datetime.utcnow" demo/apps/factory/ | wc -l  → 0
  ②grep -rn "apps\.service" demo/apps/factory/ | wc -l  → 0
  ③grep -rn "import apps\|from apps" demo/base/ | wc -l  → 0
  其余：check_secrets/check_network/check_deps/check_labels/check_no_skip/check_health/check_golden_deny 全 PASS；judge_lite.py/machining pack/B 消费面对 a-m4-1-signoff 零 diff（git diff 逐文件）；requirements 无新增依赖；合成标注（种子/看板 HTML/诚实矩阵 ≥5 行必含桩话术行）；测试无 skip/无期望值被改/无断言被删（逐处核对方向性只增不减）；跨租户 absence 抽查。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反 / 假绿灯 / 判定语义被改 / 人类签发可被编排绕过 / B 侧回归 → 阻塞必修。
Important = 有证据的真实缺陷但不违反 S/铁律 → 本批修。
Minor = 一行登记，不展开不修不进复审。
签字门槛：Critical=0 且 Important=0。拿不准 Important/Minor → 按 Minor。

【防兜圈子纪律】
1. 不修不写方案，只给问题+证据。2. Minor 不凑数。3. spec 外建议（含指标公式/编排架构改进）全进"建议区"。4. 时间盒=跑命令+定点抽查。5. 结论两态。6. specs 明示范围外（真模型轨/预测性维护/B 侧改动/知识命中率出数/ERP 连接器等）不得据缺席提 Critical，核实诚实矩阵如实标注即可；挂起指标=机制如实输出，不是缺陷。

【输出】
写入论证目录/specs/a-m4-2-ops-team-roi/AUDIT.md，结构固定：① S1–S7 逐条 PASS/FAIL+证据；② Critical；③ Important；④ Minor 一行一条；⑤ 建议区；⑥ 结论（两态之一）。取证环境说明（伪影定性）如实前置。写完即停止，不修复不复审。
```

## 复审段（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/a-m4-2-ops-team-roi/AUDIT.md（上轮）+修复 commit 清单+demo/specs/a-m4-2-ops-team-roi/RETURN.md 修复段。
只核验：上轮 Critical/Important 逐条（亲自复跑三要素命令）+全量回归（pytest/gate 29/run_eval_factory/run_eval）。不重新全量审计；新发现仅 Critical 且三要素齐全才受理。结论两态同上。写入 specs/a-m4-2-ops-team-roi/AUDIT-fix1.md。写完即停止。
```
