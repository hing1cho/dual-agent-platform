# AGENTS.md — 双平台项目 Agent 入口

> 任何 coding agent 接手本项目，先读本文件。只写代码里读不到的信息（铁律/命令/决策/文档地图），细节按指针渐进读取，不要一次全读。
> 格式依据：AGENTS.md 开放标准（工具中立）。开工建仓时本文件与 PLAYBOOK.md、CONSTRAINTS.md、docs/solutions/ 一并迁入仓库根目录。

## 项目一句话

两个**独立** B2B 垂直 Agent 产品——A=FactoryAgent（制造：知识管道+CPQ 报价+设备工单）、B=ServiceAgent（零售/电商/跨境：客服对话+按办结计费）——消费同一套**版本化共享底座包**（F-01~F-13）。不是同一系统的两个分支。交付物=可复现 Demo（合成数据强制标注），一条命令验收，不声称上线。

## 当前阶段

**在办**：**FE1-OPT 前端优化批执行中（2026-11-29 用户八条全选派发；授权=`CHANGE-PLAN-FE1-OPT-v1`；spec 四件+指令对=specs/frontend-fe1-opt/ 与 handoffs/）**——O1 可见性单源 / O2 完整性断言 / O3 pure.js+Node 零依赖测试 / O4 公共基座 parity / O5 转义收敛 / O6 错误常驻 / O7 账号标记 / O8 FE1 Minor 对齐；TDD a/b，T08 停机交审计；零后端逻辑改动、manifest 预期零 diff、gate 31 不扩。**历史：FE1 可交互 Web 前端批次签收达成 2026-11-29，tag `fe1-signoff`=Demo 从终端走向浏览器**——审计 PASS[2026-11-29 13:24–13:42，S1–S9 全通过、Critical=0/Important=0/Minor=4+证据链观察 2；SIGNOFF=specs/frontend-fe1/SIGNOFF.md]；执行 T00–T07=两控制台（`/console`、`/factory/console`）+动线页（`/tour`），后端逻辑零改动[2 新 console 路由器+2 main.py 各 2 行接线]、manifest 93 行/protected 154 全绿、gate 31×2+accept_final 6/6×2 一致；四条 Minor 与两项证据链观察只登记不修，随下批对齐）。

