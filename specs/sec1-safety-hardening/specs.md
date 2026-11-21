# Specs — SEC1 行为规格（WHEN-THEN）

> 审计第一段逐条核验本文件。**judge.py 判定主干零 diff**（grep 判据对派发基线 tag）；修复全部在执行器/编排/校验/loader 层；判定顺序铁律零触碰。

## S1 退款执行守卫（Must 1；执行器/编排层）

- WHEN chat 判定 intent=refund 进入执行前置 guard（routers/chat.py D9 接线处）
  THEN guard 三检：①**否定/疑问检测**（pack 内新增 `refund_guard` 词表：不要/别/先不/取消/吗/？等——词进包、机制进控制面，0003）命中→**不执行退款**，转人工（escalated+escalation_reason=低置信? 否——reason 按既有四类映射，无法归类=客户主动缺省+warn，契约 §6 语义不变）；②**订单号解析**（S2）失败且未点名→转人工；③通过→进执行器。
- WHEN 任意输入触发 guard 拒绝
  THEN 零退款写路径（refunds/orders 零新写）+审计/trace 如实（judged→escalated 正常链）；`"我不要退款"`/`"能退吗？"`/`"后退一步"` 反题=零 refunds 新行（对抗测试）。
- WHEN machining pack（A 侧）输入
  THEN guard 零影响（无 refund intent）；judge_lite 对拍测试仍全等（judge.py 零 diff 证明）。

## S2 订单号解析口径（Must 2；**用户拍板=解析订单号**，口径变更）

- WHEN refund 请求文本含 `SO-\d+-\d+` 形态订单号
  THEN 解析→校验订单存在+归属本租户+状态可退→退**该订单**；不存在/跨租户→转人工（存在性不泄漏包络），不编造。
- WHEN 文本未含订单号
  THEN **转人工**（明确动作不明晰不执行——宁可转人工；`_first_order` 恒首行语义退役并从 judge.py 删除引用路径）。
- WHEN 期望库
  THEN refund 类用例期望同步（变更单①边界）+新增对抗用例（点名订单 SO-1-005 退 SO-1-005/未点名转人工/否定句转人工）逐 ID 清单入 RETURN。

## S3 订单级退款唯一守卫（Must 3；base/orders/refund_executor.py）

- WHEN 同订单已有 executed 退款行、新请求再次退款
  THEN 返回 duplicate+话术"该订单退款已登记过"（幂等语义从 request 级扩为 **request 级 ∧ 订单级**双重）+orders.status 回写 refunded+refunds.after_sales_id 绑定售后单（消 None）。
- WHEN 半途失败
  THEN 既有 rolled_back/disputed 语义不变；对账重算口径同步（误差 0 判据保持）。

## S4 服务账号禁签发（Must 8；base v1.4）

- WHEN `authorize(service, "quote:approve")`
  THEN **False**（硬拒元组加值：admin:approve/shadow:promote/quote:approve——铁律 7 结构性保证）；user 路径矩阵不变；两侧契约测试+test_rbac 穷举同步；`base/__version__`="1.4.0"（变更单②）。

## S5 shadow promote 真实切正式（Should 20）

- WHEN POST /api/shadow/promote（前置校验不变：报告存在+达标+RBAC）
  THEN **同事务** UPDATE tenant_config SET shadow_mode=0 +审计 shadow_promoted（既有形状）；promote 后 chat 链路真实脱离影子（零 shadow 标注/正常计量）；accept_shadow **去手工 UPDATE**（检查严格化=先写审计库态后断言真实 mode）+端点测试补（test_shadow）。

## S6 重开回滚粒度归因（Should 16；含签收口径更正）

- WHEN 售后单 reopen
  THEN 回滚范围=**该 after_sales 单归因的计费事件**（refunds/billable_events 按 request↔after_sales 关联，非整 session 全删）；对账重算（recompute exclude）同口径改；误差 0 判据保持；穷举测试同步（同 session 两单独立重开=只回滚对应单——审计反题转正测）。
- WHEN 诚实矩阵
  THEN "request_id 粒度"措辞所在行更正为"after_sales 归因粒度"（变更单③；审计亲证唯一出现处=IMPLEMENTATION_STATUS.md F-07 行——本行引用经 Minor-2 对齐；M3 补充包 SIGNOFF 不改写历史件，更正登记于本批 SIGNOFF 附录）。

## S7 域守卫（Must 4 + ROUND1 Should 14；铁律 5 邻域）

