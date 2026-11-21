# 审计指令 — A M5 批次（私有化+POC，Docker 降级口径）

> 派生自模板（含取证序列纪律）。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
取证环境：无沙箱（PYTHONPATH 自检）；串行独占；净态（lsof 8000/8001/8002）；对账类取证紧邻重放 runner。

【必读】AGENTS.md、CONSTRAINTS.md、specs/a-m5-privatization-poc/ 四件、docs/process/CHANGE-PLAN-A5-PRIV-v1.md、demo/specs/a-m5-privatization-poc/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单】① specs.md S1–S4 逐条；② 铁律 1–9；③ tasks T00–T06 出口定义（含 Docker 降级口径=零容器交付物、wheelhouse 豁免登记）。
不审：部署方案优雅度/容器化建议/spec 外优化。

【发现资格】三要素缺一→建议区。

【取证命令（demo/）】
  .venv/bin/python -m pytest tests/ -q
  bash scripts/gate.sh                    ← 30 项 ALL PASS
  .venv/bin/python scripts/accept_a5.py   ← 8/8 ×2
  .venv/bin/python scripts/run_eval_factory.py ×2 + run_eval.py + accept_skeleton.py + verify_traces（紧邻）
专项取证（S1–S4 反推）：
  S1 部署包：install.sh 干跑亲测（临时目录 venv+离线安装+seed+服务说明生成）+--dry-run 零写亲测+deploy/README 边界节（Compose=生产参考）在场+OFFLINE.md 网络一次注记在场。
  S2 出厂报表：生成亲测+字段核对（schema/数量/seed/checksum/合成标注）+两次 diff=0（FIXED_TS）亲测。
  S3 POC：两模板安装幂等亲测+错名 422+checklist 四判据逐项亲测（全绿）+越权 403+denied+跨租户 404 逐字节+poc_installed 审计恰 1 行（第 13 例形状五键/两键核验）。
  S4 gate 30：计数（29 run 行+1 内联=30；G1 清单 30 行；check_doc_numbers PASS）+计数行四处同步核验（CONSTRAINTS/G1/README/AGENTS 文档地图）。
必查通用项（grep 三条分条）：①apps/factory 零 datetime.now ②apps/factory 零 apps.service ③base 零 apps import；judge.py/pack/B 消费面对派发基线零 diff；check_* 家族全 PASS（check_network 含 deploy 脚本+文档豁免登记核验）；零新依赖；合成标注；无 skip/无断言放宽；wheelhouse/ 已 gitignore（build 脚本在 git）。

【分级绑定】Critical = S FAIL/假绿灯/容器化越界（Docker 降级口径破坏）/judge.py diff/B 回归 → 阻塞。Important → 本批修。Minor 一行登记。门槛 Critical=0 且 Important=0。

【防兜圈子】同模板；范围外（容器化/license/多机/K8s/B 侧 POC/UI 美化/CI 真跑）不得据缺席提 Critical；wheelhouse 网络一次=授权豁免非缺陷。

【输出】写入论证目录/specs/a-m5-privatization-poc/AUDIT.md（①S1–S4+证据 ②Critical ③Important ④Minor ⑤建议区 ⑥两态结论）。写完即停止。
```

## 复审段（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/a-m5-privatization-poc/AUDIT.md+修复 commit 清单+RETURN 修复段。
只核验：上轮 Critical/Important 逐条+全量回归（pytest/gate 30/accept_a5 ×2/全家族）。结论两态。写入 specs/a-m5-privatization-poc/AUDIT-fix1.md。写完即停止。
```