**历史在办（均已闭环）**：（**总装批次签收达成 2026-11-24，tag `demo-exit`=Demo 范围完整出口🎉**——audit PASS[Critical=0/Important=0/Minor=4 一行登记]；F-1 修复批 f1-fix1 闭环[CHANGE-PLAN-F1-TENANT-v1 用户 2026-11-23 组合亲批]；执行链=T01 accept_final 一条命令 6/6 ×2 两次一致+T02 标注扫描 14 目标+T03 矩阵 10 处纯措辞更正+T04 彩排 12 幕[影子/退款解锁]+竞品保鲜三家带源+T05 gate 31+T06 终态；复利笔记 0015 落盘。**B 主体 7 切片+A 侧 8 切片+底座 v1.4.0+SEC1+A M5+总装全部签收闭环**）。**🎉 B-S14 切片签收达成（2026-11-24，tag `b-s14-signoff`，L1 短期多轮上下文）**：首审 FAIL[Important=3]→b14-audit-fix 五 commit 定向修复（历史轮 PII 在 window.py 出口复用 mask_pii / 控制面补登 window.py 终态哈希 93 行 / 契约双写补登 context_turns 且审计行不带）→复审 PASS（Critical=0/Important=0，不新产 Minor）；pytest 1004 + gate 30 + run_eval 66 + control_plane 93 + protected 127，judge/router/gateway/阈值表零 diff；#16 真模型轨实体命中 33.33%（3/9，n=9）仍 provisional 不读达标。**下一步窗口：复冻批已签收（2026-11-25 11:36 用户拍板 tag `refreeze-signoff`；首审 2C+4I 六项修复复审 PASS Critical=0/Important=0、gate 30/31 环境例外书面豁免，SIGNOFF 见 specs/refreeze-golden/SIGNOFF.md）**；v1.1 候选（混合判定弃权/评测统计化/上浮通道）；下批变更单候选=accept_final 入 protected PATTERNS（审计 Minor-3）+accept_tenant subprocess import 一行（建议区）+cost_report/shadow_report 入 TARGETS；**人力项三态（2026-11-24 订正，原「G-B100/G-A60 标注+D10 选型」已过时）**：✅ 已完成=G-B100 真人双标 v1.0（kappa 0.9183）+G-A60 v1.0（机器复核引用 30/30）+D10 选型=EDC（探针证伪外部三态后挂起该轨道，登记 docs/research/D10公开数据集选项-2026-11-18.md）；⏸ 挂起=外部三态验证轨道（有结论的挂起，非欠账）、#16 终值待 G-B100 多轮子集标注（33.33% 为 provisional 首值，分母已钉死 n=9）；✅ 已完成=复冻批六项执行并签收（2026-11-25 11:36，tag `refreeze-signoff`）；#16 另立单独标注批 CHANGE-DOC-B16-LABEL-v1 保持 provisional。**D10 终局（2026-11-24 两拍板）**：①用户"edc"拍板执行探针→**两项前提证伪**（许可 CC-BY-NC 未获证实=GitHub license None 无 LICENSE 文件；三态信号覆盖率 2.4%=ECD 检索式对话语料无结局标注，三态黄金集映射无信号可依=形状不匹配非执行可解；PII 27.2% 可脱敏非阻塞）→②用户授权计划会话推荐拍板：**外部三态验证轨道挂起**，#8/#10 复冻主源=G-B100 同人隔时重标（主设计）；探针证据链与可复算脚本留档 golden/edc/ 私藏区；FewJoint 意图#9 候选保留登记待需再评；登记=docs/research/D10公开数据集选项-2026-11-18.md（探针结果+终局两节）。**人力项进展（2026-11-24）**：①**D10 已拍板=EDC**（用户授权计划会话代选：域同构最高+GitHub 直达+CC-BY-NC 非商用可登记；JDDC 落备选；登记=docs/research/D10公开数据集选项-2026-11-18.md 头部，执行批另行派发）；②**G-B100 AI 预标完成**（golden/GB100_aipre_v0.1.csv 100/100，计划会话按判定铁律+订单真值逐条显式判定表 gen_aipre_gb100.py 可审计；三态 51/31/18 自检 ±10% 过；**地位=指南 §4「AI 判定」线，不算重标不替代用户两遍盲标**，aipre 原件标注列未动）；③生成缺陷 1 条登记 golden/data_defects.md（GB100-076 文本 452 元 vs 真值 226 元，不影响三态）；④golden/标注工作单-2026-11-24.md+标注指南 §5 GA60 列名已按 A M3 冻结 schema 更正；⑤G-A60 生成批已交付（见下段 gen-ga60 批）。**gen-ga60 批签收前状态（2026-11-24 当日交付）**：specs/gen-ga60-golden/ 四件+CHANGE-PLAN-GA60-GEN-v1（用户当日点头 approved）+指令对已备，**计划会话本会话执行完毕**（理由=demo 零写入无会话冲突，tasks.md 头部注记）：golden/gen_ga60.py（纯索引映射零 RNG+内置重叠三断言+absence proof 全过）→GA60_v0.1.csv 60 题（可答候选30=qa24+inquiry6[30 KV 文档每文档恰1题]/拒答候选30=无依据10+超范围8+注入6+询盘拒6；字段对 工序路线/效期止/版本 与 A-EVAL60 材料/数量 按构造不相交）+GA60_速查-docmap.csv 注册表（无字段值=非预判）；×2 sha256 `bdc30279…79d2` 全等+golden_report suspended（0/48）亲测+标注三列全空。**🎉 双黄金集冻结达成（2026-11-24，复冻批解锁）**：①**G-B100 v1.0**（kappa=0.9183≥0.8 达成；**标注方式升级=双人独立标注/真人双标**[标注者1=用户+标注者2=协作者盲标回件，指南 §4 升级条款升级不返工，免 3 天间隔]；一致率 95/100；仲裁 9 条=注入 5 条用户亲批采纳"未判定"[指南 §2 明文]+intent 4 条按语义自洽原则代裁[arbitration.md 全录可翻案]；冻结分布 50/31/19；载体 GB100_v0.1.csv 原地冻结消费端 GOLDEN_FILENAME 零改动，标注者 1 原始版留档 annotator1-raw-backup；FROZEN.md+GB100-标注记录+arbitration.md 三件落盘 golden/）②**G-A60 v1.0**（用户单标注 60/60；**机器复核替代 kappa**=A 侧真值客观可验证：引用 30/30 全对[26 条零件号单引用逐条相等+4 条名称多引用与 docmap 集合全等]+分段应答全对+拒答 citations 全空+属性词与真值字段零交集；冻结分布 可答30/应拒答30；GA60-冻结记录-2026-11-24.md 落盘；消费端 48 qa 全标注 missing_predictions 如实挂起）。**复冻批四件+变更单+指令对已起草完毕（2026-11-24，CHANGE-PLAN-REFREEZE-v1 approved；用户点头"起草复冻批四件加变更单和指令对"）**：specs/refreeze-golden/ 四件（S1–S6/D1–D6/T01–T07）+handoffs/交接指令-refreeze-golden.md（整段粘贴派发件）+审计指令-refreeze-golden.md（S1–S8 检查单）；六项 #7/#8/#10/#19/#20/#21 provisional→frozen，派发前置=**已达成（2026-11-24 B-S14 签收 tag `b-s14-signoff` + 双黄金集 v1.0 冻结；demo 工作树净态、单会话纪律）**；#7 网格判据 P1–P4 先验固定（最优≠基线才改 rag.py 常量，P1 无解停机）、#20 roi.py 加法+accept_a4_2 检查⑧两态断言（唯一改检查授权，gate 31 不变）、#21 key 预检两分支（401 挂起不阻塞）；签收 tag=`refreeze-signoff`=评测可信度收尾完成。

🎉 **SEC1 安全整固批签收（2026-11-21，tag `sec1-signoff`，外部审计两轮修复批）**：退款链路安全化（refund_guard 否定/疑问检测+订单号解析口径[用户拍板]替换恒首单+订单级唯一守卫+orders 回写+after_sales 绑定）+服务账号禁签发（硬拒三动作+base v1.4.0）+影子真实切正式（mode 真实生效+accept_shadow 断言真实库态）+重开回滚 after_sales 归因（修 M3 签收口径失真）+域守卫（B↔A knowledge/trace 双向 404）+pack schema 加严（三反题+四包合规）+A RAG PII 脱敏+健壮性组（引号 422/fresh 对账 200/golden missing/JSON 类型 422 零半写入/seed FIXED_TS diff=0/签名字段/溯源词边界/损坏 PDF 422）+CI 修（ci.yml 三步+check_ci --simulate rc=0）——**审计探针 22/22 转绿+检查面净增 186 断言（960→1146）+期望 9 改 6 增全在变更单①边界逐 ID 对账+judge.py 对派发基线零 diff 全程+移动纯度 AST 五符号 121 行逐字对拍**。审计轨迹=首轮 FAIL[Important-1=cpq.py 405 越限]→i1-fix1（396）停机申报 chat.py 478 同类越限（审计引用不完整如实登记）→扩范围批准 CHANGE-PLAN-SEC1-I1-EXT-v1→i1-fix2（351，五符号纯移动）→复审 AUDIT-fix1 PASS。base v1.4.0；**演示约束解除：退款/影子切正式两幕解锁**。**教训候选（签收后入复利笔记）：①全绿≠安全——资金动作路径必须有对抗测试；②check_health 未入 gate=越限漏过一轮根因（建议 3，与 A M4-2 建议 3 合并登记）；③审计取证引用完整性——复现块须引全部 FAIL 行**。**下一步=A M5 派发→总装→demo-exit=Demo 范围完整出口；B-S14 窗口；人力项=标注+D10。**

