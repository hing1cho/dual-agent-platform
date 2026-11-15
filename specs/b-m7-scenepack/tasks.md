# Tasks — B M2 切片 7（初级工程师标准）

> TDD 任务：T02/T03/T04。停止条件沿用全局（前置=B-S5 签收 ✓，见交接指令）。**报告叙事禁写占位串字面量（C2）。**
> 路径：仓库=demo；命令从仓库根执行。

## T00 文档同步与基线
1. 整份覆盖 docs/（含 SIGNOFF-b-m5/AUDIT-b-m5/0010/阈值表 #6+#14/审计补充等）+ specs/b-m7-scenepack/ 四件 + handoffs 本切片一对指令；diff=0。AGENTS 当前阶段段替换。
2. gate.sh 18 项基线 PASS；commit `T00: 切片7文档同步+基线`。

## T01 pack schema v1 校验器
1. **先写** `tests/test_pack_schema.py`（正/负 ≥3：缺 platform/version 非语义版本/intents 缺 answer_template/可选扩展点透传）→红；写 `base/packs/schema.py` →绿。commit a/b。

## T02 加载器与迁移
1. **先写** `tests/test_pack_loader.py`（E6 错装拒载/结构断言：judge.py、main.py 无 json.load 直读 pack）→红；写 `base/packs/loader.py`，judge.load_pack 薄委托；retail 包迁移 v1.1.0（intents/话术逐字不动）→绿。
2. 全量回归零差异（判定逐字）；commit `T02a/b`。

## T03 租户选择
1. **先写** `tests/test_pack_selection.py`（pack_id 默认/切换/租户隔离）→红；tenant_config 加列+registry.json+chat 取包改走租户 pack_id →绿。commit `T03a/b`。

## T04 F-13 验收题 + 第二场景包
1. 写 `apps/service/packs/digital3c.json`（@1.0.0，config-only）+ gen_data 租户 2 追加 2 条 3C 商品（前 3 项不变式不破）+ `tests/test_pack_selection.py` 验收题用例（复制→哈希不变→功能可跑→复原；反向：控制面变更→红）。
2. commit `T04: F-13 验收题落地`。

## T05 accept_scenepack.py
design §7 八项逐字；EXPECTED_CHECKS=8；连跑两次一致。commit `T05`。

## T06 既有回归 + 诚实矩阵
1. 全量 pytest + 四验收 + accept_knowledge + run_eval ×2 全绿。commit `T06a`。
2. IMPLEMENTATION_STATUS：F-13 行"已实现（Demo 薄层）"+design §6 边界。commit `T06b`。

## T07 门禁基线更新（授权任务）
1. gate.sh 用例 19=accept_scenepack；check_network 白名单按 0007 判定式登记（如需）；manifest/protected 重算。
2. gate **19 项 ALL PASS** ×2。commit `T07`。

## T08 收尾与返回
RETURN.md（逐任务证据+红绿+accept ×2+偏差清单）；commit；**停止，交回**。
