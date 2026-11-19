# RETURN — A M3 切片（问答评测）执行回报

> ⚠️ 合成演示数据 —— 本文件属 Demo 交付物工作记录，全部数据为合成演示口径（公开集 CWRU-EXT20=官方公开参数表转录派生，合成 QA）。
> 授权链=specs/a-m3-qa-eval 四件（用户 2026-11-19 决策点三项全批）+CHANGE-PLAN-A3-EVAL-v1（已批）。执行会话=T00–T09 单会话（排他窗口），每任务一 commit，TDD 红绿留证。

## 1. 出口判据对照（specs proposal 出口 7 条）

| # | 出口判据 | 结果 | 证据 |
|---|---|---|---|
| 1 | accept_a3_qa 全绿（gate 用例 27，EXPECTED_CHECKS=8） | ✅ 8/8 ×2 连跑 rc=0 | /tmp/am3_accept_final_1.log、_2.log；gate 27 内随跑 ×2 |
| 2 | runner 60/60 ×2 两次一致+三指标达标（引用正确率 ≥95%/拒答率 ≥90%，#19 provisional）+误拒率成对展示 | ✅ 60/60×2 rc=0；引用正确率 100%（n=30，分母=答出题数）/拒答率 100%（n=30，分母=应拒答题数）/误拒率 0%（n=30，分母=可答题数）两次逐行一致 | /tmp/am3_runner_final_1.log、_2.log；反向红亲测见 §4 |
| 3 | 飞轮端到端：拒答→工单 open→补录发布→同题复测绿→工单机器关闭 | ✅ accept_a3_qa 检查⑤ PASS（含 retested 审计 1 行+resolved/retest_green/resolved_doc_id 断言） | /tmp/am3_accept_final_1.log |
| 4 | 公开集：语料 checksum 校验+派生集 diff=0+--external 回归可复现 | ✅ sha256 冻结字面量 22b76fede…3716+gen 自守卫；派生两跑 diff=0；--external cwru 20/20×2 rc=0（拒答率 N/A n=0 如实）；篡改一字段→挂起不判亲测+复位核验 True | /tmp/am3_t06_ext1.log、_2.log+篡改态输出（EXECUTION-NOTES T06/D-T06-1） |
| 5 | 黄金集：GA60 缺文件/空标注=挂起输出如实；schema 冻结 | ✅ [status=missing]/[status=suspended] rc=0 输出（不填估计值+同人隔时重标措辞+A10 指针在场）；七列 schema 冻结 v0.1 | /tmp/am3_t07 系+accept_a3_qa 检查⑦ |
| 6 | 既有全绿：gate 27 ALL PASS ×2+run_eval 60/60 ×2（B 零回归）+十一验收 11/11+pytest 全量+judge_lite 零 diff+审计步序双形状 | ✅ 全部达成（§3 证据清单） | /tmp/am3_gate_final_1.log、_2.log 等 |
| 7 | 每任务一 commit+RETURN+停止交审计 | ✅ 本文件+§5 commit 清单；**执行侧到此停止，交审计（用户亲自派发 审计指令-a-m3-qa-eval.md）** | git log |

## 2. 关键裁定与偏差登记（申报交审计定性）

