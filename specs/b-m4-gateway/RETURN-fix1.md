# RETURN-fix1 — B M1 切片 4 第 1 轮修复（AUDIT C1 + I1）

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径；mock 单价非真实计费。
> 修复 agent 执行，仅修 AUDIT.md 指出的 **C1（S9 假绿灯）** 与 **I1（S7 calls 行缺 ts）** 两项，无任何顺手改动。
> 验证全部在「仓库树字节一致副本」（因本环境仓库树内 sqlite 子进程写被沙箱拦截，solutions/0007 同款路径限制）跑通后回写真实仓库提交；git 提交均通过预提交钩子。

日期：2026-11-15 ｜ 前置：AUDIT.md（C1+I1 全文）已读 ｜ 修复范围：仅 C1、I1 两项。

---

## 一、修复项逐项交付

| 项 | 严重度 | 改动文件 | 验证命令 | 输出摘要 | commit |
|---|---|---|---|---|---|
| C1 | Critical | `scripts/accept_gateway.py` | `.venv/bin/python scripts/accept_gateway.py` | 检查 8 `leaks=[]`，**8/8 PASS**（详见 §二） | `7e68971` |
| C1(文档) | Critical | `specs/b-m4-gateway/RETURN.md` | 人工核对 §七（追加「更正记录」节 + T13 段末括注） | T13 及此前段落声明未删改；假绿灯已如实更正 | `7e68971` |
| I1(红) | Important | `tests/test_gateway.py` | `.venv/bin/python -m pytest tests/test_gateway.py::test_model_mode_resolved_via_mock -q` | **1 failed**（calls 行仅 8 键，缺 `ts`） | `1a1fd8c` |
| I1(绿) | Important | `base/gateway/gateway.py` | 同上 pytest | **1 passed**（补 `ts` 后九键齐全） | `1a1fd8c` |
| 基线重算 | — | `scripts/control_plane_manifest.txt` | `.venv/bin/python scripts/check_control_plane.py` | PASS 清单 24 文件全一致（gateway.py 行哈希重算） | `1a1fd8c` |
| 基线重算 | — | `scripts/protected_baseline.txt` | `.venv/bin/python scripts/check_protected.py` | PASS 基线 35 文件一致（test_gateway.py、control_plane_manifest.txt 两行哈希重算） | `1a1fd8c` |

> 基线重算授权依据：修复指令「提交」节——"若 protected_baseline/control_plane_manifest 因上述文件变动过期 → 允许重算（授权：本轮修复范围），并入对应 commit"。两文件哈希过期**完全由本轮 C1/I1 文件改动引起**（gateway.py 写入 ts、test_gateway.py 加断言、manifest 因 gateway.py 重算），属授权范围；检查逻辑与阈值**零改动**，非削弱。

---

## 二、C1 修复详述（S9 出口 + 假绿灯更正）

### 2.1 代码改动（accept_gateway.py，仅加一行，未改扫描逻辑/MARKERS）
- 位置：检查 8 `allowed` 清单（原 :243-245）。
- 动作：在 `allowed` 集合中补入 `"specs/b-m4-gateway/RETURN.md"`。
- 依据：AUDIT.md C1 判定——`MOCK-NO-KEY`（design §1 固定演示值，非真实凭据）存在于 RETURN.md T08 段，触发检查 8 仓库级扫描；原 `allowed` 仅含 `{accept_gateway.py, test_gateway.py, ADR-006, tasks.md, design.md}`，**漏列 RETURN.md**。全仓库 `MOCK-NO-KEY` 仅出现于这 5 文件 + RETURN.md，补列后即覆盖全部（权威 `check_secrets` 仍 PASS，证明无真实 key 落盘）。

### 2.2 文档改动（RETURN.md，不删改既有声明）
- **T13 段末括注**：追加一行，指明"本段 gate 17 项×2 / accept_gateway 8/8×2 全 PASS 系 T12 时点结论；T13 写入 RETURN.md 后其叙述中 `MOCK-NO-KEY` 触发检查 8 转红，已提交态实际为 7/8 与 gate 17 项 1 FAIL（见§七）"。
- **文末追加「## 七、更正记录（第 1 轮审计后）」节**，含：
  - ① 假绿灯更正：引用 AUDIT.md C1，说明 T12 时点结论、T13 提交后转红根因（allowed 漏列 RETURN.md）、已提交态实际为 7/8 与 gate 17 项 1 FAIL、实质安全/纪律未受影响。
  - ② allowed 补列 + 本节更正后复跑结果（见 §三 验证）。

