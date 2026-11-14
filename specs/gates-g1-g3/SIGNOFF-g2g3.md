# SIGNOFF-g2g3 — 门禁批次 G2/G3（仿真回归库 + 审计包导出与越权闸）

- **签收日期**：2026-11-15 ｜ 签字人：用户（merge/验收签字权唯一持有者）
- **签收依据**：AUDIT.md「AUDIT-g2g3 记录」：**Critical=0 且 Important=0，可提交用户签字**；无豁免。S1–S8 逐条 PASS，审计者亲跑各命令取证（gate.sh 15/15、pytest 100 passed、pen 15 passed、negative_checks 14 红+1 N/A、run_eval 60/60、verify_export 四项 PASS、篡改反向红）；`git diff 46b0414 cd24910` = 16 个授权文件，range 外越界=0。
- **交付物**：demo 仓库（T-G2-0..4 + T-G3-0..4 共 11 commits）；`data/eval/` 60 条合成 eval 库 + 确定性生成器（sha256 可复现）+ 期望快照 + `scripts/run_eval.py`（gate 用例 14）；`scripts/export_audit.py` / `scripts/verify_export.py`（仅标准库离线复算）+ `exports/` gitignore + `docs/retention-policy.md`；gate.sh 用例 15=越权套件；negative_checks 14/14 红+1 N/A；诚实矩阵 G1/G2/G3 三行据实（design §11 边界如实标注）。
- **Minor 处置**（只登记不修不进复审）：#1 check_network 白名单实现 4 文件宽于 spec 正文 2 文件（切片 2 T13 授权登记的 2 个 localhost 探针/重放文件，NEG-9 已证 fail 路径有效）——prose 同步随本签收 commit 一并修正。
- **文档事实同步（随签收）**：①《G1-gate用例清单》用例 9 与 design §2/§6 白名单 prose 更新为实际 4 文件；② AGENTS.md 文档地图"12 条"旧文两处改"13 条"；均为审计建议区项的事实性同步，非口径变更。
- **S5 vs design §8 覆盖矩阵矛盾**：开工前经用户 AskUserQuestion 裁决"以 design §8 为准"（unresolved×8），已登记 data/eval/README.md 与 RETURN-g2g3 §4#1——流程合规，spec 不改。
- **边界如实登记**：CI 未实际运行（无远端，推送后生效）；工具层黄金集 deny 无载体；无哈希链（Demo 口径=append-only+对账）；数据分层未拆分（全合成，远端=本地同集合）；留存无自动执行；messages.json 输出文本=导出时重算（answer_source 如实标注）；pack_version=not_present_in_demo。
- **下一步**：G1–G3 全部落地签收，CONSTRAINTS §1 强制层 E1–E8 达成"机器执行"目标态；切片 2 审计遗留文档修正项随本 commit 闭环；下一批次按《切片路线图》与搭建计划推进（排期=计划会话）。
