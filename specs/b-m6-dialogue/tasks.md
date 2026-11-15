# Tasks — B M2 切片 6（初级工程师标准）

> TDD：T02/T03/T04。前置=B-S5 ✓ + B-S7 ✓（段1/段2 消费知识层）+ key 轨 T08 ✓（真端点通道验证）。C2 报告字面量纪律沿用。

## T00 文档同步与基线
覆盖 docs/ + specs/b-m6-dialogue/ 四件 + handoffs 一对；AGENTS 阶段段替换；gate **19 项**基线 PASS；commit `T00`。

## T01 合成订单服务
1. **先写** `tests/test_orders_service.py`（verify_order/verify_product 正常/不存在 None/租户隔离）→红；写 `base/orders/service.py` →绿。
2. commit `T01a/b`。

## T02 路由器（TDD）
1. **先写** `tests/test_dialogue_router.py`（三段映射/低置信兜底/离线规则路由冻结/model mode 经 mock 网关/降级链复用）→红；写 `base/dialogue/router.py`（design §1）→绿。
2. commit `T02a/b`。

## T03 安全层前置与 main.py 重构
1. **先写** `tests/test_dialogue_safety.py`（安全层先于路由、block 文本 model 模式拦截不调模型、审计 3 行不变式+judged span segment 加字段）→红；重构 main.py 判定路径（design §4）→绿；既有全部测试/验收零回归取证。
2. commit `T03a/b`。

## T04 数字核验接入（TDD）
1. **先写** `tests/test_output_validation.py` 扩展（sources_extra=核验服务集）+ `tests/test_dialogue_safety.py` 补 RAG 数字篡改→降级用例 →红；扩展 validate.py+main.py finalize_answer →绿。
2. commit `T04a/b`。

## T05 路由评测（阈值 #9）
1. 路由评测跑 data/eval 60 条（mode=model 与 rule 对照并报）→ 实测值入 RETURN（≥90% 判据）。
2. commit `T05: 路由评测`。

## T06 accept_dialogue.py
design §7 八项；EXPECTED_CHECKS=8；连跑两次一致。commit `T06`。

## T07 既有回归 + 诚实矩阵
1. 全量 pytest + 五验收 + run_eval ×2 全绿。commit `T07a`。
2. IMPLEMENTATION_STATUS：FR-B03/04 行"已实现（Demo 口径）"+design §8 边界（生产抽检=设计目标未经验证）。commit `T07b`。

## T08 门禁基线更新（授权任务）
gate.sh 用例 20=accept_dialogue；check_network 按 0007 判定式登记；manifest/protected 重算；**B-S7 SIGNOFF 建议区 A 落点：将 `apps/service/packs/retail_aftersales.json`（seed 行业内容）移出 `scripts/control_plane_manifest.txt`（对齐 solutions/0001"控制面不读行业内容"；移出后 check_control_plane 语义核验+F-13 验收题复跑取证）**；gate **20 项 ALL PASS** ×2。commit `T08`。

## T09 收尾与返回
RETURN.md + 终态回归 ×2；commit；**停止，交回**。