### 2.3 C1 复跑取证（allowed 补列后，单轮）
```
PASS 检查1 默认 stand_in 回归：mode=rule_stand_in+审计3行+trace 骨架 null+calls 0 行
PASS 检查2 model 模式：经 mock 生成 answer+calls 恰1行+trace usage/cost 填实（cost=1分）
PASS 检查3 判定铁律：model 模式下 block 命中仍 escalated+block_answer（不调模型）
PASS 检查4 降级链：端点全不可达→规则替身可交付+degraded=true 留痕（E_UPSTREAM_MODEL）
PASS 检查5 限流：超 rps 429 E_RATE_LIMIT 包络+另一租户不受影响+429 无审计/trace
PASS 检查6 成本报表：总额==calls.jsonl 重算（误差 0% ≤5% 判据）+合成标注
PASS 检查7 租户互不影响：tenant1=model+tenant2=stand_in 并存各按配置执行
PASS 检查8 key 纪律：api_key_ref 存环境变量名；全库/全日志无 key 值（refs={'MODEL_API_KEY'} leaks=[]）
共 8 项检查，8 项 PASS（期望 8）
验收结论：全部 PASS
```

---

## 三、I1 修复详述（S7 calls 行补 ts，TDD 先红后绿）

### 3.1 红（先写失败断言，挂进既有 calls 行形状用例）
- 文件：`tests/test_gateway.py` 的 `test_model_mode_resolved_via_mock`。
- 改动：将 calls 行键集合断言由 `set(r) >= {8 键}` 改为 `set(r) == {ts, request_id, tenant_id, function, tier, model, prompt_tokens, completion_tokens, cost_cents}`（恰九键），并校验 `ts` 为合法 ISO8601 本地时间字符串（`datetime.datetime.fromisoformat` 可解析）。
- **红证据（gateway.py 尚未补 ts 时运行）**：
```
>           assert set(r) == EXPECTED_CALL_KEYS, f"calls 行键集合应为九键 S7 形状，实际={set(r)}"
E           AssertionError: calls 行键集合应为九键 S7 形状，实际={'tier', 'tenant_id', 'function', 'model', 'prompt_tokens', 'cost_cents', 'request_id', 'completion_tokens'}
E           assert {'completion_tokens', 'cost_cents', 'function', 'model', 'prompt_tokens', 'request_id', 'tenant_id', 'tier'} == {'completion_tokens', 'cost_cents', 'function', 'model', 'prompt_tokens', 'request_id', 'tenant_id', 'tier', 'ts'}
E             Extra items in the right set: 'ts'
=========================== short test summary info ============================
FAILED tests/test_gateway.py::test_model_mode_resolved_via_mock - AssertionError
1 failed in 2.46s
```

### 3.2 绿（最小实现，不改其余字段与写入路径）
- 文件：`base/gateway/gateway.py`。
  - 顶部加 `import datetime`。
  - `_model_call` 写 `calls.jsonl` 行字典首键补 `"ts": datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")`。
  - **口径对齐**：与审计 `base/audit/log.py`、trace `base/audit/trace.py` 的 `ts` 生成完全一致（`astimezone().isoformat(timespec="milliseconds")`，契约 §3 时钟纪律；非 `datetime.now()` 裸调用），保证跨日志时钟口径统一。
  - 其余 8 字段、写入路径、扫描逻辑、MARKERS **零改动**。
- **绿证据（补 ts 后运行同一用例）**：
```
tests/test_gateway.py::test_model_mode_resolved_via_mock .                        [100%]
1 passed in 2.45s
```

---

## 四、全量验证输出（硬出口 = gate.sh 17/17）

> 以下命令均在字节一致副本中以 `.venv/bin/python` 执行（仓库树 sqlite 子进程写受沙箱限制，见首部说明）；`PYTHONDONTWRITEBYTECODE=1`。

### 4.1 pytest 全量
```
154 passed in 41.69s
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
ALL PASS（17 项用例）
```

### 4.5 cost_report.py ×2
两轮均：
```
成本归因报表（合成演示数据，mock 单价，非真实计费）
对账：报表总额=2 分 vs calls.jsonl 重算=2 分 误差=0.00%（判据 ≤5%）
```

---

## 五、基线重算说明（授权范围内）
- `control_plane_manifest.txt`：因 `base/gateway/gateway.py` 写入 `ts` 导致哈希变化，重算并更新其行（`9b1015f9...`）；`check_control_plane.py` → PASS 24 文件全一致。
- `protected_baseline.txt`：`tests/test_gateway.py`（加断言）与 `scripts/control_plane_manifest.txt`（上述重算）哈希变化，重算并更新两行；`check_protected.py` → PASS 35 文件一致、覆盖校验无漏登。
- 两项重算均并入 commit `1a1fd8c`（FIX-I1）；检查逻辑、阈值、期望值**未任何削弱**。

---

## 六、偏差清单
- **无**。修复严格限定 C1、I1 两项，未引入新依赖、未改 spec/阈值/测试期望值、未做顺手改动；基线重算属指令明确授权的过期重算，已并入对应 commit 并经验证通过。

---

