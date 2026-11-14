# Tasks — B M1 切片 4 任务清单（初级工程师标准）

> 执行纪律：按序执行，每任务一 commit（信息格式 `T0x: 标题`）。T02/T03/T05/T06 强制 TDD（先红后绿，红绿证据入 RETURN.md）。
> **派发前置**：B-S3 已签收（specs/b-m3-observability/SIGNOFF.md 存在且 gate.sh 16 项 PASS）。不满足→停止条件⑥。
> **停止条件（任一触发即停，写报告交回，不许即兴发挥）**：① Python<3.10 / litellm 装不上或与运行环境不兼容；② spec/design 歧义或矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入 litellm 之外的新依赖；⑥ 派发前置不满足。**裁决权注意：litellm 不可用时不得自换 One-API 或自研第二网关——那是 ADR 裁决权，交回计划会话。**
> **范围纪律**：只做本清单。判定逻辑零改动（四级铁律+judge 零触碰）；不做真模型/key 实测/阈值冻结/配置端点/计费改动/A 产品/顺手优化。**不得修改阈值基线表（实测值只入 RETURN，C04）。**
> 路径约定：`仓库`=论证目录/demo；相对路径相对仓库根，命令从仓库根执行。

---

## T00 文档同步与基线

1. 从论证目录整份覆盖：`AGENTS.md`、`docs/`（全部）、`specs/b-m4-gateway/` 四件、`handoffs/`（本切片一对指令）。覆盖后 diff=0。
2. 仓库 AGENTS.md 仅改当前阶段段："**已开工。当前切片：B M1 切片 4 模型网关真实化（specs/b-m4-gateway/），前置=B-S3 已签收。执行=独立 agent，审计=新上下文，merge 与验收签字=用户。**"
3. 基线自检：`bash scripts/gate.sh` 16 项全 PASS（不绿→停止条件⑥）。
4. `pip install litellm` 进 .venv（先装后测兼容性；装不上→停止条件①）；暂不改 requirements（T12 统一锁定）。
5. commit `T00: 切片4文档同步+基线自检`。

## T01 ADR-006 落档

1. 写 `docs/adr/ADR-006-模型网关.md`（design §6：M0 方案 §5 模板逐项；候选对比+环境事实+裁决规则命中记录；状态=已冻结 Demo 口径；真端点校准待 key 显式挂起）。
2. 实测数据标注"待 T02–T06 完成后回填"者，T10 收尾时回填实测 n/结果。
3. commit `T01: ADR-006 模型网关选型`。

## T02 mock 端点 + 调用日志（TDD）

1. **先写** `tests/test_gateway.py`（纯函数部分）：mock 端点响应形状（OpenAI 兼容、确定性 usage、含"合成演示数据"、synthetic=true）；单价表 cost_cents 计算（整数分向上取整，fast/quality 两档）。
2. 跑测试看它失败。写 `scripts/mock_model_server.py`（design §3）。
3. 转绿；commit `T02a: mock端点测试（预期红）` / `T02b: mock端点实现（转绿）`。

## T03 tenant_config + decide_chain 纯函数（TDD）

1. **先写**测试：tenant_config DDL/种子默认（两租户 rule_stand_in/mock 端点/MODEL_API_KEY/rps=5）；decide_chain 穷举——key 未设→[stand_in]（reason=key_ref_unset）、key 有+model 模式→[fast,quality,stand_in]、stand_in 模式→[]（不走链）。
2. 跑测试看它失败。扩展 `data/synthetic/seed.py`（tenant_config 表+默认行，幂等不变）与 `base/gateway/gateway.py`（decide_chain 纯函数）。
3. 转绿；test_seed 扩展断言（tenant_config 计数）一并绿；commit `T03a: 配置与降级链测试（预期红）` / `T03b: tenant_config+decide_chain 实现（转绿）`。

## T04 网关 stand_in 委托回归

1. 实现 `gateway.reply` stand_in 分支：完全委托 stub（零行为差异）；main.py 接入（读 tenant_config→reply；响应 mode 字段取实际模式）。
2. 全量 pytest + accept_skeleton 11/11 + accept_tenant 8/8 + accept_observability 8/8 全绿（本任务终点=行为零变化）。
3. commit `T04: 网关 stand_in 委托（行为零差异）`。

## T05 model 模式接入（TDD）

