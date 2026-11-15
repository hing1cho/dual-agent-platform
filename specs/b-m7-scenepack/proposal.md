# Proposal — B M2 切片 7：场景包机制（F-13 真实化，B-S7）

> 日期：2026-11-15 ｜ 状态：已批准（B-S5 已签收 ✓；建议先于 B-S6 派发——F-13 验收题是"平台而非垂直应用"的机器举证点）
> 角色：本 spec 由计划会话产出，执行交独立 agent，审计交另一新上下文（PLAYBOOK §5）。

## 为什么做这个

路线图 B-S7：F-13 场景包机制真实化——pack schema v1、加载器 platform 校验、扩展点槽位、控制面哈希门禁。**F-13 验收题（每个产品内各考一次）：新增任一该产品未预置的场景，只新增场景包与数据文件，控制面代码哈希不变**——这是"平台而非垂直应用"的机器可验证举证，也是"同一底座支撑两个独立产品"叙事的落地证据。现状：切片 1 的单一场景包 JSON 由 judge.load_pack 直读（桩），无 schema/校验/多包机制。

## 范围内

1. **pack schema v1**（base/packs/schema.py 校验器）：标准槽位=platform/scenario/pack_version/synthetic/escalation_keywords/block_keywords/intents[]/合规词表占位/评测集指针占位；schema 校验失败拒载。
2. **加载器 base/packs/loader.py**：load_pack(path)→schema 校验→platform 校验（错装拒载 E6）→返回 pack；apps 层取数入口改走 loader（judge.load_pack 迁移）。
3. **多包注册与租户选择**：tenant_config 增 pack_id 列（种子默认 retail_aftersales）；chat 端点按 principal 租户 pack_id 加载。
4. **retail 包迁移 schema v1**（pack-service-retail-aftersales@1.0.0→1.1.0，加 schema 字段，语义零变更——变更单登记）。
5. **F-13 验收题落地**：新增第二场景包 `pack-service-digital3c.json`（数码 3C 售后，config-only：新意图/拦截词，无成本模型）+ 对应种子数据 → **控制面 manifest 哈希不变** + 功能可跑（demo 租户 2 切换新包现场演示）。
6. 扩展点槽位：文档适配器/成本模型/审批链三字段占位（schema 声明，无实现，诚实矩阵标注）。
7. accept_scenepack.py + gate 用例 19。

## 范围外

- A 侧场景包（A 装机加工/设备包=A-S2/M4）；A M0 config-only 薄场景正式化（登记未定项，A-S0 收尾时办）
- 跨境/导购场景包（P1，M5 前补验）；模板市场 F-10（P1）
- 判定逻辑改动（四级铁律/意图匹配消费包配置的机制不变——B-S6 才接模型）
- 场景包热更新/管理 UI/市场分发

## 出口判据

1. `accept_scenepack.py` 8 项全绿：**验收题核心=复制新包+数据文件后控制面哈希不变且功能可跑**；错装拒载；schema 违规拒载。
2. 既有全绿（gate 19 项；accept_knowledge 8/8；pytest 全量）。
3. 诚实矩阵 F-13 行"已实现（Demo 薄层）"+边界（扩展点仅占位/单产品单考/热更新无）。

## 口径引用

- F-13 行（唯一来源）：标准槽位/判定顺序铁律/验收题/时序注记（B M4 单考+M5 前补验）
- 裁决：控制面哈希判据只约束新增场景不约束控制面版本升级（底座 §2.7）；E6 错装拒载（CONSTRAINTS）
- solutions/0001（机制共享包不共享）/0003（行业词进包机制进控制面）
