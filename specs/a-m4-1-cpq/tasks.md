# Tasks — A M4-1 批次

> 前置=A M3 签收 ✓（a-m3-signoff）+本 spec 用户批准+**CHANGE-PLAN-A4-CPQ-v1 批准（proposed 待批——用户 2026-11-20 拍板"先看正文再批"，派发前须亲批）**。TDD 红绿留证；每任务一 commit；红转绿后全量 pytest 再 commit（0005 规则）；check_protected/check_control_plane 每 commit 当 lint（A M3 自省②）。

## T00 同步+前置核验
spec 四件+指令对+变更单入 demo；AGENTS 副本阶段段=A M4-1 执行中（**工作区权威源不动**，0011 课二）；前置核验（a-m3-signoff tag/git 干净/端口净态/零 key 依赖确认）；断言影响面 grep 复核（proposal A–F 组逐项复核落 EXECUTION-NOTES：零计量断言族逐行清单/`tables ==` 逐处/protected+manifest 基线记录/RAG_STEPS 消费面）。commit `T00`。

## T01 费率卡对象+本体 DDL+种子（TDD）
tests/factory/test_factory_ratecard.py（v1.0 published 参数逐字 10 项断言/v1.1 draft 利润 0.26 其余同 v1.0/publish draft→published/已 published=422/不存在 404 存在性不泄漏/latest_published 语义/版本链追加不改写/时钟注入）→红；apps/factory/ratecard.py+DDL（design §2）→绿；seed.py FACTORY_SCHEMA 增补 CPQ 表族+费率卡种子装载（**表集合断言严格化同步**：test_factory_rbac L141/test_factory_import L274 精确集合+新表族——T01 预授权只增不减；test_seed 表集合复核）。commit `T01a/b`。

## T02 五层成本引擎（TDD）
tests/factory/test_factory_costing.py（手算 fixture 三组逐层全等/整数分 cents 单点/Decimal 无 float 漂移/外协 1.08/良率÷0.98/季节+重复因子/缺设备材料 fail closed/负数量 422 语义/层名与 refs 字段形状）→红；apps/factory/costing.py（公式=specs S3 冻结逐字）→绿。commit `T02a/b`。

## T03 快估四档（TDD）
tests/factory/test_factory_quick.py（档位四值判定边界 5000g/3 道磨削外协/易档=五层合计×2.5+快估标注/难档=None→refused 不给假数/快估不进签发断言=快估输出无 layers 无签名）→红；costing.py 档位函数+quick_estimate→绿。commit `T03a/b`。

## T04 CPQ 生成器（TDD）
tests/factory/test_factory_cpq_gen.py（两次 diff=0/数量逐 ID 点数 40+20（0013 课一）/本体行数 manifest 对账/历史报价独立真值算式 vs 引擎重算逐层全等/应拒单 part_no 不在本体/难档单构成/manifest synthetic+seed 指针）→红；scripts/gen_factory_cpq_data.py（seed=20261120，内嵌独立算式）→绿；data/factory/cpq/ 入 git。commit `T04a/b`。

## T05 报价对象+状态机+签名（TDD）
tests/factory/test_factory_quotes.py（状态穷举 draft→issued/issued→任何=IllegalTransition/draft 未知事件拒/签名 canonical 重算一致/篡改 layer 金额→signature_mismatch/verify 三态+not_issued/outcome UPSERT 覆盖/时钟注入 issued_at）→红；apps/factory/quotes.py（reducer 纯函数+审批绑定校验+签名验签）→绿。commit `T05a/b`。

## T06 base v1.2.0（TDD；变更单③授权）
tests/contract/test_base_version.py 断言 1.1.0→1.2.0+docstring 追加 v1.2.0 记录→红；base/tenants/rbac.py（approver 行+quote:approve/knowledge_engineer 行+quote:write+注释行 A M4-1 授权链；**B 三角色行零 diff**）+base/billing/meter.py（BILLABLE_EVENT_TYPES=("resolution","quote_issued") 白名单；BILLABLE_EVENT_TYPE 单值常量保留）+base/__init__.py __version__=1.2.0→绿；两侧消费者契约测试 PASS+test_meter B 语义零回归亲测。commit `T06a/b`。

