# Specs — 门禁批次 G1–G3 行为规格（WHEN-THEN）

> 审计第一段（规格符合性）逐条核验本文件。每条附验证方式。G1 用例编号对齐《G1-gate用例清单》（13 条）。

## S1 统一门禁 gate.sh（G1 用例 1–13）

- WHEN 运行 `bash scripts/gate.sh`
  THEN 逐项打印 `PASS <用例号> <名称>` / `FAIL <用例号> <名称> <原因>`，结尾汇总；13 条全 PASS → exit 0；任一 FAIL → exit 1。13 条=用例清单全表（pytest 全绿 / 无 skip / 合成标注 / 无 key / 黄金集 deny / 包混装校验 / 验收脚本全绿 / 依赖锁定 / 无出站 / 控制面哈希 / CI 同脚本 / 检查防削弱 / 消费者契约）。
  验证：现场运行 gate.sh 全输出 + T-G1-7 的逐条反向验证记录。
- WHEN 用例 3（合成标注）执行
  THEN 扫描范围=widget/dashboard/导出模板 + **全部 .md 交付物**（README.md、IMPLEMENTATION_STATUS.md 首部含「合成演示数据」，铁律 1 新口径，CHANGE-PLAN-S2-ADJ-v1 C01）。目标文件不存在 → PASS 并注明"尚未生成"（切片 1 T00 口径延续）。
  验证：T-G1-3 反向验证（删一处标注→FAIL）。
- WHEN pytest 收集到 0 条测试或出现 skip
  THEN 对应用例 FAIL（**「no tests collected」的 T00 例外自此废止**，A-2②）。
  验证：T-G1-2 反向验证。

## S2 消费者契约最小形态（G1 用例 13）

- WHEN 运行 pytest
  THEN `tests/contract/` 下 A/B 两个假消费者测试模块全绿，各自断言同一份底座契约 schema：审计事件五例 detail 形状（received/judged/metered/responded/denied）、统一错误包络 `{"error":{code,message,request_id}}`、场景包 schema 槽位（escalation_keywords/block_keywords/intents/fallback 等）、判定四级顺序契约（escalation→block→intent→fallback）。
- WHEN 契约 schema 常量改动
  THEN 两个消费者模块引用同一 schema 源（`tests/contract/base_schema.py`），不许各自复制第二套口径。
  验证：test A/B 全绿 + 改错一处形状断言能红。

## S3 CI 与 pre-commit（G1 用例 11）

- WHEN 查看 `.github/workflows/ci.yml`
  THEN 其中调用**同一个** `scripts/gate.sh`（不得有第二套检查口径，E8）；workflow 文件不含任何私藏/黄金集路径。
- WHEN 本地 commit 触发 pre-commit hook（`git config core.hooksPath scripts/hooks`）
  THEN hook 运行 check_secrets + 黄金集 deny 检查（轻量快速，不跑全量 gate）；命中即拒绝 commit。
  验证：grep 取证 + T-G1-8 反向验证（临时文件带 key → commit 被拒）。

## S4 控制面哈希与防削弱基线（G1 用例 10/12）

- WHEN `scripts/check_control_plane.py` 运行
  THEN 对登记清单（`scripts/control_plane_manifest.txt`，sha256 逐行）重算，全部一致 → PASS；任一不一致 → FAIL。
- WHEN 控制面文件合法演进（切片 spec/tasks 明确授权）
  THEN 清单在**该切片 tasks 明确列出的任务内**更新并 commit；无授权的哈希变化=FAIL（这是"登记变更"不是"豁免检查"）。
