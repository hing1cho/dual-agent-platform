# Tasks — A M3 切片

> 前置=A M2 签收 ✓（am2-signoff）+本 spec 用户批准+CHANGE-PLAN-A3-EVAL-v1 批准（用户随 spec 拍板）。TDD 红绿留证；每任务一 commit；全量 pytest 每 task 绿后再 commit（0005 规则）。

## T00 同步+前置核验
spec 四件+指令对+变更单入 demo；AGENTS 副本阶段段=A M3 执行中（**工作区权威源不动**，0011 课二）；前置核验（am2-signoff tag/端口净态/git 干净/零 key 依赖确认）；断言影响面 grep 复核（proposal 盘点逐项复核：test_factory_chat fallback 用例清单/工单表读取者/judge_lite hash 基线记录）落 EXECUTION-NOTES。commit `T00`。

## T01 合成评测集生成器（TDD）
tests/factory/test_factory_qa_eval.py（两次 diff=0/计数 30+30/expected_citations 非空=可答题/应拒答题 refused 期望/manifest synthetic+来源指针）→红；scripts/gen_factory_qa_eval.py（seed=20261119，从 parse_samples truth.json 派生）→绿；data/factory/qa_eval/ 入 git。commit `T01a/b`。

## T02 RAG 答案段+置信度（TDD）
tests/factory/test_factory_rag.py（rag_answer 答出带 citations/空 citations 转拒答/零命中拒答/低置信拒答/数字溯源失败降级拒答/CONF_FLOOR 与权重常量集中单处/judge_lite 零 diff 基线断言）→红；apps/factory/rag.py（search_factory 复用签名零改动）→绿。commit `T02a/b`。

## T03 补录工单机制（TDD）
tests/factory/test_factory_replenish.py（open 建单/同 query 幂等复用/retest 绿→resolved+resolution=retest_green/retest 仍拒→保持 open/无人工关闭出口穷举/时钟注入 created_at/resolved_at）→红；apps/factory/replenish.py+DDL+seed.py 工厂系表增补（test_seed 表集合断言严格化同步——预授权只增不减）→绿。commit `T03a/b`。

## T04 chat 接线+审计形状（TDD）
tests/factory/test_factory_chat_rag.py（fallback 态 RAG 答出=resolved+citations+审计 4 行 received→judged→retrieved→responded/拒答=refused+ticket_id+工单落库/pack 命中路径 3 行逐位不变回归/judged detail 零改动/trace 主 span 投影 4 行/responded detail 字段）→红；routers/factory.py chat 端点扩展（rag 段+retrieved 行+工单调用）→绿；**test_factory_chat.py 既有 fallback 用例断言严格化同步**（3→4 行+工单副作用，proposal 影响面预授权，方向性只增不减）。commit `T04a/b`。

## T05 A 评测 runner+指标+反向红（TDD）
tests/factory/test_run_eval_factory.py（runner 60/60/三指标计算与分母/引用判定 citation_compare 口径/两次一致断言）→红；scripts/run_eval_factory.py（--golden/--external 模式骨架+步骤 0 清场+自起自停+登录重放）→绿；亲测反向红（临时削弱 CONF_FLOOR→误拒率红→还原+hash 复位核验）；kb_map.json 冻结（种子导入映射）。commit `T05a/b`。

## T06 公开集接入（TDD；先核来源可达性）
官方页核验（CWRU 公开参数表字段稳定；不可达→S8 兜底=范围外登记并入 T08 诚实矩阵，C-MAPSS 同理）→ tests/factory/test_factory_public_eval.py（转录件头强制字段/转录件 sha256 校验/派生 20 题 diff=0/引用真值=语料 KB-ID/语料导入后可检索）→红；data/factory/external/cwru_spec.json（人工转录，缺数字留空不猜）+scripts/gen_factory_public_eval.py+语料 JSON 直存导入 seed 接线→绿；.gitignore 增 data/factory/external/raw/。commit `T06a/b/c`。

## T07 黄金集 schema+消费（TDD）
tests/factory/test_factory_eval_golden.py（schema 七列冻结/文件缺=missing/标注空=suspended 不填估计值/有标注=三态+引用比对/kappa 复用/标注方式措辞在场/A10 指针登记）→红；apps/factory/eval_golden.py+run_eval_factory --golden 接线→绿。commit `T07a/b`。

## T08 gate 27+阈值登记+文本同步
scripts/accept_a3_qa.py（EXPECTED_CHECKS=8，_accept_lib 复用，检查①–⑧见 design §6）+gate.sh run 27+G1 清单第 27 行+白名单 gate 总数行三处同步 27（check_doc_numbers 真值联动 PASS 亲测）；阈值表 #19 新行+#7 注记（变更单②授权：provisional 实测值+复冻时点=G-A60 标注后）；诚实矩阵（F-04 行 A 侧消费/FR-A04/06 行+公开集形态边界+黄金集挂起+真模型轨范围外）+路线图 A-S3 状态列+总汇 §8 A M3 段执行侧登记。commit `T08`。

## T09 终态回归+RETURN+停止
gate 27 ALL PASS ×2+run_eval_factory 60/60 ×2+run_eval（B）60/60 ×2+十一验收 11/11+accept_a3_qa 连跑两次+verify_traces+check_health files_over_400=0+grep 判据（apps/factory 零 datetime.now/零宿主域 import/judge_lite.py 对 am2-signoff 零 diff/check_deps 白名单零新增）+端口净态；RETURN.md（任务证据链+偏差登记+断言同步清单逐处）+**停止，交审计**（用户亲自派发）。commit `T09`。