| 编号 | 内容 | 处置 |
|---|---|---|
| D-T01-1 | design §4"kb_map.json 由 T05 导入步骤生成并冻结"与 T01 生成器需产出 expected_citations=KB-ID 的时序张力 | 以"同一确定性导入映射函数"单一实现消解：T01 生成器 scratch 库派生 kb_map.json 冻结入 git；T05 runner 活库导入同函数并断言活映射==冻结值（不符=FAIL）。冻结语义/物理路径两处 design 意图均满足；文件作者时点差异=登记申报 |
| D-T01-2 | truth.json 仅 7 字段（无逐工序参数）——评测语料 content 按工序段模板机械展开（【工序】行内嵌字段原文+标签词，零编造参数） | 机械派生可复现（两次 diff=0+生成器自检 AND 命中全属预期文档） |
| D-T02-1 | BM25_NORM=5.0 归一常数（design 授权自由度） | 探针标定：答出题 |bm25|∈[5.24,8.22]→归一后封顶 1.0；TK 形态 OR 弱匹配≈0→检索分≈0；FLOOR=0.55 落在 [0.35,1.0] 宽间隔中央；常量集中 rag.py 头部单处 |
| D-T03-1 | **S3 括注"approver/knowledge_engineer 越权=403"与 A M1 矩阵冲突**（矩阵：knowledge_engineer 有 knowledge:manage） | 按 S7/D-T07-1 控制口径"RBAC=A M1 矩阵"执行：admin_f1/knowledge_engineer_1 ✓、approver_1 ✗ 403+denied；M-2 同构先例（A M2 审计定性=矩阵为准+spec 括注修正） |
| D-T06-1 | **sha256 常量首版=运行时现算（同文件自比恒真）→篡改探测穿透假绿** | 反向红亲测抓拍（篡改 motor_hp→99 后 --external 照 20/20 PASS）→修复=冻结字面量+gen 自守卫（load_spec 现算!=常量拒跑）→复拍挂起生效+复位核验。0010 课/A M2 反向红教训同族（判据自身被实现细节架空） |
| D-T08-1 | 横切技术契约 §6 登记新 step=retrieved（detail={"k","refused"}）与 step=retested（detail={ticket_id,resolution}，session=null 同 denied 先例） | 契约自身"新增 step 需登记"规则+已批 specs.md S4/design §3 为形状源，机械登记（第 9/10 例，只增不减），M3 批次 C03 同构先例（形状从已批 spec/design 逐字升格）；demo+workspace 两副本同步 |
| D-T08-2 | workspace CONSTRAINTS.md 落地注记 gate 计数仍=25（A M2 T09 未同步工作区副本的既有漂移）；demo 副本已按本片同步 27 | 工作区权威源不动（T00 纪律），漂移登记待计划会话签收批统一处置 |
| D-T09-1 | run_eval_factory.py 444 行超 check_health files_over_400 → **T09 自纠拆分**：纯函数层独立 scripts/eval_factory_metrics.py（106 行），runner 360 行 re-export 兼容 R.* 引用形状（单测/accept 零改动） | check_health files_over_400=0 PASS（201 文件）；非削弱=文件健康规则原样，修复=拆分不放宽 |

## 3. 断言影响面同步清单（0013 课二；逐处=只增不减，无一条放宽）

| 文件 | 处 | 授权 |
|---|---|---|
| tests/factory/test_factory_chat.py | test_chat_lite_escalation_and_fallback fallback 用例：审计 3→4 行+refused/ticket_id/citations 断言+工单落库溯源断言（新增 5 断言，原 2 断言保留） | T04 预授权（proposal 影响面第 1 条+tasks T04） |
| tests/factory/test_factory_rbac.py | test_seed_factory_db_minimal_schema 表集合 +factory_replenish_tickets | T03 预授权（tasks T03"test_seed 表集合断言严格化同步"） |
| tests/factory/test_factory_import.py | test_seed_factory_knowledge_tables 表集合 +factory_replenish_tickets（**T00 影响面 grep 漏盘的第二消费面**，T03b 全量回归红自纠——0013 课二再现，已登记 EXECUTION-NOTES） | T03 预授权（同上，seed DDL 增表的对偶面） |
| scripts/check_network.py | ALLOWLIST_FILES +scripts/run_eval_factory.py 一行（127.0.0.1 自起自停重放样板，run_eval.py 同类） | 0007 判定式（同类先例∧只增不减∧一行回滚∧RETURN 申报）；T00 EXECUTION-NOTES 预登记 |
| scripts/protected_baseline.txt | 新测试文件 7 行登记（qa_eval/rag/replenish/chat_rag/run_eval_factory/public_eval/eval_golden）+被改文件行重算（gate.sh/check_network/G1 清单/control_plane_manifest/test_factory_rbac/test_factory_import/test_factory_chat+manifest 本体）——全程最小插入/单行重算 | E8 更新规则（更新 commit 均含任务号） |
| scripts/control_plane_manifest.txt | +4 行（rag/replenish/routers-replenish/eval_golden）+factory.py/main.py 行重算 | control_plane 更新规则（F-13 新增非改判定） |
| check_doc_numbers 白名单三处 | demo AGENTS 文档地图行/CONSTRAINTS 落地注记/G1 清单演进链 26→27+真值联动双向亲测（28→FAIL/27→PASS） | CHANGE-PLAN-A3-EVAL-v1 ① |
| 横切技术契约 §6（demo+workspace） | +2 例（retrieved/retested，第 9/10 例） | D-T08-1 |

**B 侧零改动核验**：`git diff am2-signoff --stat -- scripts/run_eval.py base/ apps/service/` = 空（零 diff）；judge_lite.py 零 diff（git diff 空+sha256=2610dac0… 哈希双证+test_factory_rag 内嵌基线断言）；base/__version__ 维持 1.1.0（零底座变更）。

## 4. 亲测证据清单（全部本会话亲自执行）

