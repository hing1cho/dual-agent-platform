# handoffs/ — 派发指令索引

> 一次性派发件的集中地；各文件用法见其头部说明。**历史件只读不改写**；派生母版=`docs/process/切片审计指令-模板.md`（派生件才是唯一来源）。
> 命名规约：`交接指令-X`（派执行）/`审计指令-X`（派审计+复审）/`修复指令-X-vN`（审计发现后定向修复）/`审计补充-X-vN`（审计配套补充口径）。X=切片或批次 ID。
> 状态图例：🔵 待派发 ｜ ⚪ 等前置 ｜ 📝 待起草 ｜ 历史件=所属批次已签收，只读。

## 当前待用（已批准、未派发）

| 文件 | 状态 | 备注 |
|---|---|---|
| 交接指令-frontend-fe1-opt.md / 审计指令-frontend-fe1-opt.md（FE1-OPT=前端回归防线与口径对齐） | 🔄 **流转中**（2026-11-29 派发；用户八条全选，授权=`CHANGE-PLAN-FE1-OPT-v1`） | O1–O8+T00–T08；零后端改动、manifest 预期零 diff、gate 31 不扩；T08 停机交审计，建议 tag `fe1-opt-signoff` |
| 交接指令-b-s14-multiturn.md + 审计指令-b-s14-multiturn.md（B-S14=L1 短期多轮上下文切片） | ✅ 已签收（2026-11-24，tag `b-s14-signoff`；本行随 FE1 T00 订正——索引此前漏更） | 授权链=CHANGE-PLAN-B14-L1-v1（D12=A）；七护栏引用记忆策略 ADR ③；真模型轨验收需 key（钥匙串在位） |

## 历史件（只读）

| 文件 | 所属 | 备注 |
|---|---|---|
| 交接指令-frontend-fe1.md / 审计指令-frontend-fe1.md（FE1=可交互 Web 前端：骨架+双侧控制台+控制面+动线） | FE1 批次（**已签收 2026-11-29，tag `fe1-signoff`**；SIGNOFF=specs/frontend-fe1/SIGNOFF.md） | 授权链=用户 2026-11-28 四项拍板（原生零构建/按侧分目录/控制面+动线进批/完整切片流程）；审计 AUDIT.md PASS（S1–S9 全通过、Critical=0/Important=0/Minor=4+证据链观察 2）；两控制台+动线页，零后端逻辑改动 |
| 交接指令-final-assembly.md / 审计指令-final-assembly.md / 修复指令-f1-accept-tenant-v1.md | 总装批次+F-1 修复批（**已签收 2026-11-24，tag demo-exit=Demo 范围完整出口**） | 执行链 T00–T06+f1-fix1；审计 PASS（Critical=0/Important=0/Minor=4 一行登记）；F-1=全家族循环抓出 accept_tenant 假红→组合断言修复（CHANGE-PLAN-F1-TENANT-v1 用户亲批）；accept_final 6/6 ×2 两次一致+gate 31；彩排 12 幕+约束解除核对在场 |
| 交接指令-a-m5-privatization-poc.md / 审计指令-a-m5-privatization-poc.md | A M5 批次（已签收 2026-11-22，tag a-m5-signoff） | Docker 降级口径成立（零容器交付物亲证）+D-T03-1 教科书动作（停机问→超时≠批准→design 倾向自曝申报→审计 Minor 定性）+出厂报表 FIXED_TS 字节全等+wheelhouse 75 件 --verify；pytest 953 |
| 交接指令-sec1-safety-hardening.md / 审计指令-sec1-safety-hardening.md / 修复指令-sec1-important1-v1+v2 | SEC1 批次（已签收 2026-11-21，tag sec1-signoff） | 审计轨迹=FAIL[Important-1]→i1-fix1 停机申报 chat.py 同类越限→扩范围批准→i1-fix2→复审 PASS；探针 22/22 转绿+检查面净增 186+judge.py 零 diff；**演示约束解除**（退款/影子两幕解锁） |
| 交接指令-a-m4-2-ops-team-roi.md / 审计指令-a-m4-2-ops-team-roi.md | A M4-2 批次（已签收 2026-11-21，tag a-m4-2-signoff） | 审计轨迹=首轮 Critical-1 假绿灯→c1-fix1 定向修复→复审 PASS；双轨 model 轨真实调用+核算员恒 rule=F-05 结构断言；#20/#21 provisional |
| 交接指令-a-m4-1-cpq.md / 审计指令-a-m4-1-cpq.md | A M4-1 批次（已签收 2026-11-20，tag a-m4-1-signoff） | 审计 PASS（Critical=0/Important=0，Minor 2 条=工作区回写义务签收批兑现）；方案 B 双事件计量+五层成本误差 0（40 报价对拍）+base v1.2.0+gate 28；verify_traces 取证序列伪影定性范本（建议区 1=模板已加紧邻注记） |
| 交接指令-a-m3-qa-eval.md / 审计指令-a-m3-qa-eval.md | A M3 切片（已签收 2026-11-20，tag a-m3-signoff） | 审计 PASS（Critical=0/Important=0，Minor-1 挂起分支措辞一行登记=用户拍板"只登记不修"）；飞轮机器判据+gate 27+三指标 #19 provisional；A M1 先例一次性派发件只读化（861861c） |
| 交接指令-m4f1-batch.md / 审计指令-m4f1-batch.md | M4F1=M4 签收后首批（已签收 2026-11-18 晨，tag m4f1-signoff） | 审计两轮：Important=2（影子过时注记/阈值表游离行）修复后复审可签字；D1=A 真模型 78 条兑现 |
| 交接指令-refactor1-batch.md / 审计指令-refactor1-batch.md | REF1 重构批次（已签收 2026-11-19，tag ref1-signoff） | 审计 PASS 证据链完整（五件手术+7 偏差如实）；手抄转录漂移被逐字 diff 审计程序抓出=机器守恒审计范本 |
| 交接指令-a-m2-knowledge.md / 审计指令-a-m2-knowledge.md | A M2 切片（已签收 2026-11-19，tag am2-signoff） | 审计 PASS（Critical=0/Important=0，三 Minor：M-1 补登变更单第 5 项/M-2 spec 括注修正/M-3 时间戳 flaky 留后续）；A 侧内容首片=底座 v1.1 升级（第二消费者）；执行侧八条自省入总汇 §8 |
| 交接指令-a-m1-skeleton.md / 审计指令-a-m1-skeleton.md | A M1 切片（已签收 2026-11-19，tag am1-signoff） | 审计 PASS（Critical=0/Important=0/Minor=0）；A 侧首片=底座 v1.0 消费形态实代码验证；D-T05-2 真缺陷（看板缺表）审计前抓出修复 |

