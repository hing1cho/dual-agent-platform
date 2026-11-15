# RETURN — M3 合并批次：B-S8 办结状态机 + B-S9 评测机制 执行报告

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径，不声称生产效果。判定链路为规则替身（非模型判定）；#8 kappa 挂起（标注列空，不填估计值）。

> 状态：执行中（本文档随任务推进逐段更新，T12 定稿）。会话=M3 执行会话（单会话排他生效）。

## 逐任务记录

### T00 文档同步 + D5 落点

- 文档同步：计划会话已将权威源（AGENTS.md/阈值基线表/CHANGE-INDEX/PRD-B/CHANGE-PLAN-M2-B6-ADJ-v1/0011 复利/B-S6 SIGNOFF）同步入 demo 并逐文件 diff 验证一致（本次 commit 一并入库）；spec 四件 + handoffs 对（交接/审计指令-m3-batch.md）由本任务复制入库。
- AGENTS.md 阶段段：按 0011 规则只改 demo 副本（M2 出口达成 + M3 批次执行中）；**申报**：论证目录权威源 AGENTS.md 阶段段仍为"B-S6 放行待派/M2 进行中（2/3）"旧文案（0006 再现形态），留计划会话处置，执行侧不动权威源。
- D5（C4 授权）：tests/helpers.py post 客户端超时 5s→12s（http 加 timeout 参数默认 5 保持不变，post 显式传 12；断言内容零改动）。protected_baseline 对 tests/helpers.py 一行重算（commit 引用 CHANGE-PLAN-M2-B6-ADJ-v1 C4，E8 更新规则）。
- 全量回归 ×2：`.venv/bin/python -m pytest tests/ -q` —— run A：**321 passed**（145.44s）；run B4：**321 passed**（143.26s）。
- gate 20 项基线：`bash scripts/gate.sh` → **ALL PASS（20 项用例）**，rc=0。
- **环境伪影记录（非代码缺陷）**：run B/B2/B3 三轮出现大规模失败（端口 8000/8001 占用级联 + 热 journal readonly DB，均为 solutions/0009/0010 已记录形态）。根因定位：前一轮被中断/孤儿 uvicorn 进程占端口 + `kill -9` 遗留热 journal；**端口净态确认后启动的单轮全量稳定全绿**（A、B4 两轮），且跑后端口净态。执行纪律沉淀：每轮 pytest/gate 前先 `lsof -iTCP:8000 -iTCP:8001 -sTCP:LISTEN` 确认净态（本批次后续所有回归照此执行）。未改任何检查/断言/期望。

### T01 状态机 reducer（TDD）

（待执行）

### T02 重开回滚（TDD）

（待执行）

### T03 退款执行器（TDD）

（待执行）

### T04 审批分离（TDD）

（待执行）

### T05 交接与 SLA（TDD）

（待执行）

### T06 黄金集消费机制（TDD）

（待执行）

### T07 Badcase 闭环（TDD）

（待执行）

### T08 accept_closure

（待执行）

### T09 既有回归

（待执行）

### T10 诚实矩阵

（待执行）

### T11 门禁基线

（待执行）

### T12 收尾

（待执行）

## 偏差清单

- D1（T00，流程）：论证目录权威源 AGENTS.md 当前阶段段未反映 M2 出口/M3 派发（0006 再现），按 0011 规则执行侧只改 demo 副本并申报，不改权威源。
- D2（T00，授权内）：protected_baseline 对 tests/helpers.py 的重算提前至 T00（而非 T11）——否则 gate 用例 12 自 T00 起即红，与 T00 出口"gate 20 项基线 PASS"矛盾；授权依据=CHANGE-PLAN-M2-B6-ADJ-v1 C4，commit 信息含变更单号。
- 其余任务无偏差（尚未执行）。
