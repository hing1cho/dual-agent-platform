# full 档真实执行验证报告

> 时间：2026-12-02 20:35
> 诉求：写操作当前仍在 shadow 档，验证切到 full 档后是否真实执行
> 结论：**full 档真实落库已验证通过**（进程内 12/12 + HTTP 端到端 3/3），源库零污染，档位未被改动

---

## 一、先说清楚当前状态

| 项 | 值 | 说明 |
|---|---|---|
| 生产档位 | `shadow` | `data/ops/release_config.json` 不存在 → 代码默认 shadow |
| 配置文件 | 不存在 | 从未显式 promote 过 |
| 环境变量覆盖 | 无 | `RELEASE_MODE` 未设置 |
| pytest 行为 | 强制 `full` | `tests/conftest.py` 设 `RELEASE_MODE=full`，所以测试里的"真写"不代表生产档位 |

这就是为什么"写操作还在 shadow 档"——生产默认影子，必须显式放大流量。

## 二、档位控制链路（两道门）

写工具真实执行需要**两道门同时放行**，缺一不可：

1. **编排层**（`apps/service/routers/chat.py:_run_decision_tools`）：
   `dry_run = any(t 是写工具 and not should_execute(...))`
   —— 决策位给出的 `tool_plan` 里只要有一个写工具没放行，整批就 dry_run。
2. **工具层**（`base/tools/registry.py:execute_tool`）：
   `_release_blocked = side_effect and not should_execute(tenant_id, tool, ...)`
   —— 即使编排层放行，工具层再核一次档位。

`should_execute()`（`base/ops/release.py`）：`full` → 全放行；`canary` → 白名单租户+工具；`shadow` → 全拒绝。

**关键**：退款还有一条独立路径（`refund_guard.py:_refund_execute`）走 `shadow_on`（租户 `shadow_mode`），不受 `RELEASE_MODE` 管——本次验证聚焦受发布档位管控的工具写。

## 三、验证设计（隔离，不碰生产库）

- 租户库复制到临时目录，源文件只做 SHA256 前后对账；
- 档位用环境变量 `RELEASE_MODE` 临时覆盖，**不改** `release_config.json`；
- 模型用本地 mock 端点（127.0.0.1）返回合成决策 JSON，零外部出站。

### 3.1 进程内三层验证（`scripts/verify_full_release.py`，12/12 PASS）

| 层 | 用例 | shadow | full |
|---|---|---|---|
| L1 工具 | 退款 | `would_execute`，零落库 | `executed`、`side_effect=true`、订单状态→refunded、refunds=1 |
| L1 工具 | 幂等 | — | 重复请求 `duplicate`，refunds 仍=1 |
| L1 工具 | 资金安全 | — | 超 100 元 `over_limit`，零落库（full 不是无脑放行） |
| L1 工具 | 审计链 | — | `verify_chain ok`（哈希链完整） |
| L2 编排 | 投诉建单 | 全 `would_execute`，零落库 | `create_complaint`+`create_handoff` 真建，complaints=1/handoffs=1 |
| L3 chat | 决策位 tool_plan | 答"工具计划…未真实执行写操作" | 答"已执行：create_complaint、create_handoff"，库真写 |
| 基线 | 默认档位 | `shadow`（配置文件不存在） | — |
| 对账 | 源库哈希 | 前后完全一致 | 前后完全一致 |

### 3.2 HTTP 端到端验证（`scripts/verify_full_release_e2e.py`，3/3 PASS）

真实 uvicorn + 真实 `/api/chat` 入口 + model 模式决策位 + 真实 SQLite 写：

- **shadow 档**：答复 `…（工具计划：create_complaint、create_handoff；当前发布档位未真实执行写操作。）`，complaints=0 / handoffs=0 / tool_call_log=0。
- **full 档**：答复 `…（已执行：create_complaint、create_handoff。）`，complaints=1 / handoffs=1 / tool_call_log=2 —— **写操作真实落库**。
- 源库 SHA256 前后一致（7 个租户库逐一对账）。

## 四、验证的证据文件

- `reports/full_release_verify.json` —— 进程内 12 项检查明细
- `reports/full_release_e2e_verify.json` —— 端到端 3 项检查明细
- `scripts/verify_full_release.py` / `scripts/verify_full_release_e2e.py` —— 可复跑脚本

## 五、验证后状态（未改变生产）

- `data/ops/release_config.json`：仍不存在，档位仍 `shadow`
- `RELEASE_MODE`：未设置
- `data/tenants/*.db`：SHA256 与验证前逐一相同（零污染）

## 六、要把生产真正切到 full 怎么做

```bash
cd demo
# 方式 A：显式 promote（写历史，可回滚）——推荐
.venv/bin/python -c "from base.ops.release import promote; print(promote('full','验证通过，放大流量'))"

# 方式 B：仅某进程临时覆盖（不改文件，重启失效）
RELEASE_MODE=full .venv/bin/python -m uvicorn apps.service.main:app --host 0.0.0.0 --port 8000

# 回滚
.venv/bin/python scripts/release_rollback.py
```

**建议**：生产不要直接 full。先 `promote('canary')`（默认白名单 `retail_demo_1` + `create_handoff`/`create_after_sales`），观察一段 SLO（`scripts/release_gate.py`）无异常后再 promote 到 full。

## 七、一句话回答

写操作在 shadow 档确实只出计划不落库；**full 档经两层验证确认真实落库**，且幂等、资金上限、审计链都仍然生效，源库零污染。档位开关是可信的——现在没切，只是因为生产默认 shadow、还没显式 promote。