## 历史件（只读）

| 文件 | 所属 | 备注 |
|---|---|---|
| 交接指令-b-m1-skeleton.md / 审计指令-b-m1-skeleton.md | 切片 1（已签收，tag m1-exit） | — |
| 修复指令-b-m1-skeleton-v1.json + FIX-RETURN-b-m1-skeleton-v1.md | 切片 1 修复 | json 为孤例格式，历史件不改写 |
| 交接指令-b-m2-tenant-isolation.md / 审计指令-b-m2-tenant-isolation.md | 切片 2（已签收） | — |
| 交接指令-gates-g1-g3.md / 审计指令-gates-g1-g3.md | G 批次（已签收） | G1 轮 + G2/G3 第二轮提示 |
| 交接指令-b-m3-observability.md / 审计指令-b-m3-observability.md | 切片 3（已签收） | — |
| 交接指令-b-m4-gateway.md / 审计指令-b-m4-gateway.md | 切片 4（已签收 2026-11-15） | 含三轮审计+定向收口全程 |
| 修复指令-b-m4-gateway-v1.md / v2.md / **v3定向收口.md** | 切片 4 修复 | v3=用户授权定向收口（CHANGE-FIX-C1-CLOSE-v1），C1 根治范本 |
| 交接指令-m0-experiments.md / 审计指令-m0-experiments.md + 审计补充-m0-experiments-v1.md | M0 批次（已签收 2026-11-15） | 补充件=并发事故与偏差登记范本 |
| 交接指令-m0-keytrack-v1.md / 审计指令-m0-keytrack-v1.md | M0 key 轨（已签收 2026-11-15） | 阈值 #6/#14 登记 |
| 交接指令-b-m5-knowledge.md / 审计指令-b-m5-knowledge.md + 审计补充-b-m5-knowledge-v1.md | 切片 5（已签收 2026-11-15） | 首次派发中止后重派成功（0009 教训闭环） |
| 交接指令-b-m6-dialogue.md / 审计指令-b-m6-dialogue.md | 切片 6（已签收 2026-11-15） | 含 Critical-1 口径裁定+复审终局 |
| 交接指令-b-m7-scenepack.md / 审计指令-b-m7-scenepack.md | 切片 7（已签收 2026-11-15） | 三项全零一次过审 |
| 交接指令-m3-batch.md / 审计指令-m3-batch.md + 审计补充-m3-batch-v1.md | M3 批次（已签收 2026-11-15 深夜，tag `m3-exit`） | 审计 Critical=0/Important=0/Minor=1；补充件=契约 §6 新登记核对/D9 定性/防蔓延清单范本 |
| 交接指令-m3-supplement.md / 审计指令-m3-supplement.md | M3 补充任务包（已签收 2026-11-16，tag `m3-supplement-signoff`） | 审计两轮：C1（授权计数越权）经用户书面批准补正闭环（AUDIT §13/§14）——E8 数量边界扩围须用户亲批范本 |
| 交接指令-adr05-lab.md / 审计指令-adr05-lab.md | ADR-05+RAG #15 lab 微批次（已签收 2026-11-16，specs/adr05-lab/SIGNOFF.md） | ADR-005 纯自研胜出已冻结+#15 provisional 登记；无 demo 改动不打 tag |
| 交接指令-m4-batch.md / 审计指令-m4-batch.md | M4 合并批次（已签收 2026-11-18 深夜，tag `m4-exit`） | 审计 Critical=0/Important=0/Minor=0；底座 v1.0 冻结+影子/计费/看板全落；D-env 与沙箱伪影如实披露范本 |
