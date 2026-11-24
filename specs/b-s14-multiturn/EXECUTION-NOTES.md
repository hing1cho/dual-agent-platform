# EXECUTION-NOTES — B-S14 切片执行交接笔记（边执行边维护）

> ⚠️ 合成演示数据 —— 本笔记属 Demo 交付物工作记录，全部数据为合成演示口径。
> 授权链=CHANGE-PLAN-B14-L1-v1（立项裁定）+specs/b-s14-multiturn/ 四件+handoffs/交接指令-b-s14-multiturn.md。
> 护栏 3 铁律（本切片最高红线）：route/judge/safety 签名与语义零改动——记忆只参与已 resolved 后的答复生成；判定只看当前 text；安全层 escalation/block 路径与 L0 基线逐位一致。

## 断言影响面 grep 清单（0013 课二，派发时盘点、执行中逐处核对）

| # | 位置 | 现行断言/行为 | B-S14 影响 | 处置 |
|---|---|---|---|---|
| 1 | scripts/accept_skeleton.py:83（检查 2b） | 同 session 2 条 user 消息后 n_msgs==2 | assistant 落库后=4（2 user+2 assistant） | **严格化** n_msgs==2→4（授权=proposal 盘点清单"计数断言随行为更新（严格化，授权=本 spec）"） |
| 2 | scripts/accept_skeleton.py:181 | 租户 2 messages 总计数==0（absence） | 租户 2 无对话→恒 0 | 零改动 |
| 3 | apps/service/routers/workflow.py:152 | labels 端点 SELECT 1 FROM messages WHERE request_id=?（存在性检查） | assistant 行同 request_id → 存在性集合不变（fetchone 语义） | 零改动（如实登记） |
| 4 | scripts/verify_export.py 检查 4 | messages.json request_id 集 ↔ audit received 集**双向一致** | assistant 行同 request_id → set 去重后不变 | 零改动（如实登记） |
| 5 | scripts/export_audit.py:96-178 | 导出 messages.json 输入文本 | 导出含 assistant 行（历史完整，行为如实变化）；counts 动态无钉值 | 零改动 |
| 6 | tests/test_trace_api.py:112 | judge:* 子 span detail 键集闭合 {"hit","keyword","intent"} | judge spans 零触碰 | 零改动 |
| 7 | tests/test_trace_api.py:127-129 | judged 主 span detail 按键取值（status/intent/pack_version），**非键集闭合** | context_turns 条件字段（仅 mode=model+resolved+窗口非空）不破坏 | 零改动+新增 context_turns 形状测试 |
| 8 | tests/test_clock.py:156 | 最新 message 行 created_at≈真实钟 | assistant 行同 clock.now()（装配层取钟口径） | 零改动 |
| 9 | tests/test_gateway.py / test_gateway_model.py | model_generate 调用族 | 加参 history=None 缺省零改动，既有用例逐字保留 | 既有用例逐字保留（proposal 授权） |
| 10 | tests/test_dialogue_safety.py:85-91 | judge.py 源结构断言（无 litellm/gateway/model_generate） | judge.py 零 diff（护栏 3） | 零改动=护栏 3 机器守卫在场 |
| 11 | tests/factory/* | factory messages 计数族 | factory chat 零触碰（本切片=B 侧） | 零改动 |
| 12 | scripts/run_eval.py:248 | expected_audit_steps 逐条钉值 | 审计步序不变式不受影响（messages=业务库非审计） | 主口径 60 条零改动 |
| 13 | scripts/accept_dashboard.py / tests/test_dashboard_metrics.py | 看板 n_messages 动态展示 | 计数随行为涨，无钉值断言 | 零改动（如实登记） |
| 14 | 阈值基线表 #16 行 | ⏸ 待 L1 | T05 登记首值 provisional（n=题数），不改行结构 | 只登记首值 |

## 逐任务记录

- T00（2026-11-24）：spec 四件+指令对入 demo（specs/b-s14-multiturn/ 四件+handoffs/交接指令与审计指令-b-s14-multiturn.md）；AGENTS 副本阶段段=B-S14 执行中；本档案建档。前置核验：m4f1-signoff tag 在场 ✓（另 demo-exit=HEAD tag cc02d38，总装签收后新基线）、git 净态 ✓、端口 8000/8001/8002 lsof 净态 ✓、key 预检 SET（钥匙串直取入 env，值未打印未落盘，长度 35 字符）。gate 基线：**全绿达成（2026-11-24）**——①外层 gate.sh（PYTHON 对齐，D-env-2）：30/30 项 PASS+pytest 966 passed（唯检查 31=accept_final 在宿主 shim 环境假红→D-env-3 定性）；②accept_final 干净环境（D-env-3 包装器）：**rc=0，6/6 全 PASS（30 分钟）**，内含 gate.sh 30 项 ×2 全绿（/tmp/accept_final/gate_pass{1,2}.log）+accept 家族 16 脚本 ×2+run_eval 60/60 ×2 两次一致+run_eval_factory 60/60 ×2+verify_traces OK ×2+seed checksum diff=0+两次全量 diff=0。gate 31 项口径=30 项×2 全绿+31 自身（accept_final）6/6=全绿。基线缺陷三处（D-T00-2 计数漂移已修/D-T00-3 flake 复跑过/D-env-2 已对齐）全部定性闭环。
- **环境事项 D-env-1（2026-11-24）**：沙箱隔离环境下 pytest 全量假红——WorkBuddy 沙箱 shim 的 safe-delete 批量守卫（threshold=50）拦截 pytest fixture 对 .pytest_tmp 的 rmtree（951 文件）→SystemExit(1) 连锁致全量 E/F（审计指令"取证须无沙箱隔离环境"注记的同型伪影）。seed.py 直跑正常+仓库净态在 demo-exit（总装 T05/T06 gate 31 双跑全绿）→定性=环境伪影非代码回归。处置=无沙箱环境重跑基线，伪影日志留 /tmp 不作取证。
- **D-T00-1（计数边界漂移，0013 课一同族如实登记）**：spec/tasks/交接/审计指令四处写"gate 25 项"——起草于 2026-11-19（当时 gate=25）；实测现行 gate=**31 项**（总装 T05 accept_final 入列+G1 清单 31 行，demo CONSTRAINTS 30→31 已随批同步）。处置=按事实集合执行（gate 31 全绿，31⊃25 只增不减=更严口径），不改指令对原文（计划会话产物），交审计定性。同族先例=D-RBAC-1（REF1 T00）。
- **D-T00-2（既有基线文本位漂移修复，0012 课二同型）**：签收 commit cc02d38 落盘复利笔记 0015 后未再跑 gate，demo README.md:33"现 14 篇 0001-0014"漂移于磁盘真值 15 篇（check_doc_numbers FAIL）。处置=计数一行对齐真值（14→15，只改计数词，语义零改动；README 非 protected 模式=无需基线重算；机器对账背书）。该缺陷非本切片引入=既有基线缺陷，修复属"每步全量绿再 commit"纪律的前置必要动作，登记交审计定性。
- **D-T00-3（既有时间戳 flake 定性，A M2 审计 Minor-3 同族）**：tests/factory/test_factory_roi.py::test_lead_time_truncation_and_issue_rate_same_screen 首跑红（median 0.5 vs 期望 0.0——询价与签发 API 调用跨真实秒边界时 lead=[0,1]）；净态单测复跑 13 passed（含该测试）=确证时序竞态非代码回归。不修（修测试=E8 关口须用户批准），如实登记。
- **D-env-2（本机解释器漂移，检查 30 伪影根因）**：demo .venv=Python 3.15.2（wheelhouse 构建解释器，fastuuid 依赖标记 `python_full_version<"3.15"` 不生效）；PATH 首位 python3=WorkBuddy 自带 3.13.12（标记生效→离线装缺 fastuuid wheel→install.sh 干跑 FAIL）。处置=gate 运行时设 `PYTHON=.venv/bin/python`（install.sh 自带 PYTHON_BIN="${PYTHON:-python3}" 覆盖口，L29）对齐 wheelhouse 构建解释器——环境对齐非检查改动；检查 30 随即 PASS。
- **D-env-1 补充**：沙箱 shim 退出开关=sitecustomize.py L35 `CODEBUDDY_SAFE_DELETE_ENABLED=0`（宿主防护自带 opt-out 口）；本切片全部取证命令统一带该开关+无沙箱运行（审计指令"取证须无沙箱隔离环境"兑现）。
- **D-env-3（宿主 shim 环境对 accept_final 全链路的干扰，环境伪影定性）**：gate 外层 30/30 全绿（含 pytest 966 passed）但检查 31 accept_final 在宿主 shell 环境下 FAIL——root cause=WorkBuddy 运行时经 env 注入（PYTHONPATH 指向 sandbox-center-runtime-kit/shim、BASH_ENV、safe-bin/brokered-bin PATH 前缀等）渗入全部子进程：①pytest fixture 对 .pytest_tmp 的 rmtree 触发 safe-delete 批量守卫（>50 文件 SystemExit(1)）；②mktemp 安装链执行 venv 内二进制（litellm-proxy）被宿主拦截 `[sandbox] 命令被沙箱拦截`→pass2 家族/runner 连锁 FAIL。**证伪探针**：accept_a5.py（mktemp 安装链所在、shim 环境 FAIL）在 `env -i` 干净环境（剥离全部 CODEBUDDY_*/PYTHONPATH/BASH_ENV 注入，仅存 Homebrew 自带 sitecustomize）下 29 秒 8/8 全 PASS=环境根因坐实，代码零嫌疑。**处置=T00 基线及后续全部 accept_final/gate/pytest 取证统一经 /tmp/b14_clean_run.sh（env -i 干净环境包装器）执行**；检查 30 解释器对齐（PYTHON=.venv/bin/python）保留。同先例=审计指令"取证须无沙箱隔离环境"注记+0008/0013 环境伪影净态复跑定性。另注：总装文档口径"accept_final 单调用约 25-30 分钟"，本机负载下实测单次全量约 100 分钟（两轮管线），时延差异如实登记不影响证据效力。
- **拍板登记（T02 轮粒度，2026-11-24 用户拍板=A）**：「一轮」=一问一答对（user 行开启新轮，其后 assistant 行属同轮；连续 user 行各自成新轮）；窗口按轮取最近 max_turns 轮、超预算整轮从最旧丢弃、最新一轮自身超预算→窗口空（预算红线优先）；turn_seq=会话内轮序号截断不重编号；预算字符口径=窗口内全部 text 长度和（role/turn_seq 不计）。以上口径已写入 base/dialogue/window.py 头注+test_window.py 断言钉死。
- **D-T03-1（spec 包内不一致：注入面，0012 课一同族如实登记）**：proposal 写注入点="已 resolved 的 RAG/task 答复生成段"，design §3 只列 `chat_segments._rag_segment`。处置=按 proposal+立项验收判据（变更单 §2"省略实体命中"机器可否证）口径执行：RAG 段（经 model_generate history 加参）+task/兜底段（gateway.reply 增可选 history=None 形参经 _model_call messages= 通路；reply 非护栏 3 保护面=route/judge/safety 签名语义零改动不受影响，REF1 T04 judge_fn 加参同族先例）。登记交审计定性。
- T04（2026-11-24）：对照题集 TDD 红绿两拍（T04a=3972cc9 红 / T04b=18b5b2d 绿）——data/eval/multiturn_cases.json 15 条×五类反题（省略实体 4/指代回指 4/正常多轮 3/跨会话隔离反题 2/安全层反题 2），generator=rule_replay_2026-11-24 可复现（回放 ×2 状态逐轮一致=判定可判定 100%，时间戳不入产物对齐 ai_edge 先例）；自校验=rule_stand_in 模式 API 全量回放（非离线单规则 judge，M4F1 T05 课）。绿证据：test_simlib 8/8（含新增 3 测试）。**D-T04-1**=扩展字段 expected_rule_status/expected_entity/session_b_id/reference_answers/no_repeat_spec；**D-T04-2**=隔离反题 final 选 RAG 型问句（B 会话意图关键词题触发模板默认首实体渲染=桩行为非泄漏，如实登记）。
- **D-T05-1（真模型轨 key 失效挂起，停止条件①，0013 课一同族如实登记）**：T05 真模型轨 preflight——DeepSeek key 余额预检返回 401 invalid（非 402，key=****ad56 失效），按交接指令停止条件①"key 失效/402（真模型轨停，机制轨可继续，如实登记）"挂起真模型轨，**不静默兜底、不冒充真模型效果（铁律 9）**。机制轨（自起 mock 端点 8001）继续：runner `scripts/run_multiturn_eval.py`（--endpoint/--mechanism 双开关），终态留痕 `reports/multiturn_eval_20261124_160025.json`——**15/15 PASS，failed=0**，context_turns 实测到位、跨会话隔离=0、安全层逐字一致、状态判定与期望逐条一致；实体/编号判据在机制轨标 n/a（mock 回显不可采信）。usage=【厂商自报】（calls=58）。4 份报告中前三份为迭代调试（failed 4→3→2 收敛），终态一份为取证。#16 首值 provisional=机制轨结构判据 15/15（n=15 题）；省略实体真模型命中率因 key 失效挂起待补测，登记不填估计值。
- **D-T05-2（阈值表 #16 登记口径）**：proposal/design 写"#16 首值=真模型轨 run 命中率"，但真模型轨挂起（D-T05-1）——按铁律 9 + 停止条件①如实登记机制轨结构判据首值 + 真模型轨挂起说明，不填真模型命中率估计值。终值冻结仍=G-B100 多轮子集标注后复冻（阈值表总纪律不变）。
- **D-T05-3（T04b 受保护基线漏重算，0013 课二同族如实登记）**：T05 提交前 lint（check_protected）报 FAIL=tests/test_simlib.py 基线 `86fb83f4` vs 实际 `b150558f`——根因=T04b（18b5b2d）为隔离反题豁免新增断言合法改动了 test_simlib.py（commit stat 载 `tests/test_simlib.py | 4 +-`），但随批未重算 protected_baseline.txt 哈希行（该 commit 绿证据只记 test_simlib 8/8，漏跑 protected/control_plane 双 lint）。处置=按 spec 授权变更（T04 题集形状断言随隔离反题调整）补重算单行 sha256 `b150558f`，不整体重排（0013 课二最小插入纪律）。该缺陷非 T05 引入=T04b 遗留，借 T05 提交前 lint 抓出闭环，交审计定性。
- T06a（`6770e11`）：文本同步——诚实矩阵 FR-B04 边界行"多轮上下文/流式未做"→短期多轮 L1 已实现 Demo 口径（护栏 6：只写短期窗口、非长期记忆、不做 L2、流式未做）；AGENTS 副本在办段=执行完毕待审计（真模型轨挂起如实登记）；总汇 §8 B-S14 段（demo+工作区权威源双写，自省三条）。doc_numbers 7 文档对账 PASS。
- **D-T06-1（T01b 断言影响面漏项：accept_dashboard 检查 2 钉值，0013 课二同族如实登记）**：T06 终态回归 round1 检查 23（dashboard acceptance）FAIL——accept_dashboard.py 检查 2 的看板行钉值 `<td>5</td><td>5</td>`（sessions=5/messages=5）未随 T01b 助手落库同步（messages 5→10），而 T00 断言影响面盘点清单第 13 项误判为"accept_dashboard.py 看板 n_messages 动态展示、无钉值断言，零改动"。根因=T01b 影响面盘点按"accept_skeleton COUNT(*) 字面"扫，漏了 accept_dashboard 以字符串渲染行钉值的形态（同 D-A4-1 refs==*N 漏读脚本内字面量教训）。处置=单行钉值 5→10（sessions 列 5 不变、messages 列 5→10，判定/比率列不变，严格化同步，授权=specs proposal 断言影响面盘点），accept_dashboard 独立复跑 6/6 PASS。该缺陷非 T06 引入=T01b 遗留，借 T06 终态回归抓出闭环，交审计定性。accept_dashboard.py 不在 protected 模式（PATTERNS 只含 check_*/gate.sh 等）与 control_plane 清单，无需重算基线；lint 三绿。
- T06b（终态回归+RETURN，进行中）：两轮全量回归（gate 31×2 干净环境，内含 accept_final 六检查：gate 内层 30×2+家族 16×2+run_eval×2+factory×2+verify_traces×2+seed×2+diff=0）+pytest 全量独立 1 轮（999 passed）+RETURN.md；round1 抓出 D-T06-1 修复后重启两轮；取证数字待填，**停止，交审计**。