- WHEN B 主体调 A 端点（/factory/api/knowledge/*、/factory/api/trace、/factory/api/workorders 等）或 A 主体调 B 端点（/api/knowledge/* 等）
  THEN 404 E_CROSS_TENANT 逐字节（域归属守卫：A 侧 pack 域校验语义复用 D-A1；B 侧同构）——同租户跨产品也不可达；trace 端点同守卫（A M1 chat 域守卫模式推广）。
- WHEN 渗透测试
  THEN test_factory_pen 解除 knowledge/trace 排除（**加测**）+test_pen_test_tenant 扩双向用例。

## S8 pack schema 加严（Must 5；base v1.4）

- WHEN validate_pack 执行
  THEN 新增校验：fallback_answer 必填非空+fallback_status ∈ {unresolved, escalated}（**resolved 禁用**——防误计费）+每 intent keywords 非空；违例报首个字段拒载（既有语义）。
- WHEN 既有包（retail/machining/digital3c/maintenance）
  THEN 全部合规性验证亲测（缺则补包=加法，不削检查）；反题=缺 fallback/非法 status/空 keywords 三例拒载。

## S9 A RAG 出口脱敏（Must 7；F-05 A 侧补齐）

- WHEN rag_answer 答案组装完成（答出路径）
  THEN 出口过 `base.security.mask`（四模式，B finalize 同款语义）——PII 反题（含手机号 chunk→答案脱敏）入对抗测试；rule/model 双轨同罩。

## S10 健壮性组（Must 9/10+小项）

- WHEN 查询含 FTS5 语法字符（`"`/括号等）
  THEN token 清洗（去语法字符）+OperationalError 捕获→422 E_VALIDATION 包络（B search/A search/A chat 三处同修）；反题 q=`"` 全链 422 非 500。
- WHEN 审计文件不存在（fresh 部署）调对账单
  THEN exists 守卫→空报表 200（非 500）。
- WHEN 退款/SLA 审计行
  THEN tenant_id 必填（调用点补传）；export_audit 按租户过滤含这些行+verify_export 多包解析（S12 合并：pack_id 从 tenant_config 解析，消硬编码）。
- WHEN JSON 字段类型错误（requirements={}、actual_minutes=[]、rows=["x"]、username 非 str、效期止=[]）
  THEN 422 E_VALIDATION 写库前校验+**零半写入**（孤儿 doc 反题=ext 失败则 doc 回滚）。
- WHEN seed 两次执行
  THEN knowledge_docs.created_at/updated_at=FIXED_TS 恒定（README"两次一致"恢复成立；diff=0 断言加严进 test_seed）。
- WHEN quote 签名/版本排序
  THEN signature 覆盖 qty/part_no（变更即失效语义完整）+latest_published 自然排序（v1.9<v1.10）。
- WHEN 数字溯源
  THEN 校验器词边界加严（"3 天"/"1 元"不再裸通过；**仅校验器**，话术零改动，涉期望变更走变更单①边界）。

## S11 CI 修（Should 14；用户拍板）

- WHEN `.github/workflows/ci.yml` 执行（语义）
  THEN 步骤=checkout→setup-python（3.12，契约下限之上）→`python -m venv .venv`→`.venv/bin/pip install -r requirements.txt`→**freeze 与 requirements.lock.txt diff 为空**（漂移即红）→`bash scripts/gate.sh`；check_ci 从 grep 升级=环境断言（venv 在/lock 一致/gate 可执行）。
- WHEN 验收
  THEN 本地逐步骤模拟 CI 通过（shell 逐条）+ci.yml YAML 语法校验+check_ci PASS；**GitHub 侧真跑=推送后人工核对（范围外，诚实登记）**。

## S12 对抗测试与 gate 扩面义务（全批红线）

- WHEN 任一 S1–S11 修复完成
  THEN 至少 1 条对抗/反题测试（审计探针=验收命令：否定句零退款/点名订单退对单/重复退款 duplicate/跨产品 404/引号 422/PII 脱敏/shadow 真实 mode/回滚归因/部分预测 missing/类型 422/seed diff=0）——清单逐 ID 入 RETURN；**测试/检查只增不减**（0013 课二+铁律 6）。
- WHEN 全量回归
  THEN pytest 全量（含 A M4-2 新族——本批在其签收树上）+gate 全项 ×2+run_eval（B）N/N ×2（N=60+对抗新增，EXPECTED_CASES 同步）+run_eval_factory 60/60 ×2 零回归+十一验收+grep 三条+**judge.py 对派发基线零 diff**+judge_lite 对拍全等+check_doc_numbers 真值联动（当时树值）。
