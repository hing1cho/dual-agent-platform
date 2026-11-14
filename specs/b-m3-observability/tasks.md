# Tasks — B M1 切片 3 任务清单（初级工程师标准）

> 执行纪律：按序执行，每任务一 commit（信息格式 `T0x: 标题`）。T01/T02/T04 强制 TDD（先红后绿，红绿证据入 RETURN.md）。
> **派发前置**：切片 2 已签收 + G1–G3 已签收 + CHANGE-PLAN-B3B4-ADJ-v1 已批准（缺任一→停止条件⑥）。
> **停止条件（任一触发即停，写报告交回，不许即兴发挥）**：① Python<3.10 或依赖装不上；② spec/design 歧义或矛盾；③ 需要改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入清单外依赖；⑥ 派发前置不满足。
> **范围纪律**：只做本清单。不引入 Langfuse、不做哈希链/告警/可视化 UI/配置端点/F-02 网关本体/A 产品/任何顺手优化。judge 判定逻辑零改动（只允许加 `hits` 返回字段）。
> 路径约定：`仓库`=论证目录/demo；任务内相对路径相对仓库根，命令从仓库根执行。

---

## T00 文档同步与基线

1. 从论证目录整份覆盖：`AGENTS.md`、`docs/`（全部，含 CHANGE-PLAN-B3B4-ADJ-v1 与契约 §6 trace 增补、开源复用清单 F-06 改判版）、`specs/b-m3-observability/` 四件、`handoffs/`（本切片一对指令）。覆盖后与论证目录 diff=0。
2. 仓库 AGENTS.md 仅改当前阶段段："**已开工。当前切片：B M1 切片 3 可观测真实化（specs/b-m3-observability/），前置（切片 2+G1–G3+变更单）已满足。执行=独立 agent，审计=新上下文，merge 与验收签字=用户。B-S4 待本切片签收后派发。**"
3. 基线自检：`bash scripts/gate.sh` 15 项全 PASS（基线不绿→停止条件⑥）。
4. commit `T00: 切片3文档同步+基线自检`。

## T01 trace 模块与 judge hits（TDD）

1. **先写** `tests/test_trace.py`：Trace 构建器——span 顺序追加、主/子 span 形状（契约 §6 C02）、flush 恰 1 行合法 JSON、answer_source 默认 rule_stand_in；judge hits——四级对抗用例：escalation 命中（"我要投诉"→hits=[escalation hit=true]，无后续层）、block 命中（"我要退这个已拆封的商品"→judge 返回 status=escalated、hits=[escalation hit=false, block hit=true keyword="拆封"]）、intent 命中（"我要退款"→hits 含 intent hit=true intent="refund"）、fallback（乱文本→fallback hit=true）。
2. 跑测试看它失败。写 `base/audit/trace.py`（design §1）；改 `apps/service/judge.py` 仅加 `hits` 返回字段（design §2，判定逻辑零改动）。
3. 转绿；**既有 test_judge.py 全部断言原样通过**（不许改既有断言）；commit `T01a: trace测试+judge hits测试（预期红）`、`T01b: trace模块+judge hits实现（转绿）`。

## T02 main.py 埋点（TDD）

1. **先写** `tests/test_trace_api.py`（helpers 起服务，禁 TestClient；tmp_path 重建种子+清空 logs/）：成功 resolved 请求→审计 3 行且恰 1 行 trace、主 span 投影=received→judged→metered、gateway 子 span 形状（C02 骨架值）；block 对抗→judge:block 子 span hit=true keyword 命中、judged intent=null、含 pack_version；无 token→401+denied 审计 1 行+denied trace 1 行；空 text 422→审计 0 行 trace 0 行。
2. 跑测试看它失败。改 `apps/service/main.py`：chat 成功路径与两条 denied 路径按 design §3 埋点；`_log_denied` 旁并列 flush；审计语义零改动。
3. 转绿；commit `T02a: 埋点测试（预期红）` / `T02b: 埋点实现（转绿）`。