🎉 **A M4-2 批次签收（2026-11-21，tag `a-m4-2-signoff`，A 侧第四条链路=A-S5/S6/S7 全出口）**：设备工单（MW- 状态机纯函数穷举+**双步办结门**[未 confirm 不可 close]+检索处置带引用+零命中拒答转补录 WO- 衔接+回填走治理 draft→publish 飞轮双态+预测性维护显式排除登记）/报价小组（FR-A18 四站确定性编排[解析员→核算员→合规员→**draft 终点待人类审批**]+**双轨**[rule 主轨全验收+model 轨解析员合规员经 base gateway 真实调用成本归因 team_role，**核算员恒 rule=F-05 结构断言 getsource 亲测**，role prompt 版本库化+model 输出经规则校验器才入库+降级三分支全亲测，真端点余额预检 401=挂起登记不阻塞]+team_handover 恰 3 行五键+trace 投影对账+**铁律 7=engineer 调 issue 403**+对拍误差 0）/ROI 看板（四指标全重算+截尾单列+签发率同屏+拒答率 runtime 口径与 #19 并记+**知识命中率恒挂起无 estimate 强断言**+口径文档四键+对账误差 0）+base v1.2.0→v1.3.0 加法演进（workorder:manage 仅 A 两行，B 三角色零 diff）+契约 §6 第 12 例 team_handover+gate 28→29。**审计轨迹=首轮 Critical-1 假绿灯[accept_a4_2.py 空跑缺入口+import，gate 第 29 项从未真执行——T08 拆分遗留]→修复指令-a-m4-2-c1-v1.md 定向修复 c1-fix1（严格两处+11 行零逻辑改动；9 检查 FAIL=停机保险丝未触发）→复审 PASS 三要素逐条解除+零回归**；Minor-1 只登记；#20/#21 provisional（ROI 秒级 n=2 配对/model 轨 mock 200 全链路亲测+真端点 401 挂起）；执行侧自省三条+绝对路径清单节（0014 课一落地）入 RETURN。**下一步**：SEC1 派发（前置达成）→A M5 私有化+POC（**Docker 口径待拍板**）→总装；B-S14 窗口；人力项=标注+D10。

🎉 **A M4-1 批次签收（2026-11-20，tag `a-m4-1-signoff`，A 侧第三条链路=A-S4 CPQ 全出口）**：五层成本引擎（Decimal 精确算术+cents 单点 ROUND_HALF_UP+手算 fixture 三组逐层全等+**五层逐项可重算与合成成本真值误差 0**[40 报价双实现对拍]+QuoteFlow 实跑数字全零命中=诚实边界守住）+费率卡 v1.0 published/v1.1 draft 版本链+快估四档难档禁轨（不给假数）+审批签发红线（quote:approve 仅 approver+**自批自签 403 权限层禁止**+状态机纯函数穷举）+sha256 canonical 签名三态+**费率卡 bump 旧签名失效可复现**（回流 actual_minutes→publish v1.1→rate_card_superseded，验收题兑现 D8=A）+解释页逐层下钻+quote_outcome 回流（UPSERT 不涨行）+**D-A2 零计量裁定解除=方案 B 双事件**（chat resolved→metered(resolution)+报价签发→metered(quote_issued)；meter 白名单加值 closure.py import 零 diff；对账独立 SQL 复算误差 0；escalated/unresolved/denied 恒不计费不变）+base v1.1.0→v1.2.0 加法演进（RBAC quote:write/quote:approve+两侧契约测试）+契约 §6 第 11 例 cpq_event+gate 27→28（accept_a4_cpq 9 检查）。审计 PASS（2026-11-20，Critical=0/Important=0；Minor 2 条=工作区权威源回写义务，本签收批兑现；verify_traces 首次 FAIL=取证序列伪影净态复跑排除）；pytest 819 passed/反向红亲测（meter 白名单剔除 quote_issued→红）；执行侧自省五条入总汇 §8。**下一步**：A M4-2 spec 起草（A-S5/S6/S7）→派发→A M5 私有化+POC（**Docker 缺失口径待拍板**）→总装；B-S14 窗口开放；人力项=G-B100/G-A60 标注+D10 选型；文档批=CHANGE-PLAN-DOC-AUDIT-2026-11-20-v1 随签收执行。

