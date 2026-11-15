# Specs — B M2 切片 7 行为规格（WHEN-THEN）

> 判定逻辑零改动：四级铁律/意图匹配消费包配置的机制不变；B-S7 只做"包的规范、装载与选择"。

## S1 pack schema v1（F-13 标准槽位）

- WHEN 加载任一场景包
  THEN schema 校验：`platform∈{service,factory}`、`scenario` 非空、`pack_version` 语义版本、`synthetic=true`、`escalation_keywords[]`、`block_keywords[]`、`intents[]`（每 intent 含 name/keywords[]/answer_template）——任一缺失/类型错 → **拒载**并报首个违例字段。
- WHEN schema 违规包被加载
  THEN LoadError（含字段路径），不降级不跳过。
  验证：tests/test_pack_schema.py（正/负样本各 ≥3）+ accept_scenepack 检查 2。

## S2 加载器与 platform 校验（E6）

- WHEN loader.load_pack(path)
  THEN schema 校验→platform 校验→返回 pack dict；**factory 包被 service 加载路径请求 → 拒载**（E6 错装拒载）。
- WHEN apps 层取包
  THEN 一律经 loader（judge.load_pack 迁移为 loader 别名/薄委托）；直读 JSON 的旧路径清除。
  验证：tests/test_pack_loader.py + 结构断言（main.py/judge.py 无 json.load 直读 pack）。

## S3 多包注册与租户选择

- WHEN tenant_config 含 pack_id 列（种子：两租户均 retail_aftersales@1.1.0）
  THEN chat/检索取包按 principal 租户 pack_id 加载对应包。
- WHEN 租户 pack_id 切换为 digital3c（直改库，演示口径）
  THEN 该租户 /api/chat 判定使用新包的意图/拦截词/话术；他租户不受影响。
  验证：tests/test_pack_selection.py + accept_scenepack 检查 4。

## S4 F-13 验收题（机器判据，核心）

- WHEN 新增未预置场景（复制 pack-service-digital3c.json + 对应种子数据文件入库）
  THEN **控制面 manifest 哈希全部不变**（check_control_plane PASS 证明只加了包与数据，未动控制面）；loader 可加载；租户 2 切换后 chat 判定按新包语义正确（意图命中/拦截词/话术逐字来自新包）。
- WHEN 同一实验对"改控制面"做反向验证
  THEN 控制面任一文件变更 → manifest 校验红（既有用例 10 语义，反向取证）。
  验证：accept_scenepack 检查 3/5 + tests/test_pack_selection.py。

## S5 retail 包迁移 schema v1

- WHEN retail_aftersales.json 迁移 v1.1.0
  THEN 判定行为逐字不变（既有全部测试/验收零回归）；pack_version 字段进 trace judged span（pack_version 已有机制，值随迁移更新）。
  验证：全量 pytest + accept_skeleton/accept_knowledge 不回归。

## S6 扩展点槽位（占位，不实现）

- WHEN schema 校验通过
  THEN 包可携带 `extension_points:{documents_adapter?,cost_model?,approval_chain?}` 可选字段（占位声明）；**loader 对占位字段仅透传不执行**；无实现。
  验证：schema 正样本含扩展点字段可载；诚实矩阵标注"占位未实现"。

## S7 accept_scenepack.py（EXPECTED_CHECKS=8）

检查项：1 schema 正/负样本（正载/负拒）；2 错装拒载（factory 包→service 拒载）；3 **验收题核心：复制新包+数据 → 控制面哈希不变 → 功能可跑**；4 租户 2 切包后判定语义切换+租户 1 不受影响；5 反向：控制面变更→红；6 retail 迁移后判定逐字回归；7 扩展点占位透传；8 pack_version 进 trace。
执行规则沿用 accept_skeleton §9；连跑两次一致。

## S8 诚实矩阵与不削弱

- F-13 行"已实现（Demo 薄层）"+边界（扩展点仅占位/单产品单考+M5 前补验承诺/无热更新/无 UI）；F-03/F-05 等他行不动。
- gate.sh 用例 19=accept_scenepack（授权任务）；control_plane/protected 基线按授权任务更新（新模块 base/packs/{schema,loader}.py）。
  验证：gate 19 项 ALL PASS；抽查 ≥5 行。
