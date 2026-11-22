# Proposal — 总装批次（一条命令验收+合成标注扫描+诚实矩阵核对+剧本彩排）

> 日期：2026-11-21 ｜ 状态：**待批准**；派发前置=A M5 签收 ✓ 后+本 spec 批准+CHANGE-PLAN-FINAL-v1 批准
> 授权链：路线图"总装"行（搭建计划 §3：一条命令全量验收+合成标注全覆盖扫描+诚实矩阵核对+验收剧本彩排）+AGENTS 命令节"开工后补充：一条命令验收"承诺兑现+PLAYBOOK §7 竞品保鲜节律+SEC1 演示约束解除核对。

## 范围内

1. **一条命令全量验收** `scripts/accept_final.py`（EXPECTED_CHECKS=6）：串联①gate 30 全项②accept 家族逐个 rc=0③run_eval（B）60/60+run_eval_factory 60/60 各 ×2 两次一致④verify_traces OK⑤seed 一致性（重建两次 diff=0）⑥**两次全量连跑结果一致**（确定性总验证）；gate 30→31（变更单①）。
2. **合成标注全覆盖扫描**：check_labels 扫描面扩展至全部界面/报告/导出物清单（A widget/B widget/B dashboard/解释页/ROI 页/POC 页/出厂报表/学习曲线/周报），逐文件"合成演示数据"在场断言（只增不减）。
3. **诚实矩阵核对**：IMPLEMENTATION_STATUS 逐行现状核对（机器可核对=计数/文件存在/测试通过映射；人工核对清单=边界措辞逐行），结果入 RETURN；不一致行=当场更正（文档批授权随变更单②）。
4. **验收剧本彩排**：验收剧本 v0.2 幕序列逐幕走查留档 `reports/rehearsal.md`（替身声明→反向指标成对→数据飞轮 A[B 补录]→飞轮 B[CPQ 回流失效]→影子高潮[**SEC1 签收后可用**]→TCO→私有化 POC 开箱）+**演示约束解除核对**（SEC1 tag 在场=退款/影子两幕解锁）。
5. **竞品对标保鲜末次刷新**（PLAYBOOK §7：里程碑出口节律，带源检索 10 分钟增量）。
6. **Demo 出口标记**：tag `demo-exit`+MILESTONES 出口行+AGENTS 命令节补"一条命令验收"（开工承诺兑现）。

## 范围外

- 任何功能新增/修复（发现缺陷→登记修复批，不在总装修——**总装只验不修**，缺陷走停止条件②）
- B-S13/B-S14/v1.1（Demo 后扩展）；生产化（产品化阶段）
- 演示材料美化（叙事文档另批）

## 决策点

1. gate 30→31（accept_final 入列）——随变更单①。
2. **总装只验不修原则**（发现缺陷=登记修复批不阻塞 Demo 出口标记？——**不**：Critical/Important 必修后才能打 demo-exit tag；Minor 登记可带签）——确认此纪律。

## 断言影响面

- gate 31 → 计数行四处同步+check_doc_numbers 真值=31；accept_final 新脚本 manifest/protected；check_labels 扩展=新断言（只增）；诚实矩阵更正行=文档批（变更单②）。

## 出口判据

1. accept_final 6/6 ×2 两次一致；gate 31 ALL PASS ×2；全家族零回归。
2. 标注扫描全 PASS；诚实矩阵核对零漂移（或更正后零漂移）。
3. 彩排记录 12 幕全走通+演示约束解除核对在场；竞品对标刷新带源。
4. tag `demo-exit`+MILESTONES/AGENTS 命令节兑现+**停止交审计**→签收=**Demo 范围完整出口**。