| 项 | 命令 | 结果 | 留证 |
|---|---|---|---|
| gate 27 ×2 | bash scripts/gate.sh | rc=0 ×2，ALL PASS（27 项） | /tmp/am3_gate_final_1.log、_2.log |
| A runner ×2 | .venv/bin/python scripts/run_eval_factory.py | rc=0 ×2，60/60，三指标逐行一致（引用正确率 100% n=30/拒答率 100% n=30/误拒率 0% n=30） | /tmp/am3_runner_final_1.log、_2.log |
| accept_a3_qa ×2 | .venv/bin/python scripts/accept_a3_qa.py | rc=0 ×2，8/8 | /tmp/am3_accept_final_1.log、_2.log |
| B run_eval ×2 | .venv/bin/python scripts/run_eval.py | rc=0 ×2，60/60 零回归 | /tmp/am3_run_eval_b_1.log、_2.log |
| 十一验收 | accept_skeleton.py | 11/11 PASS | 会话输出（gate 内亦有） |
| verify_traces | verify_traces.py（B run_eval=取证前最后一步，0013 课三顺序） | OK（audit 171/trace 58/rid 58） | 会话输出 |
| check_health | check_health.py | files_over_400=0（201 文件）+复杂度报告制 NOTE | 会话输出 |
| pytest 全量 | -m pytest tests/ -q | 732 passed rc=0（=666 基线+66 新测） | /tmp/am3_t09_pytest.log |
| 反向红 | 削弱 CONF_FLOOR→1.01（加强桩）→runner FAIL（误拒率 100%+引用 n=0+passed 30/60）→还原→sha256 复位核验一致 | 红→绿闭环 | /tmp/am3_t05_red_floor2.log+T05 EXECUTION-NOTES（首拍 0.99 无效教训同录） |
| 公开集挂起 | 篡改 cwru_spec.json 一字段→--external →挂起不判→还原核验 True | 挂起生效 | EXECUTION-NOTES T06/D-T06-1 |
| 黄金集挂起 | GA60_PATH=/nonexistent --golden→[status=missing]；空标注→[status=suspended] | rc=0 如实输出 | /tmp/am3_t07 系+accept 检查⑦ |
| grep 判据 | §6 grep 组 | 0/0/0/0 + check_deps 白名单恰 8=5+3（零新增）+真值 27 | 会话输出 |
| 端口净态 | lsof 8000/8001/8002 | 0（T00 前置+T09 终态双证） | 会话输出 |

## 5. 任务 commit 链（T00–T09）

| 任务 | commit | 红绿 |
|---|---|---|
| T00 同步+前置核验+影响面复核 | 2161e8c | —（登记面+哈希基线） |
| T01a/T01b 评测集生成器 | 577340e / 6330229 | 9 failed→9/9 |
| T02a/T02b RAG 答案段 | b1772e9 / 4750f4b | 收集红→10/10 |
| T03a/T03b 补录工单 | 27c6979 / 1901c9b | 收集红→10/10（+rbac/import 严格化） |
| T04a/T04b chat 接线 | 4aa6ddf / 8bf78dd | 3 failed→5/5（pack 回归 2 测接线前即绿=锚点） |
| T05a/T05b A runner | 2885d24 / 847382c | 收集红→11/11 |
| T06a/T06b/c 公开集 | 53232e5 / 8176125 | 10 failed→10/10 |
| T07a/T07b 黄金集 | f9440cf / a9fc58e | 收集红→11/11 |
| T08 gate 27+文本同步 | 5f0c065 | —（accept 8/8+gate 27 ALL PASS+真值双向亲测） |
| T09 终态回归+RETURN | （本 commit） | 见 §4 |

## 6. 执行侧自省（总汇 §8 同步段摘要）

1. **反向红判据先手工验红力度**（第三形态）：runner FLOOR=0.99 削弱被答出题 CONF=1.0 冗余救援→加强桩 1.01 才红；CWRU sha256 运行时现算=同文件自比恒真→live 篡改探针抓拍假绿后冻结字面量+自守卫。判据落笔前先用探针验"它能红"。
2. **manifest/protected 每改必重算**：T01b/T05b 两处漏登被 check_protected 回归红自纠——每 commit 前把 check_protected/check_control_plane 当 lint 跑。
3. **影响面 grep 漏盘仍有残留**：test_factory_import 的 seed 表集合断言（T00 清单未列）由 T03b 全量回归红兜住——影响面清单=grep 产物仍需"被改文件维度"再扫一轮。

## 7. 停止声明

执行侧按 tasks.md T00–T09 完毕，出口判据 7/7 达成（§1）。**到此停止，交审计**——审计由用户亲自派发（handoffs/审计指令-a-m3-qa-eval.md）；执行侧不自评通过、不修复不复审。