## T03 trace 查询端点

1. 扩展 `tests/test_trace_api.py`：admin_1 查本租户 request_id→200 全 spans；查 tenant2 的→404 与"不存在"逐字节一致+denied 审计 1 行；viewer_1 查本租户→200（dashboard:view）；svc_after_sales_1→403；伪造 request_id 格式→404 一致响应。
2. 按 design §4 落地 `GET /api/trace/{request_id}`；转绿。
3. commit `T03: trace查询端点`。

## T04 verify_traces.py（含反向验证）

1. **先写** `tests/test_verify_traces.py`：合法 audit+trace 对→exit 0；删 1 行 trace→红且输出 request_id；改 step 序列→红；改 request_id→红；重复行→红。测试用 tmp_path 造样本，不起服务。
2. 跑测试看它失败。写 `scripts/verify_traces.py`（design §5，仅标准库，--audit/--trace 参数）。
3. 转绿；commit `T04a: 对账测试（预期红）` / `T04b: verify_traces 实现（转绿）`。

## T05 一条命令验收 accept_observability.py

1. 写 `scripts/accept_observability.py`：严格按 design §6 执行规则与 8 检查项落地；EXPECTED_CHECKS=8；步骤 0 清空 logs/（audit+trace）。
2. 连跑两次：检查项集合/计数/退出码一致（不比 request_id/ts）。
3. commit `T05: 一条命令验收（可观测）`。

## T06 既有检查回归确认（不削弱）

1. 全量 pytest + accept_skeleton 11/11 + accept_tenant 8/8 + run_eval 60/60，各连跑两次全 PASS。**任何既有断言失败→修实现不迁就（停止条件④）**；本任务零代码改动（纯回归），若确需改既有测试文件→触发停止条件③交回。
2. commit `T06: 既有检查回归确认（无改动）`（空提交仅记 evidence，或与 T07 合并 commit——二选一并入 RETURN 说明）。

## T07 retention-policy 增补

1. `docs/retention-policy.md` 增补 trace 留存条目：`logs/trace.jsonl` 与审计同口径（≥6 个月为策略承诺，Demo 无自动清理，与既有条目同措辞）。
2. commit `T07: retention-policy 增补 trace 条目`。

## T08 诚实矩阵

1. 更新 `IMPLEMENTATION_STATUS.md`：F-06 行改"已实现（Demo 薄层）"+design §9 边界逐条如实；其余行据实（F-02 行"真实化于"改 B-S4；G3 行不变）。
2. 自查：每行能在代码指出对应文件；不夸大。
3. commit `T08: 诚实矩阵更新`。

## T09 门禁基线更新（授权任务）

1. `scripts/gate.sh` 增用例 16（design §7 逐字）；`scripts/control_plane_manifest.txt` 追加 `base/audit/trace.py` 重算；`scripts/protected_baseline.txt` 重算（本切片改动文件以现状登记）。
2. `bash scripts/gate.sh` → 16 项全 PASS。
3. commit `T09: 门禁基线授权更新（用例16）`。

## T10 收尾与返回报告

1. 全量回归：gate.sh 16 项 + accept_observability 8/8 + accept_skeleton 11/11 + accept_tenant 8/8，各连跑两次一致。
2. 写 `demo/specs/b-m3-observability/RETURN.md`：每任务 {改动文件, 验证命令, 输出摘要, commit hash}；T01/T02/T04 红绿证据；accept_observability 完整输出（两次）+ 篡改反向红输出；偏差清单（没有写"无"）。
3. commit `T10: 切片3收尾+返回报告`。**停止，交回。不做 B-S4（另有指令）。**

---

## 返回格式

RETURN.md + 一段话总结：完成 T00–T10 / accept_observability 8/8 / accept_skeleton 11/11 / accept_tenant 8/8 / pytest N passed / 偏差清单。审计凭 RETURN + 仓库做两段评审。
