# RETURN — M4F1 批次（M4 签收后首批：D-env 补跑 + 文档数字对账 + 学习曲线 + 代理指标 + 影子刷新）

> 日期：2026-11-18 ｜ 执行 agent 会话（单会话排他窗口全程）｜ 授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1（D1/D6/D7，用户 2026-11-18"按推荐"批准）+M4 SIGNOFF D-env 补跑承诺（D1=A 兑现承诺）+specs/m4f1-batch 四件+handoffs/交接指令-m4f1-batch.md。
> ⚠️ 合成演示数据 —— 本文件属 Demo 交付物，全部数字为合成演示口径；**停止条件①已触发一次（T01 D-env 挂起），如实登记不静默兜底（0013 课一）**。

## 一、逐任务红绿与交付

- **T00**（fc63e7b）：spec 四件+交接指令对入 demo+AGENTS 副本阶段段=M4F1 执行中+EXECUTION-NOTES.md 建档。key 核对=`launchctl getenv MODEL_API_KEY` 导入后 `${MODEL_API_KEY:+SET}`=SET（非空；实测 35 字节 vs 派发注记 36 差 1——按"非空即 SET"放行，值未打印未落盘）。前置：m4-exit 在 HEAD 57dbae1 ✓/git 干净 ✓/端口 8000/8001/8002 净态 ✓/**gate 24 基线 ALL PASS**（/tmp/m4f1_gate_baseline.log）。
- **T01**（965c656）：**D-env 真模型补跑挂起（停止条件①）**——机制侧全部交付：gen_ai_edge_cases.py `--source model|rules|auto`（model=DeepSeek 双档逐源生成+逐条规则 judge 自校验不一致即弃留痕+generator=model_generated_<date> 口径+逐条 model/tier/usage【厂商自报】留痕+旧规则集留 data/eval/raw/）+test_simlib 条件式严格化。实测：转发器（m4f1-lab/endpoint_adapter.py，ADR-006 先例）+tenant_config 临时改指 8002→16 调用（8 源×双档）**全数 402 Insufficient Balance**（request_id 16 条留痕）→fail closed SystemExit→tenant_config 逐字段复原一致+转发器停+端口净态。**D1=A 兑现顺延：待用户充值/换 key 后 `--source model` 重跑即出真模型集**。
- **T02a（红 de605c7）/T02b（绿 9d190df）**：AUD-01 文档数字机器对账上线。前置清零：CONSTRAINTS 落地注记 gate 20/21→现行 25（demo 副本补齐工作区 C02 注记，0006 单向覆盖）+README 复利笔记计数→现 11 篇 0001-0011+AGENTS G1 清单行→现行 25（工作区镜像同步=D3）。check_doc_numbers.py（形状照抄 check_no_skip.py，--root 注入）：5 真值文件系统推（specs 目录 12/变更单 12 去 INDEX/复利笔记 11/test 文件 50/gate 用例=run 行最大 25）；白名单 7 活文档+模式脚本头登记；gate 24→25+G1 清单补 17–21/25 行+计数演进注记+DoD 现行化；protected 基线重算。**双向判据亲测**：hermetic 故意错 24→FAIL（输出 CONSTRAINTS.md:行 文档=24 真值=25）→改回→PASS；真仓库扰动 25→24→FAIL→git checkout 还原→PASS。红证据=5 failed；绿=test_doc_numbers 5 passed。
- **T03a（红 2d9377b）/T03b（绿 ff4e362）**：S-3 学习曲线。learning_curve.py——6 周合成时间轴（seed 派生每周切片，离线 judge 复跑不走 HTTP=统计产物非行为重放，脚本头声明）；三列（自动办结率/引用正确率=判定依据暴露率/每单成本=合成价目 1 分/次非真账单）**每点 {value,n,curve_version}**；AUD-15 分母冻结条款双落（specs 顶部+脚本头）；修复注入 --fix-week 4（escalation 词表+越权，库内越权样本×6 原兜底→补词转人工）——变化如实：引用率 W4 前 ~77-80%→后 85.5/87.2%，办结率周间自然波动**含下降周 W4 37.1% 如实渲染**；同参两跑逐字节一致（零本机时钟，--now 注入）；reports/learning_curve.md（合成标注首行）+json raw；export_weekly_report.py 学习曲线消费节（只增，缺文件如实标注挂起）。红=6 failed；绿=6 passed+test_weekly_report 5 passed。
- **T04a（红 9b8da3c）/T04b（绿 8cf660a）**：D7 满意度代理。base/eval/proxy.py 纯函数（会话内用户消息≥2 且任两消息分词内容词交集→疑似未解决；**标注代理、not_csat=True，不叫 CSAT**）；阈值表 **#17 行**（⏸ provisional，先同步工作区 #16 D12 行到 demo=0006 补漏；#17 追加不改既有行）+工作区镜像；learning_curve.md 口径注记（单轮库第四列未接入=如实，接入走变更单）；control_plane manifest +base/eval/proxy.py+protected 基线 +test_proxy.py。红=7 failed；绿=7 passed。
- **T05**（42ed82a）：影子燃料刷新+双源预留。shadow_report.py 报告增"数据源清单"节（当前唯一源=仿真库合成 G2 60+AI 边缘 48；人工已办结源=**reserved 接入点预留**待 labels 批次；真模型边缘=挂起——如实不冒充）；accept_shadow 检查 3 数值断言严格化=随库重算钉值（EXPECTED_SHADOW=[108,106,2]/[48,106,45.3]/[1,100,1.0]，T05 双跑一致）；**反向红亲测**=扰动 45.3→45.4→检查 3 FAIL→还原 rc=0；独立全跑 6/6。因 T01 挂起库未变，刷新数值与 M4 幕 9.5 实演一致（45.3%/1.0% hold）——如实登记。
- **T06**（本 commit）：文本同步（AGENTS 在办段=执行完毕待审计+IMPLEMENTATION_STATUS F-04 行 M4F1 补记+总汇 §8 一行+阈值表 T04 已登记）+终态回归+本 RETURN。**停止，交审计（用户亲自派发，审计指令-m4f1-batch.md）**。

## 二、终态取证数字

- **pytest 全量**：独立 1 轮 487 passed（/tmp/m4f1_t06_pytest.log）+gate 内 ×2 各 487 passed（/tmp/m4f1_t06_gate1.log、gate2.log）——0 failed 0 skip。
- **gate.sh 25 项 ALL PASS ×2**（rc=0；/tmp/m4f1_t06_gate1.log、/tmp/m4f1_t06_gate2.log；内含 run_eval ×2 各 60/60"全部 PASS"）。
- **run_eval 零回归 ×3**：gate 内 ×2+独立 1 轮 60/60（主口径 60 条零改动）。
- **accept 家族独立取证 11/11 rc=0**（skeleton/tenant/observability/gateway/knowledge/scenepack/dialogue/closure/billing/dashboard/shadow，/tmp/m4f1_acc_accept_*.log；shadow 6/6 含检查 3 钉值）。
- **时钟注入 grep**：base/workflow|orders|eval 业务代码+新增脚本（learning_curve.py/check_doc_numbers.py/proxy.py）零 datetime.now（业务侧 5 处命中均=既有许可文件：base/clock.py 注入缺省实现/audit log/trace/gateway 落账/store.py 注入缺省——既有口径，非本批新增）。
- **端口净态**（8000/8001/8002 lsof 空）+git 干净（本 commit 后）。

## 三、偏差清单（如实，逐条带处置）

1. **D-env 挂起（T01）**：DeepSeek 端点 402 Insufficient Balance（16/16 调用，request_id 留痕）——非 401/非限流，key 本身有效、账户余额不足。处置=停止条件①：T01 停、T02–T05 继续（派发参数明文）；机制侧全交付，D1=A 兑现顺延待 key 恢复。**用户行动项：充值或换 key 后执行 `.venv/bin/python scripts/gen_ai_edge_cases.py --source model`（需 m4f1-lab/endpoint_adapter.py 转发器先起，ADR-006 先例）**。
2. **key 长度注记**：launchctl 实测 35 字节 vs 派发注记 36——按"非空即 SET"口径放行（key 值未打印未比对内容）。
3. **D-T02 对账模式收紧**：初版"gate+N 项"行匹配误伤 IMPLEMENTATION_STATUS"前 3 项逐字冻结"个案引用——按 design §1"演进至 X 项类注记取末值"口径收紧为"gate+总量声明词（现行/演进至/实况/总数/增至/共 N 项）+第/前 N 项排除"；收紧后 5 真值对账+非空转判据全绿。白名单 7 文档与模式在脚本头登记（AUDIT/SIGNOFF/RETURN/CHANGE-*/handoffs/solutions 不入白名单）。
4. **D-T03 修复词表**：首版 intent 加词实测对库内文本零判定变化（库内退款/物流/商品词汇已全覆盖）——改为按库内真实 badcase 词汇注入（escalation+越权：越权尝试样本×6 原兜底不命中→补词转人工，语义=权限类异常输入转人工的合理修复）；变化方向由 judge 实测如实显示。
5. **D-T04 内容词口径**：spec 措辞"jieba 分词 top 名词交集"，实测"快递/退款"等被 jieba 标为动词（v）→实现为名词/动词内容词交集（口径在 proxy.py 头+阈值表 #17 行如实登记"内容词（名词/动词）"）。
6. **D-T05 离线重算≠回放口径**：accept_shadow 检查 3 初版数值断言用离线单规则 judge 重算，实测与端到端回放差 1 例（c-ai-033"今天天气怎么样…"走 chat 三段式知识段 faq/rag 判 resolved，规则 judge 判 unresolved）——**离线规则 judge≠chat 链路全口径**（结构性事实，非缺陷）。处置=数值断言改为"随库重算钉值"（EXPECTED_SHADOW=T05 双跑实测重算值，库/链路任一变更即红、须变更单重算常量——不静默放宽，E8）；反向红亲测通过。
7. **阈值表 #16 补漏**：D12 登记行（工作区 2026-11-18 增）未随 M4 文本同步到 demo 副本——T04 一并 0006 单向覆盖同步（非本批语义变更）。
8. **"七验收"口径**：派发参数"七验收"未附清单——执行侧按超集处置=全部 11 个 accept 脚本独立取证（11/11 rc=0），不缺不漏。