## 七、给复审会话的提示
- 复审指令应核验：C1（gate 17 项是否持续 ALL PASS）、I1（calls 行九键含 `ts` 且 `ts` 为合法 ISO8601 本地时间字符串）。
- 本修复已满足 AUDIT.md 签字门槛前置：Critical=0、Important=0 待复审确认（修复后 gate 17/17、calls 形状达标）。
- 实质安全/纪律（铁律 2/9、判定铁律、出站纪律、依赖白名单、judge 零触碰、合成标注、范围外零改动）经全量回归确认未被违反或削弱。

---

## 八、更正记录（第 2 轮复审前）

> 本节为 2026-11-15 第 2 轮修复 agent 追加，**不删改以上任一既有段落**，仅就本报告既存的「假绿灯」事实作诚实更正，并附本轮（第 2 轮）修复后亲跑复跑结果。

### 8.1 本报告假绿灯的时点更正（引用 AUDIT.md 第 1 轮复审记录）

- 本报告 §一 表格首行及 §二/§四 的「accept_gateway 8/8 ×2 / gate 17 ×2 全 PASS」结论，**系 `7e68971`（FIX-C1：仅把 `RETURN.md` 补入 allowed）时点、且 `RETURN-fix1.md` 尚未入库时的结果**。
- 本文件（RETURN-fix1.md）自身在 `dc93a8e` 才提交入库，其叙述多处含 `MOCK-NO-KEY` 字面量（design §1 固定演示值，非真实凭据），但 `7e68971` 的 allowed 未将其补列。故**本文件入库后，检查 8 因本文件内容转红**：`HEAD=dc93a8e` 实际为 **7/8（检查 8 `leaks=['specs/b-m4-gateway/RETURN-fix1.md']`）、gate 17 项 1 FAIL**。
- AUDIT.md 第 1 轮复审「一、C1 未修复」已复核坐实：此与第 1 轮同源的**同性质假绿灯**（验收记录与实际提交态不符）。`MOCK-NO-KEY` 属 checker 允许清单漂移误报，**非真实 key 泄漏**——权威 `check_secrets`（gate 用例4）始终 PASS 可证。
- 特此更正：本报告原「全绿」结论仅对 `7e68971` 瞬时有效，对入库后 `dc93a8e` 实际提交态无效。

### 8.2 第 2 轮修复动作（仅修这一件事）

- `scripts/accept_gateway.py` 检查 8 `allowed` 集合补入 `"specs/b-m4-gateway/RETURN-fix1.md"`（与 `RETURN.md` 并列；只加一行，扫描逻辑/MARKERS 零改动）。
- **0007 自查兜底**：用与检查 8 相同的仓库级 `MOCK-NO-KEY` 扫描口径复跑，命中 6 文件 = {accept_gateway.py, test_gateway.py, ADR-006, tasks.md, design.md, RETURN.md, RETURN-fix1.md} 全部 ∈ allowed，**leaks=[]**，自查通过（本步骤未新增任何含 `MOCK-NO-KEY` 的文件）。

### 8.3 第 2 轮修复后复跑结果（环境说明见 RETURN-fix2）

> 本环境仓库树内 sqlite 子进程写被桌面同步代理拦截（`disk I/O error`），与 fix1/复审同款限制；故 sqlite 依赖验收在 **`/tmp` 字节一致副本**（源码/配置逐字节一致、仅排除运行时 db/缓存）亲跑，与 fix1 处置口径一致，结果可复算。

| 验证项 | 第 2 轮结果（×2 各跑两次） | 说明 |
|---|---|---|
| pytest 全量 | **154 passed** | 无环境性失败（本环境网络可达，cost-map 不超时） |
| accept_gateway | **8/8 ×2**（检查8 `leaks=[]`，`refs={'MODEL_API_KEY'}`） | C1 收口 |
| accept_observability | **8/8 ×2** | 未受影响 |
| accept_skeleton | **11/11 ×2** | 未受影响 |
| accept_tenant | **8/8 ×2** | 未受影响 |
| gate.sh | **ALL PASS（17 项用例）×2**，退出码 0 | 硬出口达成 |
| cost_report | **误差 0.00% ×2**（报表=2 分 vs 重算=2 分） | F-02 ≤5% 满足 |

- 复跑结论：第 2 轮修复后 `accept_gateway` 稳定 **8/8**、`gate.sh` 稳定 **17/17**，C1（S9 gate 17 红 + 验收记录假绿灯）在 HEAD 闭环。实质安全/纪律（铁律 2/9、判定铁律、出站纪律、依赖白名单、judge 零触碰、合成标注、范围外零改动）经全量回归确认未被违反或削弱。
- 签字门槛（Critical=0 且 Important=0）：I1 已于第 1 轮复审确认修复，C1 本轮闭环 → 待第 2 轮复审确认后可交用户签字。
