# 审计指令 — A M3 切片（问答评测）

> 派生自 docs/process/切片审计指令-模板.md（派生件=唯一来源）。grep 判据延续 A M2 修正版：**分三条扫描**（A M1 建议区 1 落地）。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
取证环境要求：无沙箱隔离（PYTHONPATH 无 shim 注入；先 env | grep PYTHONPATH 自检，有 shim 则 env -u PYTHONPATH 重跑并如实登记）；串行独占（不并发跑任何两个取证命令）；净态（取证前 lsof 8000/8001/8002；发现非本会话进程→停，按伪影假设净态复跑定性，如实登记不计发现）。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、specs/a-m3-qa-eval/ 四件、docs/process/CHANGE-PLAN-A3-EVAL-v1.md、demo/specs/a-m3-qa-eval/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S9 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T09 的出口定义（含零依赖白名单、commit 粒度、变更单义务）。
不审：架构优雅度、置信度公式调参建议、扩展性建议、spec 没要求的优化。

【发现资格（三要素缺一不可）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN.md 结论）；c) 代码位置（文件:行）。缺一 → 建议区。

【取证命令（在 demo/ 执行）】
  .venv/bin/python -m pytest tests/ -q                       ← 全量（B 零回归+A 新族）
  bash scripts/gate.sh                                        ← 27 项 ALL PASS
  .venv/bin/python scripts/accept_a3_qa.py                    ← 本片验收（连跑两次 rc=0）
  .venv/bin/python scripts/run_eval_factory.py                ← 60/60+三指标（连跑两次结果一致）
  .venv/bin/python scripts/run_eval.py                        ← B 主口径 60/60 零改动
  .venv/bin/python scripts/accept_skeleton.py                 ← 十一验收 11/11
专项取证清单（从 specs.md 判据反推）：
  S1/S2 RAG：答出必带 citations 亲测（空 citations→拒答）；低置信拒答亲测；数字溯源失败降级拒答亲测；judge_lite 零 diff（git diff am2-signoff -- demo/apps/factory/judge_lite.py 为空）。
  S3 工单：同 query 幂等复用亲测；retest 绿→resolved 亲测；仍拒→open 保持；无人工关闭端点核验（grep 路由表）；跨租户 404 逐字节。
  S4 审计形状：pack 路径恰 3 行/RAG 答出与拒答恰 4 行（received→judged→retrieved→responded）亲测；judged detail 零改动核验；trace 主 span 投影==步序；test_factory_chat 既有断言同步=只增不减核验（git log -p 该文件逐处核对，无断言删除/放宽）。
  S5/S6 评测集与 runner：生成器两次 diff=0 亲测；60/60；三指标报告带 n 与分母定义在场；反向红亲测（临时削弱 CONF_FLOOR→误拒率红→还原+hash 复位核验）；runner 步骤 0 清场核验。
  S7 黄金集：GA60 缺文件→missing 输出亲测；空标注→suspended 不填估计值亲测；schema 七列冻结核验；"同人隔时重标"措辞在场；私藏 A10 指针=仅登记不入分母。
  S8 公开集：转录件头强制字段（来源 URL/官方标题/转录日期/公开数据集派生标注）核验；sha256 校验亲测（篡改一字段→挂起不判）；派生 20 题两次 diff=0；demo 运行零出站（check_network PASS+grep 转录件无出站调用）；C-MAPSS 处置与决策点 1 拍板一致。
  S9 通用：gate 27 计数（grep -c "^run " scripts/gate.sh=26 条 run 行+1 内联 pytest=27 项；G1 清单 27 行；check_doc_numbers PASS）；阈值表 #19 新行+#7 注记与 CHANGE-PLAN-A3-EVAL-v1 一致且带 provisional 状态。
必查通用项（grep 判据**分三条扫描**）：
  ①grep -rn "datetime.now\|datetime.utcnow" demo/apps/factory/ | wc -l  → 0（base/clock 例外=设计单点，base/ 不在扫描域）
  ②grep -rn "apps\.service" demo/apps/factory/ | wc -l  → 0
  ③grep -rn "import apps\|from apps" demo/base/ | wc -l  → 0
  其余：check_secrets/check_network/check_deps/check_labels/check_no_skip/check_health 全 PASS；requirements 无新增依赖（diff am2-signoff 为空=零新增）；合成标注（评测集 manifest+诚实矩阵 ≥5 行且必含桩话术行）；测试无 skip/无期望值被改/无断言被删（test_factory_chat 同步处逐处核对方向性）；跨租户 absence 抽查。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反 / 假绿灯 / 判定语义被改（judge_lite 非零 diff）/ B 侧回归 → 阻塞必修。
Important = 有证据的真实缺陷但不违反 S/铁律 → 本切片修。
Minor = 一行登记，不展开不修不进复审。
签字门槛：Critical=0 且 Important=0。拿不准 Important/Minor → 按 Minor。

【防兜圈子纪律】
1. 不修不写方案，只给问题+证据。2. Minor 不凑数。3. spec 外建议（含置信度权重调参/公式改进）全进"建议区"。4. 时间盒=跑命令+定点抽查。5. 结论两态：「Critical=0 且 Important=0，可提交用户签字」/「仍有 Critical/Important，清单如下」。6. specs 明示范围外（真模型轨/混合检索/G-A60 标注执行/成本题/设备工单/B 侧改动/剧本更新等）不得据缺席提 Critical，核实诚实矩阵如实标注即可；黄金集挂起/公开集挂起=机制如实输出，不是缺陷。

【输出】
写入论证目录/specs/a-m3-qa-eval/AUDIT.md，结构固定：① S1–S9 逐条 PASS/FAIL+证据；② Critical；③ Important；④ Minor 一行一条；⑤ 建议区；⑥ 结论（两态之一）。取证环境说明（伪影定性）如实前置。写完即停止，不修复不复审。
```

## 复审段（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/a-m3-qa-eval/AUDIT.md（上轮）+修复 commit 清单+demo/specs/a-m3-qa-eval/RETURN.md 修复段。
只核验：上轮 Critical/Important 逐条（亲自复跑三要素命令）+全量回归（pytest/gate 27/run_eval_factory 60/60/run_eval 60/60）。不重新全量审计；新发现仅 Critical 且三要素齐全才受理。结论两态同上。写入 specs/a-m3-qa-eval/AUDIT-fix1.md。写完即停止。
```