## 四、断言影响面执行记录（0013 课二）

- gate.sh 24→25（run 25+头注+汇总行）+G1-gate用例清单.md（17–21 行补齐+25 行+计数演进注记+DoD）——protected 重算。
- protected_baseline.txt：71→73 文件（+tests/test_doc_numbers.py、tests/test_learning_curve.py、tests/test_proxy.py）+control_plane_manifest.txt 自身哈希同步（1 次 amend 补齐）。
- control_plane_manifest.txt：+base/eval/proxy.py（42 文件；gateway 零触碰——T01 经 _model_call 直呼，路由链/判定语义零改动）。
- test_simlib 条件式严格化（model 前缀集双档/逐条留痕断言；规则集口径零放宽；fixture 对 model 集不重跑防覆盖留痕）。
- accept_shadow 检查 3 严格化+EXPECTED_SHADOW 钉值（+数据源清单断言）。
- test_weekly_report 既有断言零改动（周报只增节）。

## 五、铁律自查

合成标注全覆盖（新增 .md：EXECUTION-NOTES/RETURN 首部标注行；learning_curve.md/shadow 报告首行；manifest synthetic=1）｜key 只走环境变量（值未打印/未落盘/未入 git；usage【厂商自报】标注）｜黄金集/私藏未入仓（golden_deny 326 tracked 0 命中）｜F-xx 口径唯一来源未动｜场景包不混装（gate 6 PASS）｜检查未削弱（只增不减：gate+用例 25/accept 检查 3 加严/protected 重算全部带授权链）｜数字员工审批分离未触碰｜无编造（402 挂起如实/曲线下降周如实/代理不冒充 CSAT/数据源清单如实 reserved）｜规则替身标注维持。

