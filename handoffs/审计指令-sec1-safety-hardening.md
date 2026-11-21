# 审计指令 — SEC1 安全整固批

> 派生自 docs/process/切片审计指令-模板.md（含取证序列纪律）。本批特殊性：**验收命令=外部审计探针同款**（探针转绿=修复成立的直接证据）。

## 审计指令（整段粘贴）

```text
你是本项目的审计 agent。只读：不写任何代码、不修任何问题、不改任何测试。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
取证环境：无沙箱（PYTHONPATH 自检）；串行独占；净态（lsof 8000/8001/8002）；对账类取证紧邻重放 runner（模板纪律）。

【必读（只读这些，不漫游）】
论证目录/AGENTS.md、CONSTRAINTS.md、specs/sec1-safety-hardening/ 四件、docs/process/CHANGE-PLAN-SEC1-v1.md、docs/process/项目审计-2026-11-20/{ROUND2,EVIDENCE}.md（探针=验收命令源）、demo/specs/sec1-safety-hardening/RETURN.md、demo/IMPLEMENTATION_STATUS.md。

【审计范围白名单】
① specs.md 的 S1–S12 逐条；② AGENTS.md 铁律 1–9；③ tasks.md T00–T11 出口定义（含期望库①边界、judge.py 零 diff、base v1.4 加值限定）。
不审：修复方案优雅度、spec 外重构意见。

【发现资格（三要素）】违反条款编号+可复现命令与输出（亲自跑）+代码位置。缺一→建议区。

【取证命令（在 demo/ 执行）】
  .venv/bin/python -m pytest tests/ -q
  bash scripts/gate.sh
  .venv/bin/python scripts/run_eval.py                         ← N/N（含对抗新增）
  .venv/bin/python scripts/run_eval_factory.py                 ← 60/60 零回归
  .venv/bin/python scripts/accept_skeleton.py
  .venv/bin/python scripts/verify_traces.py                    ← 紧邻 run_eval
  **审计探针全转绿复跑（EVIDENCE.md 同款命令，逐条）**：
  ① B chat "我不要退款"/"能退吗？"/"后退一步" → 零 refunds 新行（转人工）
  ② B chat "我要退款 订单 SO-1-005" → 退 SO-1-005（非 001）
  ③ 同订单二次退款 → duplicate（零新 executed 行）
  ④ B admin→A knowledge 端点 / A KE→B knowledge 端点 → 404（跨产品）
  ⑤ B/A search 与 A chat q=" → 422（非 500）
  ⑥ A RAG 含手机号 chunk → 答案脱敏
  ⑦ POST /api/shadow/promote → tenant_config.shadow_mode=0 真实生效
  ⑧ reopen 归因：同 session 两单独立重开只回滚对应单
  ⑨ service 主体 quote:approve → False（authorize 直调+端点）
  ⑩ fresh 缺审计文件对账单 → 200
  ⑪ pack 缺 fallback_answer/非法 fallback_status/空 keywords → 拒载
  ⑫ seed 两次 → knowledge_docs.created_at 恒定（diff=0）
  ⑬ 数字溯源 "3 天"/"1 元" → 拒绝；⑭ 损坏 PDF → 422；⑮ golden 部分预测 → missing 非 KeyError
专项核对：judge.py 对派发基线零 diff（git diff）+judge_lite 对拍全等测试仍绿；expected.json 变更逐 ID 清单在变更单①两类边界内（超界=Critical）；base v1.4 冻结记录+两侧契约；accept_shadow 无手工 UPDATE（grep）；诚实矩阵 F-08/B05 措辞已更正；check_ci 升级+ci.yml 三步+--simulate PASS；对抗测试逐 ID 清单完整（S12 义务）。
必查通用项（grep 三条）：①apps/factory 零 datetime.now ②apps/factory 零 apps.service ③base 零 apps import。其余：check_* 家族全 PASS；合成标注；无 skip/无断言放宽（**检查只增不减**——本批=加测批，任何既有断言删除/放宽=Critical）；跨租户抽查。

【分级与处置绑定】
Critical = 探针未转绿 / judge.py 出现 diff / 期望变更越界 / 检查削弱 / 铁律违反 → 阻塞必修。
Important = 有证据的真实缺陷但不违反 S/铁律 → 本批修。
Minor = 一行登记不修不进复审。签字门槛：Critical=0 且 Important=0。

【防兜圈子纪律】
1-5 同模板。6. 范围外（多进程压测/人工走查/登录锁定/验收剧本/A M4-2 内容）不得据缺席提 Critical；挂起项（GitHub CI 真跑待推送）=如实登记非缺陷。

【输出】写入论证目录/specs/sec1-safety-hardening/AUDIT.md（①S1–S12 逐条+探针转绿清单 ②Critical ③Important ④Minor ⑤建议区 ⑥结论两态）。取证环境说明前置。写完即停止。
```

## 复审段（仅修复后开新会话粘贴）

```text
你是复审 agent，只读。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。
必读：specs/sec1-safety-hardening/AUDIT.md（上轮）+修复 commit 清单+RETURN 修复段。
只核验：上轮 Critical/Important 逐条复跑+全量回归（pytest/gate/run_eval N/N/run_eval_factory）。新发现仅 Critical 且三要素齐全才受理。结论两态。写入 specs/sec1-safety-hardening/AUDIT-fix1.md。写完即停止。
```