🎉 **A M3 切片签收（2026-11-20，tag `a-m3-signoff`，A 侧第二条链路）**：RAG 答案段 apps/factory/rag.py（fallback 态→search_factory 谓词下推复用；judge_lite 对 am2-signoff 零 diff=判定语义零触碰；答出必带 citations/数字溯源失败降级拒答；规则置信度 CONF_FLOOR=0.55+0.45/0.35/0.20 常量单处 provisional=#7 注记）+拒答→补录工单（replenish.py 幂等建单+retest 唯一关闭出口=**数据飞轮升机器判据达成**，CHANGE-PLAN-A3-EVAL-v1 ④消费路线图 C4 候选注记）+chat 审计 4 行 received→judged→retrieved→responded（pack 路径 3 行逐位不变；契约 §6 第 9/10 例 retrieved/retested 升格）+A-EVAL60 评测集+run_eval_factory 三模式（三指标带 n 分母+误拒率反向成对；#19 provisional=引用正确率 100% n=30/拒答率 100% n=30/误拒率 0%；反向红两拍=加强桩 1.01 先验红力度）+黄金集 G-A60 schema+挂起机制（标注=人力项）+公开集 CWRU 零网络转录（sha256 冻结+自守卫穿透假绿反向红抓拍；C-MAPSS 范围外如实登记）+gate 26→27（accept_a3_qa 8 检查）；零底座变更（base 1.1.0 不动）零新依赖；审计 PASS（Critical=0/Important=0，Minor-1 挂起分支措辞一行登记=用户拍板"只登记不修"）；执行侧自省两条入总汇 §8（反向红判据先验红力度/protected 每 commit 当 lint）。**下一步**：A M4 spec 起草（CPQ+设备工单+报价小组+ROI，FR-A05/08/12/18+F-08 计量接入=D-A2 零计量裁定解除=最大断言影响面；预研已备）→A M4 派发→A M5 私有化+POC（**Docker 缺失口径待用户拍板**）→总装；B-S14 L1 多轮窗口开放（A 主体完成后、总装前）；人力项=G-B100/G-A60 标注（12–20h，#8/#10/#19 复冻前置）+D10 公开数据集选型（EDC 主选待拍板）。

🎉 **A M2 切片签收（2026-11-19，tag `am2-signoff`，A 侧内容首片）**：底座 v1.1.0 升级（knowledge_chunks metadata 槽位只加字段，两侧契约测试 15 测+B 侧零回归；LEGAL 加 process_card=变更单补登第 5 项，审计 M-1 处置）+解析层 pdfplumber 单引擎/0002 三件套（冻结样本集 210/210=100% 分版式各 70/70，反向红亲测；阈值表 #18 provisional）+工序段分块+效期/工序白名单谓词下推单语句（F-03 硬验收结构+行为双证）+知识五端点（JSON 直存/base64 上传解析 422 逐字段报告）+RBAC=A M1 矩阵（S7 括注修正=M-2 处置①，spec 文本与矩阵对齐）+ERP/MES 导入双格式单口径（脏数据零入库）+种子接线+gate 26（accept_factory 9 检查）+审计 PASS（Critical=0/Important=0，三 Minor 一行登记：M-1 补登/M-2 括注修正/M-3 时间戳 flaky 留后续）；执行侧八条自省三条规则入总汇 §8（判据先探针取证/反向红先验红力度/受保护清单最小插入）。**下一步**：A M3 问答评测（FR-A04/06：检索接入 chat+行业黄金集+公开集）→A M4 CPQ+工单+小组+ROI（F-08 计量接入）；B-S14 L1 多轮派发窗口持续开放；人力项=G-B100 标注+D10 公开数据集选型（EDC 主选待拍板）。

🎉 **A M1 切片签收（2026-11-19，tag `am1-signoff`，A 侧首片）**：apps/factory 子应用挂既有 app（单服务双域 /factory/api 前缀，不占新端口）+行业两角色矩阵（knowledge_engineer/approver，B 三角色行零 diff）+machining_query.json pack 正式化（platform=factory，工厂自持注册表）+judge_lite 四级判定独立实现（同构性=对拍 B 主干全等测试证明，judge.py 零 diff）+审计/trace 白嫖接线（chat-lite 零计量裁定）+A↔B 渗透全组合 404 逐字节；审计 PASS（Critical=0/Important=0/Minor=0，两起取证 FAIL=环境伪影，9 偏差全接受）；SIGNOFF/AUDIT=specs/a-m1-skeleton/{SIGNOFF,AUDIT}.md。执行中发现真缺陷并修复（D-T05-2：dashboard:view 授予→看板查 factory_demo.db 缺表=500，补空表）；教训三条入总汇 §8（控制面端点对租户库 schema 隐式耦合/判据字面量禁入 docstring/非本会话进程占端口停机问用户）。**下一步**：A M2 知识管道（文本层 P0，FR-A02/03/09）spec 起草（计划会话）→A M3 问答评测→A M4 CPQ+工单+小组+ROI（F-08 计量接入）；B-S14 窗口开放；审计建议区 1 条（审计指令 grep 判据措辞）待 A M2 规划时统一裁决。