## 六、停止，交审计

审计派发=**用户亲自**（审计指令-m4f1-batch.md，主会话不代派——口径已登记）。审计重点建议：①T01 挂起定性复核（402=停止条件① vs 兜底边界）；②check_doc_numbers 白名单/模式误伤面抽查；③accept_shadow EXPECTED_SHADOW 钉值口径；④protected/manifest 重算授权链核对。

## 七、T01 补跑（2026-11-18，D1=A 兑现——M4 SIGNOFF D-env 补跑承诺+CHANGE-PLAN-REVIEW-2026-11-18-v1 D1=A 授权）

> 执行=主会话新派子 agent（单会话排他窗口全程）；key 经 macOS 钥匙串导入环境变量（值未打印/未落盘/未入 git）；余额预检 is_available=true CNY ¥5.69>0 放行（补跑终了 ¥5.59，两轮 32 调用合计消耗约 ¥0.10）。

### 逐任务证据

1. **预检**：`${MODEL_API_KEY:+SET}`=SET（钥匙串）；`GET /user/balance` is_available=true+CNY ¥5.69；端口 8000/8001/8002 lsof 净态。
2. **真模型生成**：转发器 m4f1-lab/endpoint_adapter.py 起 127.0.0.1:8002（ADR-006 先例，fast→deepseek-chat/quality→deepseek-reasoner，key 只经内存转发）+tenant_config.retail_demo_1 双档 URL 临时改指 8002。**首轮 16/16 调用全数成功（402 已消）但 parse 段全弃 0 条**——根因=MODEL_SYSTEM 口径即"输出 JSON 数组"而脚本原解析按单对象（偏差 D-T01a，见下）；次轮 16 调用（15 成功+1 弃：quality c-blk-006 APITimeoutError 如实留痕）→**78 条达标**（fast 30/quality 48；resolved 46/escalated 22/unresolved 10）+自校验弃 6 留痕于 manifest（self_check 2=claimed escalated 判 resolved/dedupe 3/model_call timeout 1）。逐条规则 judge 自校验（判定==expected_status，不一致即弃并留痕）全量执行。
3. **库替换**：data/eval/ai_edge_cases.json=generator `model_generated_2026-11-18`+逐条 model/tier/usage 留痕（usage note=【厂商自报】口径）；旧规则集 48 条留 data/eval/raw/ai_edge_cases_rule_template_raw.json（既有）；SIMLIB_MANIFEST total=138（g2=60+ai_edge=78）+tiers_used+dropped_in_self_check=6 重算落盘。tenant_config 逐字段复原一致（8001/8001/MODEL_API_KEY/rule_stand_in）+转发器停+端口净态。
4. **断言与检查**：test_simlib 5 passed（model 前缀严格化断言全过：双档留痕/逐条 tier+usage/台账对账）；**全量 pytest 487 passed 独立 1 轮**；shadow_report 重跑=自动解决率 50.7%（n=136）误判率 0.0%（n=130）recommendation=hold；accept_shadow 检查 3 钉值随库严格化重算=[138,136,2]/[69,136,50.7]/[0,130,0.0]+**双跑 6/6 rc=0**（/tmp/m4f1_t01_accept1.log、accept2.log）+**反向红亲测**（扰动 50.7→50.8→检查 3 FAIL 输出两值→还原 rc=0，/tmp/m4f1_t01_accept_red.log）；check_doc_numbers PASS（5 真值对账一致）；protected 73 文件哈希一致+control_plane 42 一致（accept_shadow.py/gen_ai_edge_cases.py 不在两清单保护模式内；钉值重算授权=specs S5"数值断言随库严格化重算"明文）。
5. **集成回归**：gate.sh 25 项 ALL PASS rc=0（/tmp/m4f1_t01_gate.log，内含 run_eval **passed=60/60** 主口径零改动+accept_shadow 检查 3 新钉值对账 PASS）。

