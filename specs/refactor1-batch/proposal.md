# Proposal — REF1 批次（冻结后一次重构）：真值回流 labels + badcase 靶子 + main.py 拆分 + 消环 + accept_lib

> 日期：2026-11-18 ｜ 状态：spec 起草完成；**派发前置=M4F1 签收 ✓ 后启动**（排期=CHANGE-PLAN-REVIEW-2026-11-18-v1 §4"冻结后一次重构批次"，用户 2026-11-18"按推荐"批准）
> 授权链：CHANGE-PLAN-REVIEW-2026-11-18-v1（D5=A labels 表/外部 P2 五件合并/§七"全部需变更单"——本单即该变更单载体，E8 相关改动授权=本 spec tasks 逐任务行）。

## 为什么五件合并成一次手术

外部审计 §七 P2 原文："合并成一次改造避免两遍手术"——labels 回写要动 reopen/approve 端点、靶子要动 badcases 表、拆分要动 main.py、消环要动 gateway、accept_lib 要动 11 个受保护脚本：五者共享同一排他窗口与全量回归成本，且都受"底座 v1.0 冻结闸门之前一律不动"约束（约束已于 m4-exit 解除）。

## 范围（五件）

1. **真值回流 labels 表**（D5=A/AUD-10，J1）：新表 `labels(id, request_id, source ∈ {reopen,approve,escalation_closed,抽检}, label, labeler, created_at, synthetic DEFAULT 1)`；reopen 端点增可选 body 字段 `reopen_reason`（假办结原因）→ 自动写 labels(source=reopen)；approve 争议处置增可选 `resolution` → labels(source=approve)；新端点 POST /api/labels 直录（抽检/escalation_closed，RBAC 新 action `labels:write`=admin+agent）；**escalated∪reopened∪disputed 三类真值从此落库**（J1 成立）。
2. **badcase 靶子指针**（AUD-11，J2）：badcases 增列 `fix_target_kind ∈ {pack_slot,kb_doc,threshold_row,control_plane,none_yet}`/`fix_target_ref`/`status ∈ {open,fixed,wont_fix}`/`pack_version_before`/`pack_version_after`（只增列幂等迁移）；**闭环判据**：open→fixed 必须同时满足①改动 fix_target_ref 指向物②run_eval 该 case 红转绿③pack_slot 类 pack_version_before≠after；缺一 → badcase.transition 拒绝（ValueError），验收用例覆盖三缺一情形。
3. **main.py 拆分**（AUD-07）：路由按域拆 `apps/service/routers/{auth,chat,workflow,observability,billing,shadow,knowledge,dashboard}.py`；chat 判定链切纯函数段（chat() ≤60 行、全文件 ≤400 行、单函数复杂度 ≤15）；**判定语义/审计形状/trace 投影/契约 §6 形状逐位不变**（全量 pytest+gate 25+run_eval 60/60+验收剧本行为零回归）。
4. **消 base→apps 环**（AUD-08）：judge 依赖注入——gateway.reply/model_generate/stand_in_reply 增 `judge_fn` 参数（缺省 None=装配层必传），装配层传入；base/gateway 零 apps import；**F-13"底座可复用"成立**。
5. **抽 accept_lib**（AUD-09）：`scripts/_accept_lib.py`（净态清理/JSON 打印/EXPECTED_CHECKS 自断言/登录/audit_rows 样板）+**迁移全部 11 个 accept 脚本**；**只提取不删不减任何断言**（铁律 6）；逐脚本迁移后全量回归。

## 范围外

L-2 上浮通道实现（v1.1）；OTLP 语义化/红队/混合判定（v1.1 候选）；B-S14 L1（独立切片，变更单另立）；CSAT 采集（D4=A 已闭）；阈值数值冻结（待对照数据）。

## 决策点

无新增（D5/D4 已拍；拆分/消环/lib 的处置=外部审计建议+计划会话承接，用户"按推荐"已覆盖）。

## 断言影响面盘点（0013 课二，预盘）

- **main.py 拆分**：protected_baseline/manifest 文件集变化（main.py 哈希+routers/ 新文件登记——**F-13 控制面哈希变化=本单授权声明，非"新增场景"触发**）；grep 预盘：`from apps.service.main import`（test_* 引用 main 模块属性者）+`main_mod\.` 引用族（test_trace_api/test_chat_refund_wiring/test_middleware 等）→ 拆分后 import 路径更新（严格化/等价迁移，无放宽）；accept_skeleton/pen_test 断言零改动（行为不变佐证）。
- **消环**：test_gateway/test_gateway model 模式调用签名更新（judge_fn 传参）；契约测试零改动。
- **labels**：test_rbac 第 8 动作（labels:write）矩阵扩展；新 test_labels/test_badcase_refactor 族；**badcases 枚举集合断言不动**（AUD-18 教训：只加列不改枚举）。
- **accept_lib**：11 个 accept 脚本+protected 全量重算；逐脚本迁移后独立 rc=0 取证。
- run_eval 主口径 60 条零改动；影子/计费/看板行为零改动。
