# CHANGE-PLAN-B4-THRESHOLD-v1 — B-S4 实测值登记（C04 路径，2026-11-15）

> 状态：**approved**（B-S4 已签收；本变更单=CHANGE-PLAN-B3B4-ADJ-v1 C04 约定的阈值登记动作，登记人=计划会话）
> 依据：阈值基线表维护纪律 1（新实测走变更单，不得直接改表）；实测来源=demo/specs/b-m4-gateway/RETURN.md §四 + ADR-006 实测回填。

## C1 — 阈值基线表 #12 行更新（唯一改动）

- 原行：成本归因误差（F-02）｜≤5%（验收口径）｜mock 端点计量（B-S4）｜B-S4 出口实测｜⏸ 待切片
- 新状态：**✅ provisional（Demo mock 口径实测 2026-11-15）**
  - 实测值：**误差 0.00%**（判据 ≤5% 达标）；确定性实现下 0% 为结构性结果（报表聚合与 calls.jsonl 重算同源逐行求和）。
  - 依据：accept_gateway 检查 6 全量比对 ×2 轮 + pytest 断言 + 最终回归 cost_report ×2（合计 2 调用/106 prompt tok/34 completion tok/2 分；n 小如实登记）。
  - 附注：**Demo mock 口径，真端点误差待 key（B-S6/M0 补测）；n 小，不得对外引用为生产达标。**
- 引用纪律：报告引用本行必须带状态列（provisional），不得省略"mock 口径"。

## C2 — 无其他阈值改动

- #6 路由阈值仍 ⏸ 待 key（M0 批次 route_calibration 承担）；#11 注入拦截率仍 ⏸ 待实测（M0 批次 injection_eval 承担）——两者均在 M0 批次出口按本 C04 路径登记。
