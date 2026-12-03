# 生产多 worker 并发验证报告

生成时间：2026-12-02
触发：用户要求「生产档位也改成并发，先跑一遍看」

## 0. 先澄清一个词

本报告的「并发」= **服务多 worker 并发运行**（单 worker → 4 worker），让此前所有
并发修复真正在生产生效。
**资金写档位 `RELEASE_MODE` 仍保持 `shadow`，未改动**——切档是流量决策，需单独确认。

## 1. 先跑一遍看：压测暴露了两个真实并发缺陷

压测脚本 `scripts/verify_multiworker.py`：隔离库 + 真实 `uvicorn --workers 4`，
T1 限流跨进程、T2 并发真写、T2b 审计链、T3 主审计/trace、源库对账。

**首轮结果 4/5 FAIL**，两个缺陷：

### 缺陷 A：限流按进程各自计数（稳定复现）
- 现象：`rate_limit_rps=3`、24 并发请求，放行 6~12 个（理想 3）。
- 根因：`_RATE_WINDOWS` 是进程内内存字典。4 worker 各有各的窗口，限流阈值
  被放大约 4 倍——多 worker 下限流形同虚设。

### 缺陷 B：shadow 补列竞态导致偶发 500（竞态，抓 stderr 才定位到）
- 现象：24 并发中偶发 1~3 个 `E_INTERNAL` 500，非必现。
- 根因栈：
  ```
  chat.py:145 _load_gateway_config → shadow.py:29 shadow_config
  → shadow.py:22 ensure_shadow_columns
  sqlite3.OperationalError: duplicate column name: shadow_threshold
  ```
  多 worker 首次请求同时 `PRAGMA`→`ALTER` 补列，后到者撞 duplicate column → 500。
  与此前已修的 sessions/facts 补列竞态同类，但 `shadow.py` 当时漏了。

> 未暴露的项：SQLite 并发写 30 请求全部 200、零 `database is locked`、落库数
> 精确吻合；审计哈希链多进程下完整。`logs/tool_audit__retail_demo_1.jsonl`
> 从 5 行增长到 65 行，`verify_chain` 无断链。

## 2. 修复

| 缺陷 | 修复 | 文件 |
|---|---|---|
| A 限流放大 | 生产路径改 SQLite 共享滑动窗口：`BEGIN IMMEDIATE` 串行化 read-modify-write，窗口落到 `logs/rate_limit.db`（非源库），跨 worker 全局唯一；注入 `now` 的测试路径仍走内存字典，保持确定性与零副作用 | `base/gateway/gateway.py` |
| B 补列竞态 | `_add_column_if_missing`：捕获 `duplicate column` 后复查列确实存在才放行，不吞真实错误 | `base/workflow/shadow.py` |

## 3. 修复后：连跑 3 轮全绿（6/6）

| 检查 | 结果 |
|---|---|
| T1 限流跨进程 | 3 轮均精确放行 **3/24**，429 共 21，零 500 |
| T1b 服务端零异常 | 3 轮 stderr 均无异常栈 |
| T2 并发写 | 30/30 均 200，零 locked，落库 30 条吻合 |
| T2b 审计链 | 3 轮 `verify_chain` 均 ok，无断链 |
| T3 主审计/trace | 全部可解析，无坏行 |
| 源库对账 | SHA256 前后一致 |

## 4. 生产启动脚本改为多 worker

`deploy/platform_start.sh`：
```
WORKERS="${WEB_CONCURRENCY:-4}"
exec python -m uvicorn apps.service.main:app --host 0.0.0.0 --port "$PORT" \
  --workers "$WORKERS"
```
可用 `WEB_CONCURRENCY` 覆盖（平台资源受限时下调）。`sh -n` 语法校验通过。

## 5. 全量回归

| 项 | 结果 |
|---|---|
| 新增并发回归 `tests/test_concurrency_fixes.py` | 4/4 |
| gateway / shadow / judge / window / 引用解析 | 23+4+3+9+15+8 = 62/62 |
| 审计并发 + 并发修复 | 8/8 |
| golden set | 25 PASS / 0 FAIL / 1 SKIP |
| full 档进程内 | 12/12 |
| `test_gateway_model.py` | 跳过——该文件含真模型 mock，本环境多次 OOM(137)，与本次改动无关（改动前后同样无法在此环境单跑） |

档位：`shadow`（未变），`RELEASE_MODE` 未设置；源库哈希 `475f2cb4...` 与基线一致。

## 6. 仍未做 / 下一步

- **SQLite WAL**：P1 清单里提过，但本次 30 并发真实写零锁——每写事务短 + 默认
  `timeout=5s` 已够用。WAL 能让读写不互斥，属后续吞吐优化，非当前正确性必需，
  暂不强行引入以免改变文件布局。
- **切 full 档**：资金真实写仍是 shadow。要上线需先 canary 白名单观察 SLO，再 promote。
- **限流库清理**：`logs/rate_limit.db` 为运行时计数，1 秒窗自动过期，不影响源库。