## T07 CPQ 端点+审计行+解释页（TDD）
tests/factory/test_factory_cpq_api.py（端点×RBAC 四向矩阵/询盘建单 INQ- ID/匹配失败 422 process_match_failed 拒答不编造/草稿五层明细+latest_published/issue 双重防线=权限 403+自批 403+denied 1 行/issue 审计恰 2 行 cpq_event→metered(quote_issued)/重复 issue 422 幂等/publish 审计 1 行/outcome UPSERT+审计 1 行/解释页逐层下钻字段+历史报价引用+HTML 合成标注/跨租户 404 逐字节/cpq_event detail 形状逐字）→红；apps/factory/routers/cpq.py（main.py 装配 include）+quotes 端点审计接线→绿；manifest/protected 新文件登记+重算（最小插入）。commit `T07a/b/c`。

## T08 chat 计量接线+断言族严格化同步（TDD）
tests/factory/test_factory_metering.py（pack resolved→metered(resolution) 恰 3 行+billable True/RAG 答出 4 行收尾 metered/escalated+unresolved+denied 恒无 metered 逐位不变/metered detail 形状逐字/billable_events 行数==审计 metered 行数按 event_type）→红；routers/factory.py 计量段+widget 文案+docstring→绿；**既有断言族严格化同步**（proposal 影响面 A 组逐处：test_factory_chat/test_factory_chat_rag/test_factory_observability 反转/test_run_eval_factory fixtures——方向性只增不减，每处注明变更单②授权链）；apps/factory/recompute.py 同构独立实现+对拍 B recompute 全等测试。commit `T08a/b/c`。

## T09 runner 步序分支 sync（TDD）
tests/factory/test_run_eval_factory.py 更新（answered→[received,judged,retrieved,metered]/refused→[received,judged,retrieved,responded] fixtures+步序期望分支）→红；scripts/eval_factory_metrics.py（RAG_STEPS→answered/refused 双常量+compare_case 按 expected_status 分支）+scripts/run_eval_factory.py docstring→绿；runner 60/60 ×2 亲测+三指标不变（#19 分母）。commit `T09a/b`。

## T10 gate 28+accept_a4_cpq+文本同步
scripts/accept_a4_cpq.py（EXPECTED_CHECKS=9，检查①–⑨=design §8）+gate.sh run 28+G1 清单第 28 行+demo 白名单 gate 总数行同步 28（check_doc_numbers 真值⑤=28 联动 PASS 亲测）；阈值表 demo 副本 #13 行补 A 侧对账实测注记（变更单⑤授权：双 event_type 误差 0，带 n）；诚实矩阵（F-07 行 A 侧消费/F-08 行 A 侧消费/FR-A05 行/FR-A07 边界+影子不接线+快估标注+签名 Demo 口径）+契约 §6 第 11 例 cpq_event 登记（demo 副本，文本=变更单§4 逐字）+demo AGENTS 副本阶段段。commit `T10`。

## T11 终态回归+RETURN+停止
gate 28 ALL PASS ×2+accept_a4_cpq 连跑两次+run_eval_factory 60/60 ×2+run_eval（B）60/60 ×2+十一验收 11/11+pytest 全量+verify_traces（**置于 run_eval_factory 清场重放之后**，0013 课三取证序列）+check_health files_over_400=0+grep 判据（apps/factory 零 datetime.now/零宿主域 import/judge_lite 对 a-m3-signoff 零 diff/pack 零 diff/B 三角色矩阵零 diff/check_deps 白名单零新增/check_doc_numbers=28）+反向红亲测（meter 白名单临时剔除 quote_issued→签发对账红→还原+hash 复位核验）+端口净态；RETURN.md（任务证据链+偏差登记+断言同步清单逐处）+**停止，交审计**（用户亲自派发）。commit `T11`。
