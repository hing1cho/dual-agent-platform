# rehearsal.md — 验收剧本 v0.2 彩排记录（总装批次 T04）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 彩排=按《验收剧本 v0.2》（docs/plan/验收剧本-v0.2.md，口径只引用不定义）幕序列逐幕走查留档；每幕记录：演示动作/机器证据（命令+今日留档路径）/合成标注/反向指标成对展示。彩排日=2026-11-22（总装执行会话）。
> 净态纪律：本机系统代理在跑（clash），全部取证命令净态 NO_PROXY='*'（SEC1 T11 D9 伪影先例=模型轨测试假红，A M5 D-T03-4 定性）。
> 演示约束解除核对（幕 9.5/幕 2 退款前置）：tag `sec1-signoff` 在场（demo git tag 列表核对 2026-11-22 ✓）=退款/影子切正式两幕自 2026-11-21 起可演示。

## 幕 1 开场定位

- 演示动作：两产品一句话定位+985 统计三张牌+复用普查结论（框架白菜价/自研 26 项=口径层护城河）+反"全托管"定位句。
- 机器证据：方向确认书三张牌在场=Agent 53.4%/工作流 35.4%/平台化 18.0%（grep docs/research/方向确认书.md 命中）；开源复用清单修订记录总账 2/20/26（grep docs/research/开源复用清单.md）；IMPLEMENTATION_STATUS.md 诚实矩阵首部标注行（演示前置第 1 项）。
- 合成标注：IMPLEMENTATION_STATUS.md/README.md 首部"合成演示数据 · 规则替身（非模型判定）"（check_labels PASS 14 目标）。
- 反向指标：本幕无（文档幕）。

## 幕 2 B 主链路（含退款拦截 R11 现场版）

- 演示动作：widget 发"我要退款"→三态判定→resolved 计量；"我要投诉"→escalated 不计量；"我要退这个已拆封的商品"→拦截词命中→escalated 不渲染不计费；看板对账；request_id 全链路回溯。
- 机器证据：`NO_PROXY='*' .venv/bin/python scripts/run_eval.py` → 66/66 全 PASS（/tmp/fa_timing_run_eval.log，含退款执行结果话术+拦截词/否定检测对抗用例=SEC1 T01c 扩容后 expected.json 66 条）；`scripts/accept_skeleton.py` 11/11（/tmp/fa_timing_accept_skeleton.log，看板十三列=审计重算推导）；trace 回溯=verify_traces OK（/tmp/accept_final/verify_pass{1,2}.log，两侧 request_id 集合相等）；退款链路产品面双证=tests/test_chat_refund_wiring.py::test_refund_success_runtime（pytest 966 绿）+run_eval 退款用例——**登记：accept_tenant 检查8 期望未随 SEC1 订单级守卫同步=缺陷 F-1（EXECUTION-NOTES；总装全家族循环首次暴露，修复批处理，不影响本幕产品面证据）**。
- 合成标注：widget.html 双短语（check_labels PASS）。
- 反向指标：escalated/unresolved/denied 恒不计费（run_eval 期望断言族）+误转人工率口径=看板转人工原因分布四类（accept_dashboard）。

## 幕 3 B 增长类（诚实边界幕）

- 演示动作：导购推荐/营销文案生成/A-B 实验=**未做**（诚实矩阵 FR-B11/12/13=未做，P1）；本幕按演示纪律走"桩话术+诚实矩阵对齐"口径演示——不演示功能，演示"不夸大"本身（铁律 8/演示纪律"桩版演示必须口播"）。
- 机器证据：grep IMPLEMENTATION_STATUS.md `FR-B11 导购推荐 | 未做`/`FR-B12 营销内容生成 | 未做`/`FR-B13 A/B 实验 | 未做` 三行在场（2026-11-22 亲测）。
- 合成标注：n/a（无界面）。
- 反向指标：n/a。

## 幕 4 A 知识管道

- 演示动作：上传机加工工艺卡 PDF→解析字段抽取→治理（发布态/效期）→RAG 问答带引用→废止文档零召回。
- 机器证据：`scripts/accept_factory.py` 9 检查全 PASS（/tmp/accept_final/family_accept_factory.py_pass{1,2}.log：解析 210/210+效期双边界+工序级发布态+废止零召回+导入脏数据反题+RBAC 矩阵+跨租户 absence+时钟 grep）。
- 合成标注：A widget=factory.py 内联（check_labels PASS）。
- 反向指标：解析阈值 #18 provisional 如实口播（阈值基线表）。