1. **先写**测试（server 级，helpers 起主服务+mock 子进程）：tenant_config 改 model → resolved 请求经 mock 端点（mode="model"、answer 含"合成演示数据"、calls.jsonl 1 行、trace usage/cost/model 填实）；block 命中请求仍 escalated+block_answer 且 calls 0 行；非 resolved 不调模型。
2. 跑测试看它失败。实现 `gateway.reply` model 分支（LiteLLM 懒加载、prompt=意图模板+查库字段、显式超时常量、metadata tag 三元组）；main.py trace gateway span 填实与 answer_source 联动（design §4）。
3. 转绿；commit `T05a: model模式测试（预期红）` / `T05b: model模式实现（转绿）`。

## T06 降级链与限流（TDD）

1. **先写**测试：base_url 指不存在端口→fast 败→quality 败→stand_in（degraded=true、reason="E_UPSTREAM_MODEL"、answer=规则替身）；仅 quality 可达→degraded=true reason 记 fast 失败码、答案=quality；key 未设→直接 stand_in reason=key_ref_unset；限流超 rps→429 包络、另一租户不受影响、429 无审计无 trace。
2. 跑测试看它失败。实现降级链执行与滑动窗口限流（design §2/§5）；main.py RateLimitError→429。
3. 转绿；commit `T06a: 降级限流测试（预期红）` / `T06b: 降级链+限流实现（转绿）`。

## T07 成本报表

1. 写 `scripts/cost_report.py`（design §3：仅标准库、按租户/功能聚合、表头"合成演示数据"）；tests/test_gateway.py 加断言：报表总额==calls.jsonl 重算（误差 0%）。
2. 全绿；commit `T07: 成本归因报表`。

## T08 一条命令验收 accept_gateway.py

1. 写 `scripts/accept_gateway.py`：严格按 design §7 执行规则与 8 检查项；EXPECTED_CHECKS=8；步骤 0 清空 logs/（audit/trace/calls）。
2. 连跑两次一致（不比 request_id/ts）。
3. commit `T08: 一条命令验收（网关）`。

## T09 诚实矩阵

1. 更新 `IMPLEMENTATION_STATUS.md`：F-02 行"已实现（Demo mock 口径）"+design §10 边界逐条；FR-B04 行据实；F-06 行 gateway span 填实注记。
2. 自查每行有代码对应；不夸大。
3. commit `T09: 诚实矩阵更新`。

## T10 ADR 实测回填

1. ADR-006 回填实测数据（test_gateway/accept_gateway 运行结果，带 n：用例数/归因误差值/降级路径覆盖）。
2. RETURN.md 记录成本归因实测值（供计划会话登记阈值表 #12，**不改阈值表**）。
3. commit `T10: ADR-006 实测回填`。

## T11 既有检查回归确认（不削弱）

1. 全量 pytest + accept_skeleton 11/11 + accept_tenant 8/8 + accept_observability 8/8 + run_eval 60/60，各连跑两次全 PASS。既有断言失败→修实现不迁就（停止条件④）；需改既有测试→停止条件③交回。
2. commit `T11: 既有检查回归确认（无改动）`（或与 T12 合并 commit，入 RETURN 说明）。

## T12 门禁基线更新（授权任务）

1. `requirements.txt` 补 `litellm`；`pip freeze` 重写 `requirements.lock.txt`；`scripts/gate.sh` 增用例 17（design §8 逐字）；`scripts/control_plane_manifest.txt` 追加 `base/gateway/gateway.py` 重算；`scripts/protected_baseline.txt` 重算；`scripts/check_network.py` 白名单仅追加 design §8 授权两文件（127.0.0.1 限定）；`scripts/secrets_scan_allowlist.txt` 如需加 MOCK-NO-KEY 演示值说明行（注明用途）。
2. `bash scripts/gate.sh` → 17 项全 PASS。
3. commit `T12: 门禁基线授权更新（依赖+用例17+白名单）`。

## T13 收尾与返回报告

1. 全量回归：gate.sh 17 项 + accept_gateway 8/8 + accept_observability 8/8 + accept_skeleton 11/11 + accept_tenant 8/8，各连跑两次一致。
2. 写 `demo/specs/b-m4-gateway/RETURN.md`：每任务 {改动文件, 验证命令, 输出摘要, commit hash}；T02/T03/T05/T06 红绿证据；accept_gateway 完整输出（两次）；成本归因实测值与 ADR-006 摘要；偏差清单（没有写"无"）。
3. commit `T13: 切片4收尾+返回报告`。**停止，交回。**

---

## 返回格式

RETURN.md + 一段话总结：完成 T00–T13 / accept_gateway 8/8 / accept_observability 8/8 / accept_skeleton 11/11 / accept_tenant 8/8 / pytest N passed / 成本归因实测值 / 偏差清单。审计凭 RETURN + 仓库做两段评审。
