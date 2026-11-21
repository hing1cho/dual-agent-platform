# Proposal — SEC1 安全整固批（外部审计两轮修复：退款链路/审批红线/影子真实性/健壮性）

> 日期：2026-11-21 ｜ 状态：**待批准（决策点见下）**；派发前置=**A M4-2 签收 ✓ 后**（demo 排他）+本 spec 用户批准+CHANGE-PLAN-SEC1-v1 批准
> 授权链：docs/process/项目审计-2026-11-20/ 两轮审计（ROUND1 18 条/ROUND2 20 条+EVIDENCE live 探针+DOCS-AUDIT+FRONTEND/NOT-CHECKED）+计划会话 2026-11-21 逐条代码亲证（8 条重指控全部属实，亲证记录见本文件 §亲证）+用户 2026-11-21 三拍板（立项 SEC1/Must 2 口径=解析订单号/CI 修）+铁律 7（审批分离）+F-05（数字来自成本引擎）+0003（判定铁律不许重排——修复全在执行器/编排/校验层）+0013 课一（期望库变更须亲批）。

## 为什么是这一批

外部审计在 gate 28/28+pytest 819 全绿的树上，用 live 探针查出**退款链路不安全**（否定句触发/恒退首单/重复退款）、**服务账号可签发报价**（硬拒元组缺 quote:approve）、**shadow promote 假动作**（演示高潮环节失真）、**重开回滚粒度与 M3 签收口径失真**等 Must/Should 共 30 条。计划会话 2026-11-21 只读复核：**重指控全部属实**（judge.py `_first_order` 恒首行、pack 词表含单字"退"、refund_executor 幂等仅 request_id、rbac 硬拒缺 quote:approve、shadow.py 无 UPDATE、closure.py reopen 按 session 全删、recompute 无 exists 守卫、A knowledge 端点零域守卫、seed knowledge 调用缺 FIXED_TS）。根因=**检查面盲区**（全绿≠安全）：这些路径无对抗测试。本批=修复+把每条变成回归检查（只增不减）。

## 亲证记录（2026-11-21，只读；文件:行）

Must 1（pack refund intents 含单字"退"，judge.py 四级无否定识别）✓｜Must 2（`_first_order` ORDER BY id LIMIT 1；**切片 1 冻结口径**）✓｜Must 3（refund_executor 幂等仅 request_id，L54-56）✓｜Must 8（rbac authorize 硬拒仅两动作）✓｜Must 10（recompute `open` 无守卫）✓｜Should 16（closure.py reopen `WHERE session_id=?` 全删——与 M3 补充包"request_id 粒度"签收口径矛盾）✓｜Should 20（shadow promote 无 UPDATE）✓｜seed knowledge create/publish 缺 FIXED_TS（L113-126）✓。

## 范围内（修复清单，按审计编号）

**Critical 组**：
1. Must 1 退款触发守卫：**执行器/编排层**（judge.py 零 diff 保持——判定语义不重排）；chat refund 执行前 guard=否定/疑问检测（词表进 pack，机制进控制面）+未明确动作→转人工（escalation_reason=低置信? 不对——新增 guard 拒绝语义：escalated+reason=客户主动? 执行期按包络定性，歧义停机问）；A 侧 judge_lite 同构对拍零影响（machining pack 无 refund 词）。
2. Must 2 口径变更（**用户拍板=解析订单号**）：chat 编排层解析 `SO-\d+-\d+`→存在/归属/状态校验→退该单；**未点名订单=转人工**（不执行不编造）；`_first_order` 退役；expected.json 期望变更（变更单①授权边界：仅限 intent=refund 用例+新增对抗用例 ≤12 条，执行期逐 ID 清单入 RETURN，超限停机——0013 课一）。
3. Must 3 订单级退款唯一守卫：refunds 表订单级 `duplicate`（同订单已 executed→拒绝+话术"已登记过"）+orders.status 回写+after_sales 绑定（消 after_sales_id=None）。
4. Must 8 硬拒元组加 `quote:approve`（service 主体结构性禁签发；base v1.4，变更单②）。
5. Should 20 shadow promote 真实切正式：UPDATE tenant_config.shadow_mode=0（同事务审计）+端点测试补（accept_shadow 去手工 UPDATE=检查反而严格化）。
6. Should 16 重开回滚粒度归因：按 after_sales 单关联的 request/事件回滚（修 closure.py+对账重算同口径）+**M3 签收口径失真在诚实矩阵更正登记**（"request_id 粒度"→"after_sales 归因粒度"，本批变更单③授权措辞更正）。
7. Should 11 退款/SLA 审计行 tenant_id 补全（refund_executor/handoff 调用点传租户）+export_audit 按租户过滤核验。

