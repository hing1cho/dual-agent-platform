# Design — M3 补充任务包

## 1. 接线点（main.py chat 链）

- 插入位置：判定 resolved+intent=refund 后、metered 前（契约 §6 例外：received→judged→refund→metered/responded）。
- 调用：`execute_refund(db, order_id, amount_cents, now, initiator=principal)`（M3 已有签名，零改动）。
- 话术分支：成功=retail_aftersales 登记完成话术（去掉"演示桩"提示）；失败/幂等=转人工核对口径；超限/拦截词/低置信路径**零改动**（B-S6 铁律）。
- trace：refund step 写主 span（与 audit step 同 request_id 同序）；verify_traces 期望序列更新为含 refund 的变长序列（对账逻辑零改动，仅 fixtures/期望）。
- D1 授权：expected.json 8 条退款用例期望=新话术（D1=A 时）；run_eval 变更前后双跑留证。

## 2. escalation_reason 形状（契约 §6 加字段）

- `judged` detail（status=escalated）增 `"escalation_reason": "<拦截词|超权限|低置信|客户主动>"`——从判定链既有信号映射：block 命中→拦截词；权限上限/白名单→超权限；低置信兜底→低置信；用户显式要求转人工→客户主动。
- 映射表放 `base/dialogue/router.py` 同侧（判定逻辑归属 B-S6 交付物内**只增映射函数不碰既有判定**）；写入点在 audit log 组装处。
- 契约 §6 登记：judged 形状加字段（schema 演进合规）。

## 3. kappa CI 与引用判定（base/eval/golden.py）

- CI：正态近似 `kappa ± 1.96·SE`，SE 手写纯函数（n、po、pe 同源）；n<30 时输出"CI 仅供参考（n 小）"注记。
- 引用判定：黄金集 CSV 增可选列 `citations_truth`（分号分隔 doc_id 列表）；比对=答案 citations 与真值集合差（missing/extra）；列缺省=挂起不判。

## 4. 任务序列与门禁

- T00 文档同步（spec 四件+指令对+AGENTS demo 副本阶段段）；T01 状态机接线（TDD a/b）；T02 escalation_reason（TDD a/b）；T03 kappa CI（TDD a/b）；T04 引用判定（TDD a/b）；T05 既有回归+诚实矩阵同步（F-07/FR-B05 行 chat 接线边界句更新）；T06 RETURN。
- gate 21 项不变；manifest/protected 随任务重算；时钟注入 grep 口径维持（main.py 装配层注入豁免既有口径）。
