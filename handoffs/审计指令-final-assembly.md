# 审计指令 — 总装批次

> 派生自模板（含取证序列纪律）。总装**只验不修**——审计同样只验：发现缺陷按分级登记，修复走独立小批。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
取证环境：无沙箱（PYTHONPATH 自检）；串行独占；净态；对账取证紧邻 runner；时间盒注意（accept_final 全量约 15-20 分钟，后台执行+日志留档）。

【必读】AGENTS.md、CONSTRAINTS.md、specs/final-assembly/ 四件、docs/process/CHANGE-PLAN-FINAL-v1.md、docs/plan/验收剧本-v0.2.md、demo/specs/final-assembly/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单】① specs.md S1–S6 逐条；② 铁律 1–9；③ tasks T00–T06 出口定义（含"只验不修"纪律）。

【取证命令（demo/）】
  .venv/bin/python scripts/accept_final.py ×2      ← 6/6+两次一致（时间盒）
  bash scripts/gate.sh                              ← 31 项
  .venv/bin/python -m pytest tests/ -q
  run_eval.py / run_eval_factory.py ×2 / verify_traces（紧邻）/ accept 家族抽查
专项取证：
  S1 串联：accept_final 输出 6 检查体+两次 diff=0 亲测；AGENTS 命令节"一条命令验收"兑现核验。
  S2 标注扫描：清单全 PASS+反向红（删一处→红→还原）亲测。
  S3 矩阵核对：RETURN 人工清单逐行抽核（≥10 行）+零漂移亲测；更正行=纯措辞（变更单②边界）。
  S4 彩排：rehearsal.md 逐幕证据在场+SEC1 解除核对（tag）+竞品刷新带源+【厂商自报】标注。
  S5 gate 31：计数（30 run 行+1 内联=31；G1 清单 31 行；check_doc_numbers PASS）+计数行四处同步。
必查通用项（grep 三条）+check_* 家族+judge.py 零 diff+零新依赖+合成标注+无 skip/无放宽+端口净态。

【分级绑定】Critical = S FAIL/假绿灯/彩排缺幕/约束未解除即演示口径宣称/检查削弱 → 阻塞。Important → 修复批（总装不修，登记移交）。Minor 一行登记。门槛 Critical=0 且 Important=0。
**总装特殊性**：审计发现 Critical/Important → 修复走独立小批（总装 spec 零授权修功能）→ 复审通过后才可打 demo-exit。

【输出】写入论证目录/specs/final-assembly/AUDIT.md（①S1–S6 ②Critical ③Important ④Minor ⑤建议区 ⑥两态）。写完即停止。
```

## 复审段

```text
你是复审 agent，只读。必读：specs/final-assembly/AUDIT.md+修复 commit 清单+RETURN 修复段。
只核验：上轮 Critical/Important 逐条+accept_final ×2+gate 31+全量回归。结论两态。写入 specs/final-assembly/AUDIT-fix1.md。写完即停止。
```
