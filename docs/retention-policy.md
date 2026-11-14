# 审计与导出包留存策略（G3，specs.md S7 / tasks T-G3-3）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费

## 1. 留存时长口径

- **下限**：审计日志与导出包留存 **≥6 个月**（180 天）——EU AI Act 第 12 条对日志保存的下限要求（引用，非法律意见）。
- **B 侧生产口径**：190 天（引用《PRD-ServiceAgent-客服零售Agent平台-v0.2》§14；本文件只引用，不重复定义口径）。
- Demo 现态：`logs/audit.jsonl` 为 append-only 文件（切片 1 起），导出包见 `exports/`（T-G3-1）。
- **trace 留存（B-S3 增补）**：`logs/trace.jsonl` 与审计同口径——append-only、留存 **≥6 个月**为策略承诺，Demo 无自动清理；对账校验见 `scripts/verify_traces.py`（trace↔审计主 span 投影逐元素相等，篡改反向验证覆盖）。

## 2. Demo 清理规则

- **不自动清理**：Demo 不做任何自动删除/轮转；清理仅限手动执行。
- 手动清理前必须先完成导出（`scripts/export_audit.py`）并通过离线复算（`scripts/verify_export.py`），保证证据链可带离平台。
- 边界如实标注：本策略为**文档承诺**，无自动执行机制（specs/gates-g1-g3 design §11 边界行）。

## 3. 导出包命名规范

```
exports/audit-<tenant_id>-<YYYYMMDD>-<HHMMSS>/
```

- `tenant_id`：租户标识（如 `retail_demo_1`）；
- 时间戳：导出时刻（本地时间，秒级）；
- 包内固定：`audit.jsonl` / `messages.json` / `pack_snapshot/` / `manifest.json` / `recompute.json`；
- `exports/` 已入 `.gitignore`（运行期产物不入库）；离线复算：`python3 scripts/verify_export.py <包目录>`。
