# SIGNOFF — A M1 切片（FactoryAgent 骨架+行业权限，A 侧首片）

> ⚠️ 合成演示数据 —— 本签收针对 Demo 合成口径交付；判定链路为规则替身（非模型判定）；全部指标为 Demo 口径，不声称生产效果。

- **签字**：用户 2026-11-19（AskUserQuestion 拍板"签字，现在签收"）
- **审计结论**：**PASS——Critical=0 / Important=0 / Minor=0，可提交签字**（specs/a-m1-skeleton/AUDIT.md，独立只读审计 agent 交付物；两起取证 FAIL 均定性环境伪影=沙箱 shim/PYTHONPATH 注入与审计员自身并发撞库，净态复跑取证；9 条偏差/设计裁定逐条全部接受；建议区 3 条不构成发现不阻塞）
- **出口判据（specs.md S1–S5）**：S1 骨架（单服务双域 /factory/api 前缀挂既有 app，不占新端口；health/widget/auth/chat-lite/trace 五域可用；底座 F-01/02/06 白嫖零改动=judge.py 零 diff）✓；S2 行业权限矩阵（knowledge_engineer/approver×8 动作穷举+B 三角色行零 diff 守护+端点级穷举）✓；S3 跨租户 0 泄漏（A↔B 互访全组合 404 逐字节一致+denied 审计+库文件物理分离+域误用反题两向）✓；S4 pack 正式化（platform=factory/schema v1 全槽位/synthetic=1/工厂自持注册表/F-13 控制面哈希不变 8/8）✓；S5 通用（全量 pytest 603 passed+gate 25 ALL PASS ×2+run_eval 60/60 ×2+十一验收 11/11+verify_traces OK 171/58/58+双零 grep 判据+files_over_400=0）✓
- **证据链**：审计独立取证（无沙箱隔离、串行净态复跑）与执行侧取证互证：/tmp/am1_gate_baseline.log+am1_gate_final_{1,2}.log+am1_eval_{1,2}.log+am1_verify.log+am1_skeleton.log+三份红证据；demo/specs/a-m1-skeleton/{RETURN,EXECUTION-NOTES}.md；git 链 8be247a（T00）→1a599b0（T06）11 commits；demo tag `am1-signoff`（本签收原子同轮）
- **批次定位**：A 侧首片签收达成（2026-11-19）——底座 v1.0 消费形态经实代码验证（A M1 起平台 A 全线起算）；**下一步=A M2 知识管道（文本层 P0，FR-A02/03/09）→A M3 问答评测（FR-A04/06）→A M4 CPQ+设备工单+报价小组+ROI（FR-A05/08/12+F-08 计量接入）**；B-S14 L1 多轮派发窗口持续开放（前置=REF1 签收 ✓）；人力项=G-B100 标注+D10 公开数据集选型（EDC 主选待拍板）

## 偏差/说明登记（审计 §7 逐条定性=全部接受）

D-A0-1（design"8→10 动作"计数笔误，按事实集合 8 动作执行）/D-A1（pack 归属工厂自持+域误用错误映射两向不对称，B 零改动优先）/D-A2（chat-lite 零计量=resolved 亦 responded，A M4 接 F-08 收口）/D-A3（judge_lite 独立实现对拍证同构）/D-T01-2（widget 内联 HTML，check_labels 清单不动，A 侧标注由 pytest 承载）/D-T05-1（T05 两拍合并保绿，REF1 D-T01-1 先例）/D-T05-2（真缺陷修复：dashboard:view 授予→看板查 factory_demo.db 缺 billable_events=500，补空表，零计量不变）/D-T06-1（accept_gateway refs 2→3 严格化同步=T02 盘点按被改表维度扫描的补漏）/环境事件（job-workbench 进程占 8000 ×2=0009 族停机问用户，授权处置净态复跑）。
