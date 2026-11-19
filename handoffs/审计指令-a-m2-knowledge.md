# 审计指令 — A M2 切片（知识管道行业化）

> 派生自 docs/process/切片审计指令-模板.md（派生件=唯一来源）。本件含 A M1 审计建议区第 1 条的修正落地：**grep 判据分三条扫描**（原措辞把 base/ 纳入 datetime.now 扫描致 5 处合法底座时钟误伤——A M1 AUDIT.md 建议区 1，本次规划裁决采纳修正）。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
取证环境要求：无沙箱隔离（PYTHONPATH 无 shim 注入；先 env | grep PYTHONPATH 自检，有 shim 则 env -u PYTHONPATH 重跑并如实登记）；串行独占（不并发跑任何两个取证命令）；净态（取证前 lsof 8000/8001/8002）。环境 FAIL 一律先按伪影假设净态复跑定性，如实登记不计发现。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、specs/a-m2-knowledge/ 四件、docs/process/CHANGE-PLAN-A2-BASE-v1.md、demo/specs/a-m2-knowledge/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单——只审三样，超出范围的意见一律进"建议区"】
① specs.md 的 S1–S9 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T10 的出口定义（含依赖白名单、commit 粒度、变更单义务）。
不审：架构优雅度、命名风格、扩展性建议、spec 没要求的优化。

【发现资格（三要素缺一不可）】
a) 违反的 spec 条款/铁律编号；b) 可复现命令+实际输出（亲自跑，不采信 RETURN.md 结论）；c) 代码位置（文件:行）。缺一 → 建议区。

【取证命令（在 demo/ 执行）】
  .venv/bin/python -m pytest tests/ -q                       ← 全量（B 零回归+A 新族）
  bash scripts/gate.sh                                        ← 26 项 ALL PASS
  .venv/bin/python scripts/accept_factory.py                  ← 本片验收（连跑两次 rc=0）
  .venv/bin/python scripts/run_eval.py                        ← 60/60 主口径零改动
  .venv/bin/python scripts/accept_skeleton.py                 ← 十一验收 11/11
专项取证清单（从 specs.md 判据反推）：
  S1 底座 v1.1：grep '"1.1.0"' demo/base/__init__.py；tests/contract 全绿；B 调用点 diff=0（git log -p base/knowledge/store.py 核对只加字段）；CHANGE-PLAN-A2-BASE-v1 回归义务四项证据在 RETURN。
  S2/S4 解析达标：亲跑解析达标断言（pytest tests/factory/test_factory_parse_acceptance.py -q）+反向红亲测（临时削弱解析器→红→还原，还原后 hash 复位核验）+分版式 n 报告在场。
  S5/S6 效期/工序级发布态：效期双边界时钟注入亲测（pytest tests/factory/test_factory_knowledge_ext.py -q）；谓词下推单句断言在场（grep 检索 SQL 单语句含 MATCH+status+tenant+valid_to+published_processes）。
  S7 RBAC：越权矩阵端点级亲测（pytest tests/factory/test_factory_knowledge_api.py -q）；denied 审计行数断言。
  S8 导入：脏数据反题亲测（构造 invalid CSV→跑导入→验库零入库+报告在场）；CSV/Excel 同校验函数核验（grep 单函数双调用）。
  S9 通用：gate 26 计数（grep -c "^run " scripts/gate.sh=25 条 run 行+1 内联 pytest=26 项；G1 清单 26 行；check_doc_numbers PASS）。
必查通用项（grep 判据**分三条扫描**——A M1 建议区 1 修正落地）：
  ①grep -rn "datetime.now\|datetime.utcnow" demo/apps/factory/ | wc -l  → 0（base/clock 例外=设计单点，base/ 不在扫描域）
  ②grep -rn "apps\.service" demo/apps/factory/ | wc -l  → 0
  ③grep -rn "import apps\|from apps" demo/base/ | wc -l  → 0
  其余：check_secrets/check_network/check_deps/check_labels/check_no_skip/check_health 全 PASS；requirements 无清单外依赖（恰+3=pdfplumber/reportlab/openpyxl 且许可证 MIT/BSD）；合成标注（样本 PDF 文本+truth/manifest 字段+诚实矩阵 ≥5 行且必含桩话术行）；测试无 skip/无期望值被改/无断言被删；跨租户 absence 抽查。

【分级与处置绑定】
Critical = S 任一 FAIL / 铁律违反 / 假绿灯 / 底座升级破坏 B 侧 → 阻塞必修。
Important = 有证据的真实缺陷但不违反 S/铁律 → 本切片修。
Minor = 一行登记，不展开不修不进复审。
签字门槛：Critical=0 且 Important=0。拿不准 Important/Minor → 按 Minor。

【防兜圈子纪律】
1. 不修不写方案，只给问题+证据。2. Minor 不凑数。3. spec 外建议全进"建议区"。4. 时间盒=跑命令+定点抽查。5. 结论两态：「Critical=0 且 Important=0，可提交用户签字」/「仍有 Critical/Important，清单如下」。6. specs 明示范围外（影像 OCR/DWG/同义词归一/常驻进程/检索接 chat 等）不得据缺席提 Critical，核实诚实矩阵如实标注即可。

【输出】
写入论证目录/specs/a-m2-knowledge/AUDIT.md，结构固定：① S1–S9 逐条 PASS/FAIL+证据；② Critical；③ Important；④ Minor 一行一条；⑤ 建议区；⑥ 结论（两态之一）。取证环境说明（伪影定性）如实前置。写完即停止，不修复不复审。
```

## 复审段（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/a-m2-knowledge/AUDIT.md（上轮）+修复 commit 清单+demo/specs/a-m2-knowledge/RETURN.md 修复段。
只核验：上轮 Critical/Important 逐条（亲自复跑三要素命令）+全量回归（pytest/gate 26/run_eval）。不重新全量审计；新发现仅 Critical 且三要素齐全才受理。结论两态同上。写入 specs/a-m2-knowledge/AUDIT-fix1.md。写完即停止。
```