**Important 组**：
8. Must 4 域守卫：A/B knowledge 端点+trace 端点（A↔B 同租户跨产品 200 两条）加 platform 守卫（A=_factory_pack 语义、B=_tenant_pack）+渗透测试补（test_factory_pen 解除 knowledge 排除）。
9. Must 5 pack schema 加严：fallback_answer 必填+fallback_status 枚举校验+intent keywords 非空（base v1.4；**既有四包合规性执行期验证，缺则补包=加法**）。
10. Must 7 A RAG 出口 mask_pii（复用 base/security/mask，rag_answer 组装后调用）。
11. Must 9 FTS 标点 500：token 清洗（去 FTS5 语法字符）+OperationalError 捕获→422 包络（B/A search+A chat 三处）。
12. Must 10 statement exists 守卫（recompute/billing）。
13. Should 12 审计导出按 tenant_config.pack_id 解析（消 retail_aftersales 硬编码）+verify_export 同步。
14. Should 14 **CI 修**（用户拍板）：ci.yml 建 venv+装 requirements+freeze 与 lock 一致性断言+跑 gate.sh；check_ci 从 grep 升级为环境断言；**验收=本地逐步骤模拟 CI 通过+ci.yml 语法校验，GitHub 侧真跑=推送后人工核对（诚实登记，范围外=远端验证）**。
15. Should 15 审批状态守卫（executed/rolled_back 不可改 approved）。
16. Should 17 golden 部分预测=missing 语义（按 id 集合判缺失，三态不 KeyError）。
17. Should 18 JSON 类型校验（requirements/actual_minutes/rows/username/效期止）+孤儿 doc 事务（create_document+ext 同事务或先校验后写）。
18. seed 确定性修复：knowledge create/publish/deprecate 传 FIXED_TS（README"两次一致"声明恢复成立）。
19. 小项：quote_signature 覆盖 qty/part_no+latest_published 自然排序（v1.9<v1.10）+数字溯源词边界（"3 天"/"1 元"不误过——**仅校验器加严，不改话术**，若涉 expected 变更走变更单边界）+损坏 PDF→422+cpq 清洁度（未用 import/重复定义）。

## 范围外（禁止顺手做）

- A M4-2 在批内容零触碰（工单/团队/ROI——另一会话交付，本批在其签收树上执行）
- 多进程/并发压测、真实浏览器人工走查、移动端（范围边界声明，NOT-CHECKED 保持）
- 验收剧本文本更新（修复批后总装期统一）；B-S14/v1.1 候选
- 模型轨评测（#21 归 A M4-2）；登录失败锁定/时序枚举（生产设计登记）
- judge.py 判定顺序重排（0003 铁律；修复全在执行器/编排/校验层，judge.py 零 diff 为 grep 判据）

## 决策点（已拍板 2026-11-21，登记备查）

1. 立项 SEC1 ✓｜2. Must 2 口径=解析订单号 ✓｜3. CI 修 ✓——**无未决项，变更单批准后即刻可派（仍受 A M4-2 签收前置约束）**。

## 断言影响面盘点（0013 课二；执行 T00 复核落 EXECUTION-NOTES）

- **judge.py 零 diff 保持**（修复全在执行器/编排层——grep 判据延续；A 侧对拍测试零影响）。
- **expected.json**：Must 1/2 修复→refund 用例期望变更（话术/状态）+新增对抗用例（否定/点名/重复）——**变更单①边界：仅限 refund 类+对抗 ≤12 条，逐 ID 清单入 RETURN**；run_eval 60/60→N/N（N=60+新增），EXPECTED_CASES 常量同步。
- **base v1.3.0→v1.4.0**（变更单②）：rbac 硬拒元组加值+packs/schema.py 加严→tests/contract+test_rbac 穷举+test_consumer_a/b+冻结记录+manifest；**既有包合规性验证**（retail/machining/digital3c；maintenance 归 A M4-2 树）。
- **closure.py 回滚粒度改** → accept_closure 检查 5+test_closure 穷举严格化+**对账重算同口径改**（recompute exclude 逻辑）+**M3 签收口径措辞更正**（诚实矩阵 F-08/B05 行，变更单③）。
- **refund_executor/orders** → test_refund族+accept_closure+审计形状（tenant_id 补全=审计行 detail 扩字段，契约 §6 refund 例加字段=加字段合规）。
- **shadow.py** → accept_shadow 检查去手工 UPDATE=**检查严格化**+test_shadow 端点测试补。
- **knowledge/trace 域守卫** → test_factory_pen（解除 knowledge 排除=加测）+test_pen_test_tenant 扩。
- **schema 加严** → test_pack schema 用例+错包反题；search 转义 → test_knowledge/test_factory_search 反题；mask → test_rag 加 PII 断言；golden → test_golden 部分预测用例；seed FIXED_TS → test_seed diff=0 断言加严。
- **CI** → ci.yml 重写+check_ci 升级（protected 登记）；gate.sh 不动（29+ 项=当时树）。
- **gate 计数**：SEC1 不新增 accept 脚本（回归义务=既有 gate+新对抗测试入 pytest）；gate 数不变（当时树值），check_doc_numbers 真值联动不变。

## 出口判据

1. 审计 Must 1-10 逐条修复+对抗测试（每条至少 1 反题，清单入 RETURN 逐 ID）+live 探针复跑全转绿（否定句/点名订单/重复退款/跨产品/引号/PII/shadow 状态/回滚粒度——审计同款探针=验收命令）。
2. 期望库变更逐 ID 清单+数量在变更单①边界内；run_eval（B）N/N ×2 全绿。
3. 既有全绿：pytest 全量+gate 全项 ×2+十一验收+accept 家族+grep 三条+judge.py/judge_lite 对拍零影响证明（machining pack 全等测试仍绿）。
4. CI：本地逐步骤模拟 PASS+check_ci 升级+ci.yml 语法校验（GitHub 真跑=登记待推送核对）。
5. 诚实矩阵更正（F-08/B05 回滚粒度措辞+F-07 维持库级边界）+M3 补充包口径失真在 SIGNOFF 附录登记（不改历史件，变更单③）。
6. 每任务一 commit+RETURN+**停止交审计**。