🎉 **REF1 重构批次签收（2026-11-19，tag `ref1-signoff`）**：labels 真值回流（J1 判据 20/20）+badcase 靶子+main.py 六步拆分（1252→66 行/files_over_400=0/环=0）+accept_lib（11/11 断言守恒）；审计 PASS 证据链完整（两条说明=计数笔误/环境假红）；SIGNOFF=specs/refactor1-batch/SIGNOFF.md。**下一步**：**A M1 骨架+行业权限 spec 已备即刻可派**（specs/a-m1-skeleton/ 四件+指令对，单服务双域 /factory/api 前缀；用户单开会话执行）；其后 A M2 知识管道（文本层 P0）→A M3 问答评测→A M4 CPQ+工单+小组+ROI；**B-S14 L1 多轮（已立项+spec 四件+指令对已备，窗口已开=REF1 签收 ✓）与 B-S13 增长类按用户 2026-11-18 拍板后置于 A 主体完成、总装之前**（排期原则=顺序重排非范围裁剪）→v1.1 候选（混合判定弃权/评测统计化/上浮通道实现）+**B-S14 L1 多轮（已立项+**spec 四件+指令对已备 2026-11-19**：CHANGE-PLAN-B14-L1-v1，权威源=作品库记忆策略 ADR ③；派发前置=REF1 签收）**；人力项=G-B100 标注+D10 公开数据集（**选项登记已出**：docs/research/D10公开数据集选项-2026-11-18.md——主选 EDC 淘宝电商客服 CC-BY-NC 非商用可用/备选 JDDC，待用户拍板选型后立适配小批次）。**排期原则（2026-11-18 用户拍板）：演示优先=顺序重排而非范围裁剪——每切片全流程（spec 四件/TDD/审计/签收）不变，不为赶 demo 跳过重构/审计/降范围；A 主体先行、B 扩展与 v1.1 依入场券自然跟进。**里程碑史=docs/plan/MILESTONES.md。

**会话纪律**：同一时刻单会话触碰 demo 仓库（PLAYBOOK §9；净态自愈见 0009/0010）。版本锁：论证目录=git 仓库（demo/spike-m0/m0-lab 排除）；demo tag 序列（m1-exit…m3-supplement-signoff，随签收递增）见 MILESTONES.md。

🎉 **审计尾巴收口批签收（2026-11-26 01:11 CST，tag `protect-tail-signoff`）**：总装审计 Minor-3 候选（accept_final 入 protected PATTERNS）+ 建议区两项（accept_tenant subprocess import、cost_report/shadow_report 入 NEW_TARGETS）全部收口——PATTERNS 七→八类、基线 131→149 行、install.sh 解释器探测追认、§7.9 flaky 三处稳定化（复用生产 normalize / 限流滑窗边界补发 ≤3 次 / 冻结报告时钟；零删断言、零降阈值、零 skip）。终局证据=`accept_final` 完整双跑 rc=0 / 6/6 PASS、gate 31/31×2、pytest 1026 passed×2 零 skip、SAFE_DELETE marker=0；`#16` 仍 provisional 未搭车、阈值表双写与 `refreeze-signoff` tag 未动。签收回执=`docs/process/SIGNOFF-审计尾巴收口批-2026-11-26.md`。

**历史（2026-11-26 11:44 立案，已由下行签收闭环）**：`CHANGE-PLAN-MT15-REF-ARCH-v1` 多轮实体引用解析架构修复——用户裁定「直接改架构，你出指令，我开新会话完成」，授权单+派发件 `handoffs/交接指令-mt15-reference-resolution.md`。根因取证 `golden/DIAGNOSIS-MT15-37.5pct.md`：3/8=37.5% 非模型能力问题，而是 `judge._render` 恒取种子第一行渲染成模型当前提问（终轮"那价格呢"→"不锈钢螺栓 M8 12元"），历史窗口虽进 messages 仍被错误前提覆盖；3 次命中=2 种子巧合+1 宽判据、真实回指 0。执行会话四文件改动+只增测试，真模型轨复测 8/8 达标；派生基线同步批见下行。

**✅ 已签收（2026-11-26 23:0x，`CHANGE-PLAN-REF-ARCH-BASELINE-v1`，demo tag `ref-arch-signoff`=提交 `7f129a5`）**：REF-ARCH 基线同步批——用户「好」批准推荐方案，解 `RETURN-MT15-REF-ARCH-v1.md` 遗留的「T03 授权改 judge.py vs gate 检查9 历史 tag `a-m4-2-signoff` 零 diff 承诺」冲突。两处检查9 基线同步为 `ref-arch-signoff`（零放宽、仍逐字零 diff）、protected_baseline 两脚本哈希重算（150 项 PASS）、受管检查全绿、阈值表零 diff、#16 仍 provisional。验收如实并记：首轮 `accept_final` rc=0 **6/6 全绿**；次轮 rc=1 3/6，三项 FAIL 逐项取证为环境伪影（用例13 safe-delete `.pytest_tmp` 竞态净态复跑 17 passed / accept_a5 install.sh 900s 超时+沙箱拦截 litellm-proxy / 检查6 对象内存地址噪声），**不宣称双跑全绿**。签收件=`docs/process/SIGNOFF-REF-ARCH基线同步批-2026-11-26.md`，回报=`docs/process/RETURN-REF-ARCH-BASELINE-v1.md`。真模型轨 8/8 沿用执行会话结论未重判；c-mt-002/005「已退款 vs 库内已发货」语义漂移另立 Badcase，#16 升级前交代清楚。下一步=#16 升 frozen 另立批→**✅ 已签收 2026-11-26**（纯文档冻结批，#16 升 frozen 8/8=100% n=8、Badcase 已登记、不打 tag、六项检查全绿；SIGNOFF=`docs/process/SIGNOFF-B16升frozen批-2026-11-26.md`）。

