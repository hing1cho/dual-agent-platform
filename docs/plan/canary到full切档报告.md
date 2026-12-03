# canary → full 切档报告

生成时间：2026-12-02 22:50
授权：用户明确「先 canary 白名单观察，再 promote 到 full」

## 1. 切档轨迹（写历史，可回滚）

| 时间 | from → to | 依据 |
|---|---|---|
| 22:46:21 | shadow → canary | 多 worker 并发压测全绿后进入白名单观察 |
| 22:47:05 | canary → full | canary 观察 5/5 全绿 + SLO 门禁 GO |

当前档位：**full**，配置 `data/ops/release_config.json` 已落盘，`RELEASE_MODE` 环境变量未设置（无覆盖残留）。
回滚：`scripts/release_rollback.py --to canary`（或 `--to shadow`）。

## 2. 切档门禁证据

### canary 白名单观察（真实 4 worker，`scripts/observe_canary.py`）— 5/5 PASS
- `mode_is_canary`：读配置文件确为 canary，无 env 覆盖
- `canary_whitelist_write`：20 并发投诉 → 白名单 `handoffs` 真写 20 条，
  非白名单 `complaints` 0 条（精确遵守白名单）
- `audit_chain`：517 行链完整，无断裂
- `no_server_error` / `source_db_zero_pollution`：零 5xx、源库零写入

### 上线 SLO 门禁（`scripts/release_gate.py`）— GO
138 条真实回放审计，7 项门禁全 PASS：审计链 100%、资金误执行 0、幂等重复 0、
外部伪执行 0、执行失败率 0%、转人工完整 15/15、只读零写。

### full 档切档后复验
- 多 worker 压测：10/10 轮全绿（限流精确 3/24、并发写零 5xx、审计链完整）
- golden set：25 PASS / 0 FAIL / 1 SKIP
- full 档进程内：12/12
- SLO 门禁复核：GO

## 3. 途中发现并修复的第三个并发 bug

**现象**：切到 full 后首轮复验偶发 1~2 个 500（canary 阶段未暴露，因为白名单
工具不含相关路径）。连跑 10 轮 + 抓 worker stderr 定位到根因。

**根因**：`sqlite3.IntegrityError: UNIQUE constraint failed: logistics_shipments.order_id`。
`base/tools/schema.py` 的 `_seed_logistics` / `_seed_ecards` 是「查空→批量 INSERT」的
lazy seed，无并发保护。多 worker 首请求同时看到空表、同时插入，撞主键唯一约束 → 500。
这是继限流进程内计数、shadow 补列竞态之后的**第三类启动期竞态**。

**修复**：两处 seed 的 `INSERT` 改 `INSERT OR IGNORE`——后到者若已 seed，主键冲突
直接跳过，不抛异常、不重复写。回归 `tests/test_concurrency_fixes.py::
test_schema_seed_concurrent_no_unique_error`（8 线程并发 seed，零异常，行数正确）。
修复后连跑 10 轮 full 档多 worker 压测，500 完全消失。

## 4. 顺带修正

`scripts/verify_full_release.py` 的 `baseline_default_shadow` 写死「生产默认 shadow」，
切档到 full 后变成假失败（功能用例 11 条仍全 PASS）。改为中性断言
`baseline_mode_readable`（档位合法即可），脚本照旧用 set_mode 做 shadow/full 对照。

## 5. 当前生产状态

- 发布档位：**full**（所有写工具按规则真实执行）
- 服务并发：**4 worker**（`deploy/platform_start.sh`，可用 WEB_CONCURRENCY 覆盖）
- 限流：SQLite 跨进程共享计数（不再按 worker 放大）
- 审计链：文件锁 + 按租户分链，多进程完整
- 记忆：短期（sessions）/长期（user_facts）均按 principal_id 用户级隔离
- 源库 SHA256：验证前后一致，零污染

## 6. 回滚路径

```bash
python3 scripts/release_rollback.py --to canary    # 退到白名单
python3 scripts/release_rollback.py --to shadow    # 退到全影子
python3 scripts/release_rollback.py --status       # 查看当前档位与历史
```
