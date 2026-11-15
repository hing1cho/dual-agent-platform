# Design — B M2 切片 7 技术设计

> 依赖白名单：**零新增第三方依赖**（json/sqlite3 全标准库 + 既有）。

## 1. pack schema v1（base/packs/schema.py）

```python
REQUIRED_SLOTS = {
  "platform": {"service","factory"}, "scenario": str非空,
  "pack_version": semver 正则 r'^\d+\.\d+\.\d+$',
  "synthetic": True, "escalation_keywords": list[str], "block_keywords": list[str],
  "intents": list[dict(name=str, keywords=list[str], answer_template=str)]
}
OPTIONAL_SLOTS = {"compliance_words": list, "eval_set_ref": str,
                  "extension_points": {"documents_adapter","cost_model","approval_chain"}}  # 占位透传
validate_pack(pack_dict) -> (ok, first_error)   # 纯函数；LoadError(load_path, field_path)
```

## 2. 加载器（base/packs/loader.py）

```python
load_pack(path, expect_platform="service") -> dict   # schema→platform→返回；违规抛 LoadError
```

- platform 校验（E6）：pack.platform != expect_platform → LoadError（错装拒载）。
- 迁移：`judge.load_pack` 改为薄委托 loader（签名不变）；grep 确认无 `json.load` 直读 pack 路径（结构断言进 test_pack_loader）。
- retail 包迁移：加 `pack_version:"1.1.0"`/schema 必填字段显式化；**intents/keywords/话术逐字不动**（判定回归零差异）。

## 3. 租户选择（platform.db tenant_config 增列）

```sql
ALTER：tenant_config 加 pack_id TEXT  -- 种子两租户均 'retail_aftersales'
```

- chat 端点取包：`load_pack(pack_path_by_id(tenant_config.pack_id), expect_platform="service")`；pack 文件注册表=base/packs/registry.json（id→path 映射，可提交）。
- 演示口径：租户 2 切包=直改库（与网关配置同口径，诚实矩阵标注）。

## 4. F-13 验收题实现（第二场景包）

- `apps/service/packs/digital3c.json`（pack-service-digital3c@1.0.0）：数码 3C 售后——escalation（投诉/人工/升级/差评）、block（激活/拆封/刷机）、intents（保修查询/退换货/维修进度，话术带合成标注）；config-only=无成本模型无审批链。
- 种子数据：租户 2 增 2 条 3C 商品（gen_data 追加段，前 3 项不变式不破）。
- **验收题操作**：accept_scenepack 把两文件复制进树 → check_control_plane PASS（manifest 不含 pack/数据文件）→ loader 加载 → 租户 2 切包跑 chat 断言新包语义 → 实验后复原。

## 5. 测试与基线（授权任务）

- tests：test_pack_schema（正负 ≥3）、test_pack_loader（E6/结构断言）、test_pack_selection（租户选择/切换/隔离）。
- T13 基线：control_plane_manifest += base/packs/{schema,loader}.py（30→32 文件）；protected_baseline 重算；gate.sh 用例 19=accept_scenepack。

## 6. 桩替换路线（诚实矩阵）

| 桩 | 本切片 | 真实化于 |
|---|---|---|
| 单包直读 → schema v1+loader+多包选择 | ✓ | A 侧包=A-S2/M4；模板市场=F-10（P1） |
| F-13 验收题（单考） | ✓（B 侧单考机器判据） | 异构补验（跨境/导购包）=B M5 前置检查 |
| 扩展点三槽位 | 占位透传 | 文档适配器=A-S2；成本模型=A-S4；审批链=B-S8 |
| A M0 config-only 薄场景正式化 | 未做（登记未定项） | A-S0 收尾 |
