# CHANGE-PLAN-F1-TENANT-v1 — 总装缺陷 F-1 修复授权（accept_tenant 检查8 断言域组合改写）

> 状态：**approved**（2026-11-23 用户组合方向亲批——AskUserQuestion 两拍板：①修复方向=组合「SO-1-002 成功链路 + SO-1-001 守卫拒绝反题」②目标一路到 demo-exit；执行由用户另开会话粘贴 handoffs/修复指令-f1-accept-tenant-v1.md 派发）。

## 1. 缺陷登记（来源=demo specs/final-assembly/EXECUTION-NOTES.md §5，T03 commit 7115e9b 登记，停止条件②）

- **F-1**：`scripts/accept_tenant.py` 检查8 断言「SO-1-001 退款成功路径 4 行审计」失败。
- **根因=脚本自相矛盾**：检查6 已用 svc 账号对 SO-1-001 执行退款（billable=True=已 executed），SEC1 订单级唯一退款守卫（`base/orders/refund_executor.py` ④b：同订单已有 executed 退款行 → duplicate 零新写）使检查8 的同单二次退款必被拒 → 旧 4 行链路断言过期。
- **对照证据**：`tests/test_chat_refund_wiring.py::test_refund_success_runtime`（净态单退款）全绿=产品退款路径无缺陷；分类=Important（验收脚本假红，非产品缺陷）。
- **暴露方式**：该脚本不在 gate 31 项内（自 SEC1 起静默漂移），总装 accept_final 全家族循环首次覆盖=总装设计目标兑现。

## 2. 授权范围（唯一修复面，超出即停机）

1. **检查8 断言域组合改写**（`demo/scripts/accept_tenant.py` 检查8 一处，check 文本同步）：
   - **①反题（新行为验证）**：agent1 对 SO-1-001（检查6 已 executed）二次退款 → 断言 st=200 / `status=="escalated"` / `billable is False` / 该 request 审计步序恰 `["received","judged","responded"]`（零 refund、零 metered 行）/ answer 含「已登记」/ denied_delta=0；
   - **②成功链路换单（原覆盖保留）**：agent1 对 SO-1-002（种子在场：已签收，8500 分 ≤ REFUND_AUTO_LIMIT_CENTS=10000）退款 → 断言 st=200 / `status=="resolved"` / `billable is True` / 步序恰 `["received","judged","refund","metered"]` 4 行 / denied_delta=0；
   - **EXPECTED_CHECKS=8 不变**：反题并入检查8 断言组，不新增检查号=gate 计数/文档计数零 ripple（只增断言不增检查）。
2. **红线**：零产品代码改动（apps/ base/ 零触碰）；检查1–7 零触碰；零既有断言删除（检查8 旧断言由本单授权改写为组合断言，成功链路覆盖经换单保留）；`accept_tenant.py` 不在 protected 受保护模式内（check_protected.py 覆盖模式核对），protected 基线零重算。
3. **建议区登记（不修）**：`accept_tenant.py:197` `except subprocess.TimeoutExpired` 引用未 import 的 `subprocess`（潜伏 NameError，仅 terminate 超时分支触达）——修复批范围外，RETURN 建议区登记，后续批次走变更单候选。
4. **demo 工作区回写义务**：修复批随批更新 demo/specs/final-assembly/EXECUTION-NOTES.md（F-1 段补修复结果）；工作区权威源（本文件+handoffs README+AGENTS 在办）由计划会话随签收批对齐。

## 3. stop_conditions

①组合断言改后 accept_tenant 仍红且非环境伪影（净态复跑排除）→ 停机交用户；②修复中发现新功能缺陷 → 登记+停机（不许顺手修）；③T06 续跑中 accept_final 检查⑥两跑不一致且非已登记时间戳/易变字段因素 → 停机；④前置不满足（tag 不在场/端口占用/git 不净）→ 停机。

## 4. 消费与验证链

- 派发件=`handoffs/修复指令-f1-accept-tenant-v1.md`（唯一来源）；修复后 T06 续跑=`specs/final-assembly/tasks.md`（授权链=CHANGE-PLAN-FINAL-v1 ①③）。
- 验证：accept_tenant ×2 全绿+pytest 全量零回归（基线 966 passed）+gate 31 ×2+accept_final 6/6 ×2 两次一致。
- 出口：审计（审计指令-final-assembly.md）复审 PASS+用户签收=**tag `demo-exit`**。
