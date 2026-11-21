# 交接指令 — A M5 批次（私有化+POC，Docker 降级口径）

> 前置：**SEC1 签收 ✓**（派发基线 tag 以其 SIGNOFF 为准）+本 spec 用户批准+CHANGE-PLAN-A5-PRIV-v1 批准。开新会话粘贴；审计用 审计指令-a-m5-privatization-poc.md。

## 派发参数

- 模型/key：零；端口：8000；依赖：**零新增**；**wheelhouse 构建需网络一次**（执行期诚实登记，变更单④）。
- 前置核验：SEC1 签收 tag 在、git 干净、端口净态——任一不满足=停止条件⑤。

## 执行指令（整段粘贴）

```text
你是本项目的执行 agent（A M5 批次：私有化+POC，Docker 降级口径）。项目根目录：/Users/zuxing-mac/Desktop/平台方向论证-2026-11-14。产品仓库=demo/（排他窗口归本会话）。

【必读（按序）】
1. 论证目录/AGENTS.md（铁律/当前阶段）
2. PLAYBOOK.md、CONSTRAINTS.md
3. docs/plan/横切技术契约-v0.1.md（§1 ID/§3 时钟/§6 形状守恒含第 9-12 例/§10 依赖纪律）
4. docs/process/CHANGE-PLAN-A5-PRIV-v1.md（变更单①-④：F-12 降级口径/第 13 例 poc_installed/gate 30/wheelhouse 豁免）
5. specs/a-m5-privatization-poc/ 四件
6. demo/：base/packs/loader.py、data/synthetic/seed.py、scripts/check_network.py+_accept_lib.py、apps/factory/cpq_views.py（HTML 先例）、base/security/（mask 先例）
7. demo/docs/solutions/ 全部 14 篇

【任务】执行 specs/a-m5-privatization-poc/tasks.md 的 T00–T06。

【关键边界】
- **Docker 降级口径**：零容器交付物；install.sh 非容器四步（venv/离线安装/seed/服务说明）；Compose=生产参考（deploy/README 边界节+诚实矩阵）；任何容器化"顺手"实现=停止条件③。
- **wheelhouse**：构建需网络一次（诚实登记）；两次 diff=0；wheelhouse/ 入 .gitignore（构建脚本入 git）。
- **POC checklist 四判据**=机器判据（FR-A11 开箱可演示）；④ CPQ 冒烟形态歧义=停机问计划会话（不许自行选择写库方案）。
- **零 base 变更零新依赖**；poc_installed 审计 1 行=变更单②第 13 例形状。
- 出厂报表 FIXED_TS 两次 diff=0；导出物合成标注（铁律 1）。
- 计数行四处同步 checklist 化（CONSTRAINTS/G1/README/AGENTS）。

【完成的定义】T06 出口：accept_a5 8/8 ×2+gate 30 ×2+全家族回归零回归+install 干跑留档+wheelhouse diff=0+开箱 checklist 全绿+出厂报表核对+RETURN（Docker 降级偏差登记）+**停止，交审计**。

【停止条件】①spec 歧义 ②修后仍 FAIL ③清单外依赖/容器化越界 ④checklist 形态歧义 ⑤B 侧被影响 ⑥前置不满足。
```

## 用户操作清单

1. 过目批准 spec 四件+CHANGE-PLAN-A5-PRIV-v1
2. **SEC1 完成签收后**开新执行会话粘贴本指令
3. RETURN → 派审计（审计指令-a-m5-privatization-poc.md）→ 签收
