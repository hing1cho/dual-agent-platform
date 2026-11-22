# 交接指令 — 总装批次（一条命令验收+彩排+Demo 出口）

> 前置：A M5 签收 ✓+SEC1 签收 ✓（影子幕解锁）+本 spec 用户批准+CHANGE-PLAN-FINAL-v1 批准。开新会话粘贴；审计用 审计指令-final-assembly.md。**总装只验不修**。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（总装批次：一条命令验收+合成标注扫描+诚实矩阵核对+剧本彩排）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律/当前阶段/命令节开工承诺）
2. PLAYBOOK.md（§7 保鲜节律）、CONSTRAINTS.md
3. docs/plan/验收剧本-v0.2.md（彩排幕序列——口径只引用）
4. specs/final-assembly/ 四件+docs/process/CHANGE-PLAN-FINAL-v1.md（变更单①gate 31/②矩阵更正授权）
5. demo/scripts/_accept_lib.py+check_labels.py+ IMPLEMENTATION_STATUS.md（核对对象）
6. demo/docs/solutions/ 全部 14 篇

【任务】执行 specs/final-assembly/tasks.md 的 T00–T06。

【关键边界】
- **总装只验不修**：发现任何功能缺陷=登记停止条件②（Critical/Important 修复后才能打 demo-exit；Minor 可带签）；不许在总装内顺手修功能。
- accept_final 两次连跑结果一致=确定性总验证（时间戳注入 normalize）；runner 后紧邻 verify_traces。
- 标注扫描只增不减（反向红亲测）；诚实矩阵更正=纯措辞对齐现状（变更单②，零口径变更）。
- 影子高潮幕前置=SEC1 tag 在场核对（解除登记）。
- 竞品刷新带源+【厂商自报】标注（铁律 8）。
- gate 31 计数行四处同步 checklist 化。

【完成的定义】T06 出口：accept_final 6/6 ×2 两次一致+gate 31 ×2+全家族零回归+标注扫描全 PASS+诚实矩阵零漂移+彩排 12 幕全走通+约束解除核对+命令节兑现+RETURN+**停止，交审计**（复审 PASS 后用户签收=tag `demo-exit` 原子同轮=Demo 范围完整出口）。

【停止条件】①spec 歧义 ②发现功能缺陷（登记不修）③修后仍 FAIL ④清单外依赖 ⑤前置不满足 ⑥彩排缺幕/失败且非环境伪影。
```

## 用户操作清单

1. 过目批准 spec 四件+CHANGE-PLAN-FINAL-v1
2. A M5+SEC1 均签收后开新执行会话粘贴本指令
3. RETURN → 派审计 → 复审 PASS → 签收（**tag demo-exit=Demo 范围完整出口**）