## 幕 5 A 报价小组（CPQ 叙事升格）

- 演示动作：图纸/询价单→解析员→核算员（L1–L5 逐层试算现场复算误差 0）→合规员→人类审批人签发；"帮我签发"被拦截（M04）+"改费率卡令旧签名失效"；解释链逐层下钻；叙事框架=三家 CPQ Agent 化带源【厂商自报】（§3.1 2026-11-22 新行）+空位=中立/轻量/可重算。
- 机器证据：`scripts/accept_a4_cpq.py` 9 检查全 PASS（/tmp/accept_final/family_accept_a4_cpq.py_pass{1,2}.log：40 报价重算误差 0+快估难档禁轨+签发红线自批 403+签名 bump 失效可复现+解释页逐层下钻+计量对账）；竞品三源=Oracle Quote Advisor Agent/Infor CPQ 2026.10/Salesforce Agentforce（docs/research/竞品对标-2026-11-14.md §3.1 末行+§四 新增段，全部【厂商自报】）。
- 合成标注：解释页 cpq_views.py（check_labels PASS）；报价数字=合成成本真值口径。
- 反向指标：难档禁轨=不给假数（快估 refused）；QuoteFlow 实跑数字全零命中=诚实边界守住（A M4-1 登记）。

## 幕 6 A 设备工单

- 演示动作：故障报修→意图判定→派单/会签→人工专属词优先（E07）；老师傅经验资产化叙事锚。
- 机器证据：`scripts/accept_a4_2.py` 9 检查全 PASS（/tmp/accept_final/family_accept_a4_2.py_pass{1,2}.log：MW- 状态机穷举+双步办结门+回填治理双态+检索处置带引用+零命中拒答转补录 WO- 衔接+team_handover 投影对账+铁律 7 engineer issue 403+ROI 对账）。
- 合成标注：maintenance pack synthetic=1+ROI 页（check_labels PASS）。
- 反向指标：预测性维护=显式排除登记（总汇 §9 #17）；ROI 知识命中率恒挂起不填估计值。

## 幕 7 F-13 扩展点

- 演示动作：当场新增未预置场景包（digital3c，config-only）→跑通→控制面代码哈希前后不变。
- 机器证据：`scripts/accept_scenepack.py` 全 PASS（/tmp/accept_final/family_accept_scenepack.py_pass{1,2}.log：F-13 验收题正向+反向+schema/loader/E6+切包语义）+控制面哈希=check_control_plane PASS（gate_pass 日志用例 10）。
- 合成标注：pack schema synthetic 字段校验（SEC1 加严）。
- 反向指标：错装包=E6 拒载反题。

## 幕 8 私有化断网（Docker 降级口径）

- 演示动作：非容器四件举证（install.sh 四步+离线 wheelhouse+出网白名单+出厂报表）+断网部署叙事+部署手册边界节（Compose=生产参考）。
- 机器证据：`scripts/accept_a5.py` 8 检查全 PASS（/tmp/accept_final/family_accept_a5.py_pass{1,2}.log：install.sh 干跑+--dry-run 零写+wheelhouse --verify diff=0+出厂报表 FIXED_TS 字节全等+出网白名单 check_network 全量+POC RBAC+部署包文档边界+合成标注）；tag `a-m5-signoff` 在场。
- 合成标注：deploy/README+OFFLINE.md+POC view 页（check_labels/accept_a5 ⑧ PASS）。
- 反向指标：wheelhouse 构建期网络一次=变更单④ 诚实豁免（安装态零网络）。

## 幕 9 评测与审计

- 演示动作：一条命令回归→黄金集三态报告→任一输出回溯到检索片段+模型调用。
- 机器证据：gate 31 项 ALL PASS（/tmp/accept_final/gate_pass{1,2}.log 真管线内层留档+T06 外层 gate ×2；内层防递归=31 自身排除）+run_eval_factory 三指标带 n 分母+误拒率反向成对（/tmp/fa_timing_run_eval_factory.log：60/60，#19 provisional 如实标注）；verify_traces OK（回溯对账）。
- 合成标注：评测集 synthetic=1（铁律 9 非模型判定标注全覆盖）。
- 反向指标：误拒率（反向成对展示）+kappa 挂起不填估计值（#8）。