### usage 统计（【厂商自报】口径）

- 次轮成功 15 调用（fast 8/quality 7）：prompt=2780/completion=6784 tokens（由逐条 usage 载体重组：同调用多候选携带同值，连续同值分组=15 组恰对 15 成功调用）。
- 首轮 16 调用（全 parse 弃）tokens 未留台账——run_eval 步骤 0 清场（0013 课三 runner 日志清场职责）先于本补跑汇总执行，取证顺序教训如实登记不补造数字；量级与次轮同阶（同 16 调用形态）。
- per-case 载体合计 prompt=14726/completion=42102（同调用多条候选重复携带=上界口径，非计费口径）。

### 偏差清单（如实）

- **D-T01a parse 形态适配**：MODEL_SYSTEM 要求模型"输出 JSON 数组"，脚本原解析按单对象（`json.loads`→`it["text"]`）→首轮 16/16 调用成功但全数 parse 弃 0 条。T01 前次挂起时 402 从未走到 parse 段，本缺陷潜伏至今（0010 课一"就绪脚本未空跑真实输出形态"再现）。处置=解析段适配：markdown 围栏剥离+外层 []/{} 兜底提取+数组逐项处理（逐项字段校验 parse_item 弃单留痕），自校验/去重/三态校验/留痕判据零改动不弱化；脚本头注释载明适配记录。
- **D-T01b 非改写样本保留**：c-ai-001（fast 档）输出与源 c-ref-001 文本完全相同（"改写"未改）——judge 自校验一致（判定 resolved==claimed），按已授权判据（判定一致+去重）如实保留，不新增"非改写剔除"判据（判据扩围未经授权，0013 课一：数量/判据边界扩围须用户亲批）；对账影响=该文本与 G2 库 c-ref-001 重复计数一次（影子 n_total=138 含此重复），后续剔除或改写口径收紧走变更单。
- **D-T01c usage 台账清场时序**：logs/calls.jsonl 被 gate run_eval 步骤 0 清空（0013 课三规定动作）先于本补跑 ledger 汇总；per-call usage 改由逐条载体重组（15 组恰对 15 调用）+首轮 tokens 如实登记"未留台账"。

### 铁律自查（补跑节）

合成标注全覆盖（manifest/ai_edge synthetic=1+通知行不变）｜key 只走环境变量（值未打印/未落盘；余额接口响应不含 key）｜检查未削弱（钉值=随库重算严格化，反向红亲测；test_simlib 严格化断言零放宽）｜run_eval 主口径 60 条/判定四级/安全层/路由零触碰（gateway 零代码改动，_model_call 既有白名单通路）｜usage=【厂商自报】标注逐条+台账两处｜规则替身标注维持（generator 字段载明真模型路径）。
