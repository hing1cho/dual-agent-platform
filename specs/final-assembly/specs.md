# Specs — 总装批次（WHEN-THEN）

## S1 一条命令全量验收（scripts/accept_final.py，EXPECTED_CHECKS=6）

- WHEN `python scripts/accept_final.py` 执行
  THEN 串联：①gate 30 全项 rc=0 ②accept 家族逐个 rc=0（skeleton/tenant/observability/gateway/knowledge/scenepack/closure/dashboard/billing/shadow/a4_cpq/a3_qa/factory/a4_2/a5）③run_eval（B）60/60+run_eval_factory 60/60 各连跑 ×2 两次一致④verify_traces OK ⑤seed 重建两次 diff=0 ⑥**自身连跑两次结果一致**（输出 diff=0，时间戳注入）；任一环 FAIL=exit 1+FAIL 行定位。
- WHEN 输出
  THEN footer"一条命令验收：全部 PASS（合成演示数据）"；命令登记进 AGENTS 命令节（开工承诺兑现）。

## S2 合成标注全覆盖扫描

- WHEN check_labels 扫描面扩展
  THEN 清单=全部界面/报告/导出物（B widget/B dashboard/A widget/解释页/ROI 页/POC 页/出厂报表/学习曲线报告/周报导出），逐文件"合成演示数据"在场断言；漏标注=红（反向：故意删一处→红→还原）。

## S3 诚实矩阵核对

- WHEN IMPLEMENTATION_STATUS 逐行核对
  THEN 机器核对（行内文件/计数引用 vs 现状）+人工核对清单（每行边界措辞）入 RETURN；不一致行当场更正（变更单②授权：纯措辞对齐现状，零口径变更）；核对后=零漂移。

## S4 验收剧本彩排+约束解除

- WHEN 彩排执行
  THEN v0.2 幕序列逐幕留档 reports/rehearsal.md（每幕：演示动作/机器证据/合成标注/反向指标成对展示）；**影子高潮幕前置=SEC1 tag 在场**（退款/影子两幕解除）；缺幕/失败=红。
- WHEN 竞品对标刷新
  THEN §3.1 表带源增量（【厂商自报】标注），变更记录入复利笔记或变更单②。

## S5 gate 31 与出口标记

- WHEN gate.sh run 31（accept_final 入列，只增不减）
  THEN G1 清单 31 行+计数行四处同步+check_doc_numbers 真值=31。
- WHEN 全部出口判据绿
  THEN 打 tag `demo-exit`（用户签收原子同轮）+MILESTONES 出口行——**Demo 范围完整出口**。

## S6 通用

- pytest 全量+全家族零回归+grep 三条+judge.py/judge_lite 零 diff+check_deps 零新增+check_network+端口净态；B 侧零改动。
