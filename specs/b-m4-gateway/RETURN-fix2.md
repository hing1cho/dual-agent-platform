# RETURN-fix2 — B M1 切片 4 第 2 轮修复（C1 收口；本轮=最后一轮）

（2026-11-15 定向收口：本文件叙述中的固定演示占位串字面量已按 CHANGE-FIX-C1-CLOSE-v1 C1 脱敏）

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径；mock 单价非真实计费。
> 修复 agent 执行，仅修 AUDIT.md 第 1 轮复审指出的 **C1（S9 假绿灯未闭环）** 这一件事，无任何顺手改动。
> 验证全部在「仓库树字节一致副本」（因本环境仓库树内 sqlite 子进程写被桌面同步代理拦截，solutions/0007 同款路径限制）跑通；环境说明见 §四。

日期：2026-11-15 ｜ 前置：AUDIT.md（第 1 轮复审「一、C1 未修复」全文）已读 ｜ 修复范围：仅 C1 一项（allowed 补列 + 记录更正）。

---

## 一、改动文件

| 文件 | 改动性质 | 是否扫描逻辑改动 |
|---|---|---|
| `scripts/accept_gateway.py` | 检查 8 `allowed` 集合补入 `"specs/b-m4-gateway/RETURN-fix1.md"`（与 `RETURN.md` 并列；只加一行） | 否（MARKERS/扫描方式零改动） |
| `specs/b-m4-gateway/RETURN-fix1.md` | 文末追加「## 八、更正记录（第 2 轮复审前）」节（不删改既有段落） | 否（纯文档） |

> 授权依据：修复指令「提交」节明确——本轮仅补列 RETURN-fix1 入 allowed + 更正验收记录；检查逻辑/阈值/期望值零改动（E8 防削弱未触发，无需变更单）。

---

## 二、修复前红 / 修复后绿 对比（C1 闭环证据）

| 口径 | 修复前（HEAD=dc93a8e，引用 AUDIT.md 第 1 轮复审取证） | 修复后（HEAD=984cb35，本轮亲跑） |
|---|---|---|
| `accept_gateway` 检查 8 `leaks` | `['specs/b-m4-gateway/RETURN-fix1.md']` | `[]` |
| `accept_gateway` 总评 | **7/8**（期望 8，检查 8 FAIL） | **8/8**（期望 8，全部 PASS） |
| `gate.sh` 用例 17 | **FAIL**（gate 17 项 1 红） | **PASS** |
| `gate.sh` 总评 | **RED**（存在 FAIL → exit 1） | **ALL PASS（17 项用例）**，exit 0 |
| 实质安全/纪律（铁律 2/9、判定铁律、出站、依赖白名单、judge 零触碰、合成标注） | 未被违反（权威 `check_secrets` PASS） | 未被违反（全量回归一致） |

- 根因回顾（与第 1 轮同源）：`RETURN-fix1.md`（含固定演示占位串字面量）在 `dc93a8e` 入库时未被补入 `allowed`，导致检查 8 误报 leak；非真实 key 泄漏（`check_secrets` 始终 PASS）。本报告既存「8/8 ×2 / gate 17 ×2 全 PASS」系 `7e68971` 时点（RETURN-fix1 尚未入库）结果，已在 RETURN-fix1 §八 如实更正。

---

## 三、0007 自查命中清单（提交前，纯文件读，无 sqlite）

> 用与检查 8 相同的仓库级「固定演示占位串」扫描口径（排除 `.venv/.git/__pycache__/.pytest_tmp/node_modules`，仅扫白名单扩展名），在真实仓库复刻扫描：

- **命中文件（6 个）**：`scripts/accept_gateway.py`、`tests/test_gateway.py`、`docs/adr/ADR-006-模型网关.md`、`specs/b-m4-gateway/tasks.md`、`specs/b-m4-gateway/design.md`、`specs/b-m4-gateway/RETURN.md`、`specs/b-m4-gateway/RETURN-fix1.md`
- **allowed（7 个，含本轮新增）**：上述命中文件全部 ∈ allowed
- **leaks（不在 allowed）**：`[]`
- **自查结论**：PASS —— 全部命中 ∈ allowed；本步骤未新增任何含「固定演示占位串」字面量的文件；**满足停止条件「不得提交 = 命中且不在 allowed」的反面（无 leak），准予提交**。

---

## 四、全量验证输出（硬出口 = gate.sh 17/17）

> 环境说明：本环境仓库树内 sqlite 子进程写被桌面同步代理拦截（`sqlite3.OperationalError: disk I/O error`，DELETE 模式；`/tmp` 正常——与 solutions/0007 及复审记录同款限制）。故 sqlite 依赖验收（pytest / accept_* / gate.sh / cost_report）在 **`/tmp/demo-fix2` 字节一致副本**（源码/配置逐字节一致、`rsync -a` 排除 `.venv/.git? 含 .git / 缓存 / 运行时 db`，`.venv` 以符号链接复用真实仓库）亲跑，结果与真实仓库提交态等价、可复算。其余纯文件扫描（检查 8 / 自查）在真实仓库直接复刻。