- WHEN `scripts/check_protected.py` 运行
  THEN 受保护文件（tests/**、scripts/gate.sh、scripts/check_*.py、scripts/control_plane_manifest.txt、scripts/protected_baseline.txt、本 spec 引用的门禁清单文档）的 blob hash 与 `scripts/protected_baseline.txt` 一致 → PASS；不一致 → FAIL。基线更新同样仅限 tasks 明确授权的任务。
  验证：T-G1-6/7 反向验证（改一个受保护文件不更新基线 → FAIL）。

## S5 仿真回归库（G2，F-04 最小版）

- WHEN 运行 `python3 data/eval/gen_eval_set.py`
  THEN 确定性生成 ≥50 条（目标 60）合成会话用例（固定种子），覆盖：三类判定各 ≥10 条、包级 block 命中、escalation 优先于 block/intent、跨租户会话越权、空/超长文本、同文本不同租户（答案不同）、未预置意图问法；每条含 case_id、tenant、text、期望 status/answer 关键字段。全部带"合成演示数据"口径。
- WHEN 运行 `python3 scripts/run_eval.py`
  THEN 自起自停服务（同 accept_skeleton 执行规则：重建种子、清空审计、端口占用报错、try/finally），逐条重放 `/api/chat`，与 `data/eval/expected/` 快照比对（忽略 request_id/session_id/ts）；全过 exit 0 打印 n 与通过数；失败输出 **case_id + request_id + 实际 vs 期望**，exit 1。
- WHEN eval 库纳入 gate.sh
  THEN gate.sh 含 run_eval 步骤（第 14 检查项）——即"任一流程/知识/阈值/场景包变更后自动全量重跑"的 Demo 形态（门禁常跑全量）。
- 数据分层：当前 eval 库全合成，远端 CI 与本地同一集合；**将来若引入含私藏/黄金集数据，必须先拆分 public 子集并让 CI 只跑子集，全量仅本地（E4 优先于"自动"，CONSTRAINTS G2 行）**。本条在 `data/eval/README.md` 登记，不实现拆分。
  验证：T-G2-1..4 + 反向验证（改坏一条期望快照 → FAIL 且输出 case_id）。

## S6 审计包导出与离线复算（G3，F-06 Demo 口径）

- WHEN 运行 `python3 scripts/export_audit.py --tenant retail_demo_1 [--session sess-...]`
  THEN 在 `exports/audit-<tenant>-<ts>/` 生成导出包：`audit.jsonl`（该租户事件，含五例 step）、`messages.json`（输入/输出文本）、`pack_snapshot/`（场景包文件副本+sha256）、`manifest.json`（口径版本：控制面哈希、包 semver、契约版本标记、导出时间）、`recompute.json`（对账重算结果）。
- WHEN 运行 `python3 scripts/verify_export.py exports/audit-.../`（**脱离平台、仅标准库、不依赖 demo 代码模块**）
  THEN 校验：manifest 哈希与文件实际一致；audit 行 append-only 合规（每 request_id 行序合法）；重算 billable（数 judged+resolved）与 recompute.json 一致；全过 exit 0，任一不符 exit 1 并指出行号/文件。
- WHEN 导出包含人工覆写或工具调用字段（当前 Demo 无此数据）
  THEN manifest 如实标注 `"coverage": ["input","output","judgment_basis","config_version"]`，缺省字段（工具调用/人工覆写）显式列为 `"not_present_in_demo"`——不假装已含。
  验证：T-G3-1..3 + 反向验证（篡改导出包任一行 → verify FAIL）。

## S7 留存策略与越权闸（G3）

- WHEN 查看 `docs/retention-policy.md`（仓库内）
  THEN 写明：审计与导出包留存 ≥6 个月（EU AI Act 第 12 条下限；B 侧生产口径 190 天，PRD-B §14 引用）；Demo 清理仅限手动，不自动删除；标注"合成演示数据"。
- WHEN gate.sh 运行（G3 落地后）
  THEN 越权用例套件（切片 2 的 `tests/pen_test_tenant.py`）纳入第 15 检查项；Agent service account 越权用例 100% 拦截（F-01 验收口径）。
  验证：T-G3-4 + 现场门禁输出。

## S8 诚实矩阵

- WHEN 本批次完成
  THEN IMPLEMENTATION_STATUS.md 更新：G1–G3 行从"未建立（prose）"改为"已落地（G1/G2/G3 各一行，指向 gate.sh 与对应脚本）"；不得宣称生产级（CI 未实际运行、哈希链未做等边界如实标注）。
  验证：抽查 ≥3 行与实况一致。
