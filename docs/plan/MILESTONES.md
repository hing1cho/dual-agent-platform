# MILESTONES — 里程碑史（追加式登记，进度唯一来源=AGENTS「当前阶段」）

> 外部审计 AUD-04 处置（CHANGE-PLAN-REVIEW-2026-11-18-v1）：权威进度源瘦身，里程碑历史迁此。每条一行、只追加不改写。

- 2026-11-14：项目开工；spike-m0 计划验证；搭建计划 v0.2 确认。
- 2026-11-15：🎉 B M1 出口（切片 1/2、G1–G3、切片 3 trace、切片 4 网关；tag m1-exit）；🎉 M0 完全闭环（主批次+key 轨双签收；ADR-003 人工补录/ADR-004 FTS5+jieba；#2/#6/#10/#11/#12/#14 provisional 登记）；🎉 M2 出口（B-S5 知识管道+B-S7 场景包+B-S6 对话真实化；tag m2-exit）；🎉 M3 批次出口（B-S8 办结状态机+B-S9 评测 harness；tag m3-exit）。
- 2026-11-16：🎉 M3 补充任务包签收（D9 退款接线+escalation_reason+kappa CI+引用判定；审计两轮 C1 经用户批准补正；tag m3-supplement-signoff）；🎉 ADR-05+RAG #15 lab 微批次签收（ADR-005 纯自研已冻结+#15 真端点 provisional）；外部审计合并版评审（18 条定级+D1–D12 拍板=CHANGE-PLAN-REVIEW-2026-11-18-v1）。
- 2026-11-17：M4 合并批次 spec 起草（specs/m4-batch/ 四件）+D1–D4 拍板（aaaa→全 A，D2=A 增可替换时钟）。
- 2026-11-18：M4 批次执行中（子代理排他）；外部审计 D1–D12 拍板落地（本文件建立）。
- 2026-11-18（深夜）：🎉 **M4 出口达成**（B-S10 计费+B-S11 看板+B-S12 影子+底座 v1.0 冻结；审计 Critical=0/Important=0/Minor=0；tag m4-exit；spec=specs/m4-batch/ 四件+SIGNOFF；执行=主会话子代理 27 commits）。
- 2026-11-18（晨）：🎉 M4F1 签收（M4 签收后首批：对账用例 gate 25+学习曲线 curve-v1+代理指标 #17+影子燃料真模型化 78 条=SIMLIB 138，D1=A 兑现；审计两轮 Important=2 修复后复审可签字；tag m4f1-signoff）。
- 2026-11-19：🎉 REF1 重构批次签收（labels 真值回流 J1 20/20+badcase 靶子+main.py 1252→66 行+消环+accept_lib 11/11；审计 PASS；tag ref1-signoff）。
- 2026-11-20：🎉 A M3 切片签收（A 侧第二条链路：RAG 问答 FR-A04+评测 FR-A06——检索接 chat/judge_lite 零 diff/拒答→补录工单 retest 机器判据=数据飞轮升机器判据/A-EVAL60+run_eval_factory 三指标（引用正确率 100% n=30/拒答率 100% n=30/误拒率 0%，#19 provisional）+黄金集 G-A60 schema+挂起机制+公开集 CWRU 零网络转录（C-MAPSS 范围外如实登记）+gate 26→27（CHANGE-PLAN-A3-EVAL-v1）；审计 PASS Critical=0/Important=0，Minor-1 只登记；tag a-m3-signoff；spec=specs/a-m3-qa-eval/ 四件+SIGNOFF）。
- 2026-11-20：🎉 A M4-1 批次签收（A-S4 CPQ 全出口：五层成本引擎 Decimal/误差 0[40 报价双实现对拍]+快估难档禁轨+审批分离自批 403+sha256 签名失效可复现[回流 actual_minutes→publish v1.1→rate_card_superseded]+解释页逐层下钻+quote_outcome 回流+**D-A2 计量解除=方案 B 双事件**[chat resolved→metered(resolution)+签发→metered(quote_issued)，对账独立 SQL 复算误差 0]+base v1.1.0→v1.2.0 加法演进[RBAC quote:write/quote:approve+meter 白名单+两侧契约测试]+契约 §6 第 11 例 cpq_event+gate 27→28[accept_a4_cpq 9 检查]；审计 PASS Critical=0/Important=0，Minor 2 条=工作区回写义务本签收批兑现；tag a-m4-1-signoff；spec=specs/a-m4-1-cpq/ 四件+SIGNOFF）。
- 2026-11-21：🎉 A M4-2 批次签收（A-S5/S6/S7 全出口：设备工单 MW- 状态机穷举+双步办结门+回填治理飞轮双态/报价小组 FR-A18 四站确定性编排+**双轨**[rule 主轨+model 轨解析员合规员经 gateway 真实调用，核算员恒 rule=F-05 结构断言 getsource/铁律 7=engineer 调 issue 403]+team_handover 投影对账+ROI 四指标全重算对账误差 0+知识命中率恒挂起+base v1.3.0 加法演进+契约 §6 第 12 例 team_handover+gate 28→29；**审计轨迹=首轮 Critical-1 假绿灯[accept 空跑缺入口+import]→定向修复 c1-fix1 严格两处+11 行零逻辑改动→复审 PASS**；Minor-1 只登记；#20/#21 provisional[真端点 401=挂起登记]；tag a-m4-2-signoff；spec=specs/a-m4-2-ops-team-roi/ 四件+SIGNOFF+AUDIT/AUDIT-fix1）。
- 2026-11-21：🎉 SEC1 安全整固批签收（外部审计两轮 30 条全部闭环：退款链路安全化[refund_guard 否定检测+订单号解析口径=用户拍板+订单级唯一守卫]/服务账号禁签发[base v1.4.0 硬拒三动作]/影子真实切正式/回滚 after_sales 归因[修 M3 口径失真]/域守卫双向 404/pack schema 加严/PII 脱敏/健壮性组/CI 修——**探针 22/22 转绿+检查面净增 186 断言+judge.py 零 diff 全程**；审计轨迹=FAIL[Important-1]→i1-fix1 停机申报 chat.py 同类越限→扩范围批准→i1-fix2→复审 PASS；**演示约束解除=退款/影子两幕解锁**；tag sec1-signoff；spec=specs/sec1-safety-hardening/ 四件+SIGNOFF+AUDIT/AUDIT-fix1）。