### 4.1 pytest 全量
```
154 passed in 43.23s   （×2 一致；无环境性失败：本环境网络可达，litellm cost-map 不超时）
```

### 4.2 accept_gateway.py ×2
两轮均：
```
PASS 检查1~检查8 ...（检查8：refs={'MODEL_API_KEY'} leaks=[]）
共 8 项检查，8 项 PASS（期望 8）；验收结论：全部 PASS
```

### 4.3 其余验收脚本 ×2
- `accept_observability.py`：共 8 项检查，8 项 PASS ×2
- `accept_skeleton.py`：共 11 项检查，11 项 PASS ×2
- `accept_tenant.py`：共 8 项检查，8 项 PASS ×2

### 4.4 gate.sh ×2（硬出口）
两轮均：
```
PASS 1 pytest 全量绿
PASS 2 pytest 无skip
PASS 3 合成标注覆盖
PASS 4 无key落盘
PASS 5 黄金集deny
PASS 6 包混装校验
PASS 7 验收脚本全绿
PASS 8 依赖锁定
PASS 9 无网络出站
PASS 10 控制面哈希
PASS 11 CI同脚本
PASS 12 检查防削弱
PASS 13 消费者契约
PASS 14 eval回归
PASS 15 越权套件
PASS 16 observability acceptance
PASS 17 gateway acceptance
===== gate.sh 汇总 =====
ALL PASS（17 项用例）   （退出码 0）
```

### 4.5 cost_report.py ×2
两轮均：
```
成本归因报表（合成演示数据，mock 单价，非真实计费）
对账：报表总额=2 分 vs calls.jsonl 重算=2 分 误差=0.00%（判据 ≤5%）
```

---

## 五、命令清单（可复算）

```bash
# 0007 自查（真实仓库，纯文件读）：复刻检查 8 扫描口径，确认 leaks=[]
# 见 §三 输出（命中 7 文件全 ∈ allowed，leaks=[]）

# 以下 sqlite 依赖项在 /tmp/demo-fix2 字节一致副本跑（真实仓库 sqlite 被桌面同步代理拦截）
cd /tmp/demo-fix2
.venv/bin/python -m pytest tests/ -q                                  # 154 passed
.venv/bin/python scripts/accept_gateway.py                            # 8/8 ×2
.venv/bin/python scripts/accept_observability.py                      # 8/8 ×2
.venv/bin/python scripts/accept_skeleton.py                          # 11/11 ×2
.venv/bin/python scripts/accept_tenant.py                            # 8/8 ×2
bash scripts/gate.sh                                                  # ALL PASS 17/17 ×2
.venv/bin/python scripts/cost_report.py                              # 误差 0.00% ×2

# 提交（真实仓库，仅 2 文件）
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
git add scripts/accept_gateway.py specs/b-m4-gateway/RETURN-fix1.md
git commit -m "FIX2-C1: 检查8 allowed 补列 RETURN-fix1 + 记录更正（第2轮收口）"
```

---

## 六、commit hash

- **`984cb35`**（FIX2-C1：检查8 allowed 补列 RETURN-fix1 + 记录更正（第2轮收口））
- 变更：`2 files changed, 37 insertions(+), 1 deletion(-)`（accept_gateway.py 仅 +1 行 allowed；RETURN-fix1.md +35 行更正节）
- 提交时预提交钩子跑 `check_secrets` / `golden_deny` 均 PASS（纯文件读，无 sqlite 依赖）
- 未纳入提交：b-m3 的未跟踪 AUDIT/SIGNOFF（非本任务）、`*.db-journal` 运行时垃圾（未跟踪）

---

## 七、偏差清单

- **无**。修复严格限定 C1 一项（allowed 补列 + 验收记录更正），未引入新依赖、未改 spec/阈值/测试期望值/扫描逻辑、未做顺手改动；检查逻辑、阈值、期望值**未任何削弱**（E8）；基线文件（control_plane_manifest / protected_baseline）因本次文件改动无哈希变化，**无需重算**（本次改动仅 markdown 文档 + accept_gateway.py 的 allowed 常量，两基线均未登记该文件，哈希零影响）。

---

## 八、给复审会话的提示

- 复审指令应核验：C1 是否持续闭环——`accept_gateway` 检查 8 `leaks=[]`（8/8）、`gate.sh` 17/17 ALL PASS（HEAD=984cb35）。
- 本轮已满足签字门槛前置：Critical=0、Important=0 待复审确认（I1 已于第 1 轮复审确认修复；C1 本轮闭环）。
- 实质安全/纪律（铁律 2/9、判定铁律、出站纪律、依赖白名单、judge 零触碰、审计 3 行与 trace 主 span 投影不变式、合成标注全覆盖、范围外零改动）经全量回归确认未被违反或削弱。
- 轮次：本切片第 2 轮修复→复审=最后一轮；复审仍红即交用户拍板（豁免/转下一切片），**禁止第 3 轮**。