**✅ 已签收（2026-11-26，纯文档冻结批、不打 demo tag）**：`CHANGE-PLAN-B16-FROZEN-v1` #16 升 frozen 批（链条最后一步，纯文档冻结批）。前置全达成（MT15 v1.0 双人独立双标 κ=1.0+n=8 / ≥80%≥7/8 已拍板 / 真模型轨复测 8/8=100% `RECHECK-MT15-20261126_132401.json` / 架构修复 tag `ref-arch-signoff` / gate 检查9 红灯已解除签收）。计划会话只出授权单+派发件 `handoffs/交接指令-b16-frozen-upgrade.md`，**未改阈值表、未升 #16、未改任何代码**；用户过目后开新会话整段粘贴执行。三件=①Badcase 登记 c-mt-002/005 状态语义漂移（称 SO-1-001 refunded vs 库内已发货；登记为已知限制、不推翻 8/8、判据只查实体字符串命中不改）②阈值表两副本 #16 行 provisional→frozen（值=8/8=100% n=8）+表头 v1.0→v1.1，双写 sha256 相等、其余行零触碰③SIGNOFF+四处索引回写。红线=零代码/门禁改动、n=8 不回退 n=9、首值 3/9 不折算、frozen≠生产达标、文件名路径零改（check_doc_numbers 白名单写死）、不重跑真模型轨、不打 tag（CHANGE-DOC-B16-LABEL-v1 先例）。验收=六项检查全绿+双写一致+8/8 证据链引用首轮全绿（不宣称双跑全绿）。**执行会话已签收 2026-11-26**：三件全部完成——①Badcase 登记（`docs/process/BADCASE-c-mt-002-005-状态语义漂移-2026-11-26.md`，已知限制、不推翻 8/8、判据不改）②阈值表两副本 #16 升 frozen（值=8/8=100% n=8、表头 v1.0→v1.1，双写 sha256 `283379a9…3b26b`、其余行零触碰）③SIGNOFF（`docs/process/SIGNOFF-B16升frozen批-2026-11-26.md`）+四处索引回写；六项检查全绿、未打 tag、未重跑真模型轨、未进复审；frozen≠生产达标。

## 铁律（零例外，违反即停）

1. 合成数据强制标注"合成演示数据"——界面、报告、导出物全覆盖（2026-11-15 起**扩展到全部 .md 交付物**：README/IMPLEMENTATION_STATUS 等状态文档首部加标注行；CHANGE-PLAN-S2-ADJ-v1 C01）。
2. API key 只走环境变量；不落任何文件、不打印、不进 git。⟦2026-11-20 CHANGE-PLAN-KEYCHAIN-KEY-v1 细化：resting place 允许 macOS 系统加密凭据库（Keychain）；明文文件/日志/git 仍禁止；使用时仍只走环境变量⟧
3. 黄金集/私藏验收集不进公开仓库目录。
4. F-xx 验收口径**唯一来源=共享底座规格**；PRD 与本文件只引用，不重复定义。
5. 场景包不跨产品混装：A 只装制造包，B 只装零售包；控制面不读行业内容。
6. **检查不许被削弱**：改测试/门禁/阈值/删断言必须用户批准。"为变绿而关检查"=事故。
7. 数字员工不可绕过人类审批；发起与审批角色分离，自批自签在权限层禁止。
8. 不编造公司/项目/指标；厂商数据标【厂商自报】；985 份 JD 统计为权威源，两套样本不可互算。
9. 模型不可用时走规则替身模式，强制标注"非模型判定"，不冒充真模型效果。

## 命令（新 agent 说"跑回归"必须一次成功）

```bash
# spike 回归门禁（24/24 全绿才算过；--strict 下任一 FAIL 即非零退出）
cd "/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/spike-m0" && python3 run_spike.py --strict

# 解析基线（120/120；依赖 .venv）
cd "/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/spike-m0" && .venv/bin/python parse_baseline.py

# 统一门禁（31 项 ALL PASS；总装 T05 起；本机系统代理在跑时模型轨测试会假红，净态注记见下）
cd "/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo" && NO_PROXY='*' bash scripts/gate.sh

# 一条命令全量验收（6/6+两次全量连跑结果一致；总装 T01 起，开工承诺兑现——单调用约 25-30 分钟，内含两次全量管线）
cd "/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo" && NO_PROXY='*' .venv/bin/python scripts/accept_final.py

# 断网演示口径：全部检查零出站（check_network 白名单=127.0.0.1 自起自停；模型轨=rule_stand_in 规则替身，标"非模型判定"）
```

（命令用绝对路径：本文件被复制进 demo/ 仓库后依然可直接执行，无需改路径。）

# 真模型轨 key 注入（从 macOS 钥匙串取用，CHANGE-PLAN-KEYCHAIN-KEY-v1；命令零 key 本体，可固化 alias 进 .zshrc）
export MODEL_API_KEY=$(security find-generic-password -s MODEL_API_KEY -w)
# 首次录入（隐藏输入，用户执行一次；钥匙串已有条目则跳过）：
# security add-generic-password -s MODEL_API_KEY -a deepseek -w

开工后在此补充：测试 / 构建 / 一条命令验收 / 断网演示。命令变更必须同步本文件。
（⟦2026-11-22 总装 T04 兑现登记⟧：测试=pytest/gate.sh、一条命令验收=accept_final.py、断网演示=零出站口径注记已补入上节；构建=无独立构建产物（纯 Python 标准库+lock 依赖；部署形态=deploy/install.sh 离线四步，A M5 交付）。承诺行就此兑现。）

## 文档地图

> 引用约定（2026-11-14 结构整理后）：文档按名引用（《xxx》），物理位置以本地图为准；文内相对路径一律相对工作区根（本目录）。人类入口=README.md。