## 幕 9.5 影子模式（v0.2 演示高潮；约束已解除）

- 演示动作：dry-run 影子期报告→反事实统计（若上线多少会话自动解决/误判）→对照正式期→达标才切正式（管理员闸）。
- 机器证据：`scripts/accept_shadow.py` 全 PASS（/tmp/accept_final/family_accept_shadow.py_pass{1,2}.log：台账 total=144 亲算+影子报告端到端回放+零计量零外发+发布闸快照比对+反向红）；**实演数字（accept_shadow 检查3 钉值对账）：n_total=144（g2 66+AI 边缘 78）、自动解决率=52.8%（n=142）、误判率=0.7%（n=136）、recommendation=hold（达标闸如实）**；**约束解除核对=tag `sec1-signoff` 在场（git tag 列表 2026-11-22 ✓）+影子真实切正式=SEC1 落地（mode 真实生效+断言真实库态）**。
- 合成标注：影子响应前缀"影子建议（不对外发送，合成演示数据）"（accept_shadow 断言）。
- 反向指标：影子期零计量（shadow_mode=1）+误判率=反事实统计如实（规则替身口径，非模型判定）。

## 幕 9.6 数据飞轮双现场

- 演示动作：A 飞轮=拒答→补录工单→同题复测绿；B 飞轮=badcase→知识缺口报告→场景包补词→回归绿。
- 机器证据：A=accept_a3_qa 检查⑤ 飞轮端到端（/tmp/accept_final/family_accept_a3_qa.py_pass{1,2}.log：拒答+工单 open→补录发布→retest 绿→机器关闭+retested 审计 1 行）；B=accept_closure/badcase 闭环（family_accept_closure.py_pass{1,2}.log）+`scripts/export_weekly_report.py` 周报导出（reports/ 生成物+脚本内标注，check_labels PASS）。
- 合成标注：周报/补录工单 synthetic=1。
- 反向指标：badcase 闭环判据=三条件纯函数（缺一 ValueError）。

## 幕 10 收尾

- 演示动作：诚实矩阵复核→底座版本化纪律（v1.0 语义化承诺+两侧消费者契约测试）→TCO 对比计算器（合成参数当场声明）→"已验证解决"话术→面试叙事（一套底座两个独立产品）。
- 机器证据：诚实矩阵=T03 逐行核对零漂移（specs/final-assembly/RETURN.md 人工清单+机器核对 67 引用全在场）；底座 v1.4.0（base/__init__.py）+消费者契约=gate 用例 13 PASS（/tmp/fa_timing_pen.log contract 32 passed）；TCO=PRD-B §12 口径引用（参数为合成演示值，当场声明——**TCO 计算器无独立实现，文档级演示=诚实登记，不冒充已实现**）；"已验证解决"=FR-B09 口径引用（24h 未重开+重开回滚机器判据=accept_billing/accept_closure）。
- 合成标注：本记录首部标注行+IMPLEMENTATION_STATUS 复核（check_labels PASS）。
- 反向指标：TCO 参数全部合成演示值声明+Fin $0.99 等【厂商自报】（演示纪律）。

## 彩排结论

- 12 幕（1/2/3/4/5/6/7/8/9/9.5/9.6/10）全部走通：9 幕机器证据=当日真管线留档（/tmp/accept_final/ 全家族 16 脚本×2 pass+gate 双 pass+runner 四跑+verify+seed）；幕 3=未做功能按"诚实矩阵对齐+桩话术纪律"走通（不冒充）；幕 10 TCO=文档级口径演示（不冒充已实现）。
- 演示约束解除核对在场：幕 2 退款/幕 9.5 影子切正式=tag `sec1-signoff` ✓。
- 竞品对标保鲜刷新在场：§3.1 2026-11-22 带源新行+§四 新增段（【厂商自报】全覆盖）。
- 未尽事项（建议区）：cost_report/shadow_report 未入 check_labels TARGETS（S2 清单未枚举，下批变更单候选）；TCO 计算器独立实现=产品化阶段候选。