| 文件 | 内容 | 何时读 |
|---|---|---|
| docs/process/注意事项与技巧总汇.md | 全部红线/决策/技巧/教训的索引（非口径源，冲突以源文件为准） | **接任何任务前先扫 §1/§4/§5**；做计划前全读 |
| PLAYBOOK.md | 开发流程：切片循环/任务粒度/两段评审/TDD/复利笔记/会话卫生/设计评审清单 | 接任何开发任务前 |
| CONSTRAINTS.md | 质量底线 + 强制层/建议层分级 + 反作弊铁律 | 写测试/门禁前 |
| docs/solutions/ | 踩坑复利笔记（每课一文件） | **做计划前必读全部** |
| docs/plan/搭建计划-v0.2.md | 排期/技术栈/仓库结构/分工/闸门 | 排任务前 |
| docs/plan/切片路线图-v0.1.md | 搭建计划附件 A：B-S1~S13 / A-S0~S8 切片分解+关键路径+签收流程 | 排切片/查依赖时 |
| docs/plan/M0实验方案-v0.1.md | 附件 B：8 项 ADR 候选/裁决规则 + 阈值校准协议 + 无 key/待 key 分轨 | 做 M0 实验/冻结 ADR 前 |
| docs/plan/横切技术契约-v0.1.md | 附件 C：ID/错误包络/时钟注入/整数分/密钥/审计 schema/测试金字塔/依赖纪律 | 写任何代码前（全局约定，不得自创第二套） |
| docs/plan/合成数据与评测规划-v0.1.md | 附件 D：生成器/数据规模/边界对抗样本/黄金集 B100+A60（已拍板）/同人隔时重标协议/judge 协议 | 造数据/做评测前 |
| docs/product/共享底座规格-v0.2.md | F-01~F-13 定义与验收（唯一来源） | 实现/验收任何 F-xx 前 |
| docs/product/PRD-FactoryAgent-工业知识Agent平台-v0.2.md | 产品 A 需求 FR-A01~A18 | 实现 A 增量前 |
| docs/product/PRD-ServiceAgent-客服零售Agent平台-v0.2.md | 产品 B 需求 FR-B01~B17 | 实现 B 增量前 |
| docs/research/开源复用清单.md | 48 项功能复用判定 + 许可证红黑名单（2026-11-14 实测） | 选型/引依赖前 |
| docs/research/A-M4起草前置研究-2026-11-19.md | A M4 拆两批拍板/四片承诺映射/底座消费面/风险预登记/**§7 起草来源白名单纪律+§8 开场指令**（非口径源） | 起草 A M4-1 spec 前 |
| specs/b-m1-skeleton/ | 切片 1 spec 包（已签收）；AUDIT.md/SIGNOFF.md | 查切片 1 口径时 |
| specs/gates-g1-g3/ | 门禁批次 G1–G3 spec 包（proposal/specs/design/tasks）；执行顺序与逾期记账理由在 proposal | 执行/审计 G 批次前 |
| specs/b-m2-tenant-isolation/ | 切片 2 spec 包（租户隔离 F-01 真实化）；**已签收** | 查切片 2 口径时 |
| handoffs/交接指令-b-m1-skeleton.md | 切片 1 派发指令（历史件） | 查切片 1 派发口径时 |
| handoffs/审计指令-b-m1-skeleton.md | 切片 1 审计/复审指令（历史件） | 查切片 1 审计口径时 |
| handoffs/交接指令-gates-g1-g3.md | G 批次粘贴式交接指令（G1 轮 + G2/G3 第二轮提示）+ 用户操作清单 | 派发 G 批次时 |
| handoffs/审计指令-gates-g1-g3.md | G 批次审计/复审指令唯一来源（G1 轮 / G2G3 轮分范围） | G 批次执行完成后派审计时 |
| handoffs/交接指令-b-m2-tenant-isolation.md | 切片 2 粘贴式交接指令 + 用户操作清单（前置=G1 签收） | 派发切片 2 时 |
| handoffs/审计指令-b-m2-tenant-isolation.md | 切片 2 审计/复审指令唯一来源 | 切片 2 执行完成后派审计时 |
| specs/b-m3-observability/ | 切片 3 spec 包（F-06 可观测：薄层自研 trace，Langfuse 改判生产参考=C01） | 执行/审计切片 3 前 |
| handoffs/交接指令-b-m3-observability.md | 切片 3 粘贴式交接指令 + 用户操作清单（前置=切片 2+G1–G3+变更单，均已满足） | 派发切片 3 时 |
| handoffs/审计指令-b-m3-observability.md | 切片 3 审计/复审指令唯一来源 | 切片 3 执行完成后派审计时 |
| specs/b-m4-gateway/ | 切片 4 spec 包（F-02 模型网关 Demo mock 口径）；**已签收**（含 C1 定向收口） | 查切片 4 口径时 |
| handoffs/交接指令-b-m4-gateway.md | 切片 4 粘贴式交接指令 + 用户操作清单（前置=B-S3 签收） | 派发切片 4 时 |
| handoffs/审计指令-b-m4-gateway.md | 切片 4 审计/复审指令唯一来源 | 切片 4 执行完成后派审计时 |
| specs/b-m5-knowledge/ | 切片 5 spec 包（F-03 知识管道 + F-05 最小集；**M0 签收后才可派发**——检索槽位按 ADR-004 填入） | 执行/审计切片 5 前 |
| handoffs/交接指令-b-m5-knowledge.md | 切片 5 粘贴式交接指令 + 用户操作清单（前置=B-S4+M0） | 派发切片 5 时 |
| handoffs/审计指令-b-m5-knowledge.md | 切片 5 审计/复审指令唯一来源 | 切片 5 执行完成后派审计时 |
| specs/b-m7-scenepack/ | 切片 7 spec 包（F-13 场景包机制；**前置=B-S5 签收 ✓，建议先于 B-S6 派发**） | 执行/审计切片 7 前 |
| handoffs/交接指令-b-m7-scenepack.md / 审计指令-b-m7-scenepack.md | 切片 7 交接/审计指令 | 派发/审计切片 7 时 |
| specs/b-m6-dialogue/ | 切片 6 spec 包（FR-B03/04 对话真实化；**前置=B-S7 签收**——三段式段2 消费知识层） | 执行/审计切片 6 前 |
| handoffs/交接指令-b-m6-dialogue.md / 审计指令-b-m6-dialogue.md | 切片 6 交接/审计指令 | 派发/审计切片 6 时 |
| specs/m0-experiments/ | M0 实验批次 spec 包（OCR 轨+key 轨，非切片；实验代码在 m0-lab/ 不进 demo 仓库）；**双签收（2026-11-15：主批次+key 轨）** | 派发/审计 M0 实验前 |
| handoffs/交接指令-m0-experiments.md / handoffs/交接指令-m0-keytrack-v1.md | M0 批次/key 轨粘贴式交接指令（历史件，key 使用纪律在文内） | 查 M0 派发口径时 |
| handoffs/审计指令-m0-experiments.md / handoffs/审计指令-m0-keytrack-v1.md | M0 批次/key 轨审计指令（历史件） | 查 M0 审计口径时 |
| specs/m3-batch-bs8s9/ | M3 合并批次 spec 四件（B-S8 办结状态机+B-S9 评测 harness）；**已签收（2026-11-15 深夜，tag m3-exit）** | 查 M3 口径/签收记录时 |
| handoffs/交接指令-m3-batch.md / 审计指令-m3-batch.md + 审计补充-m3-batch-v1.md | M3 批次交接/审计/补充件（历史件） | 查 M3 派发/审计口径时 |
| specs/adr05-lab/ | ADR-05+RAG #15 lab 微批次签收件（SIGNOFF/AUDIT；ADR-005 裁决记录与实验在 m0-lab/reports）；**已签收（2026-11-16）** | 查评测栈裁决/#15 登记口径时 |
| specs/m3-supplement/ | M3 补充任务包 spec 四件（D9 接线+escalation_reason+kappa CI+引用判定）；**已签收（2026-11-16，tag m3-supplement-signoff；SIGNOFF/AUDIT 含 §13 C1 处置+§14 复审/RETURN）** | 查补充包口径/签收记录时 |
| handoffs/交接指令-m3-supplement.md / 审计指令-m3-supplement.md | M3 补充包交接/审计指令（历史件） | 查补充包派发/审计口径时 |
| docs/plan/验收剧本-v0.2.md | 演示顺序 + JD 能力映射（口径只引用不定义；v0.2 影子模式高潮/数据飞轮/TCO，2026-11-15）；v0.1 为历史件 | 排演示/总装时 |
| docs/retention-policy.md | 审计与导出包留存策略（G3 交付物；demo/docs/retention-policy.md 为其镜像，B-S3 增补 trace 条目） | 查留存口径时 |
| handoffs/README.md | handoffs/ 派发件索引（流转中/待用/历史件三区；29 件动态，以该索引为准） | 找派发指令时（优先于翻目录） |
| docs/process/文档审计-2026-11-14.md | 全量一致性审计记录 + 未定项归属表 | 查"某项定了没/谁负责定"时 |
| docs/process/变更单模板.md | 口径/检查变更的流程载体（CHANGE-xx 格式与 stop_conditions） | 发起/执行任何口径变更前 |
| docs/process/CHANGE-INDEX.md | 变更单登记簿（ID/状态/摘要） | 发起/查找变更单时 |
| docs/process/CHANGE-B-M1-C08-v1.md | 切片 1 最小门禁（C08）例外 | 审计切片 1 前 |
| docs/process/CHANGE-DOC-AUDIT-2026-11-14.md | 2026-11-14 审计 P0/P1 修复批次 | 复查本轮修复时 |
| docs/process/CHANGE-PLAN-S2-ADJ-v1.md | 2026-11-15 裁决批次：铁律 1 扩展 .md 交付物 + denied 审计事件 + 总汇 §9 23 条裁决 | 查裁决口径/执行切片 2 与 G 批次前 |
| docs/process/切片审计指令-模板.md | 各切片审计指令的派生母版（派生件才是唯一来源） | 派新切片审计前 |
| docs/eval/标注指南-v0.1.md | G-B100/A60 标注操作手册（协议执行层） | B M3 标注前 |
| docs/plan/阈值基线表-v0.1.md | 全部阈值 provisional/frozen 状态权威登记处 | 引用任何阈值数字前 |
| docs/process/G1-gate用例清单.md | G1 起步用例清单（13 条起步；gate.sh 现行 31 项，史=M3 后 21、M4 后 24、A M2 后 26、A M3 后 27、A M4-1 后 28、A M4-2 后 29、A M5 后 30、总装后 31——计数由 demo/scripts/check_doc_numbers.py 机器对账） | 落地门禁批次 G1 前 |
| docs/product/方向确认书.md / docs/research/竞品对标-2026-11-14.md | 985 统计证据与对标 | 需要市场论据时 |

## 会话卫生（摘要）

新任务=新会话；同一问题纠偏两次不对就重开并写更好的 prompt；长会话先写交接笔记再压缩；子代理只回结论+证据路径。详见 PLAYBOOK §9。