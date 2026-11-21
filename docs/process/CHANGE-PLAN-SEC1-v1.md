# CHANGE-PLAN-SEC1-v1 — 安全整固批随批：口径变更+base v1.4+期望库边界+诚实矩阵更正

> 状态：**已批准（2026-11-21 用户亲批=期望边界两类+对抗 ≤12 条；①-⑤全部生效）**｜ 日期：2026-11-21 ｜ 提案：计划会话（SEC1 起草）
> 授权依据：外部审计两轮（docs/process/项目审计-2026-11-20/）+计划会话 2026-11-21 代码亲证+用户三拍板（立项/解析订单号/CI 修）+CONSTRAINTS §3/E8（期望/阈值/检查变更须用户亲批）+0013 课一（期望库数量边界逐 ID 对账）+底座 §3 加法演进+0003（判定铁律不许重排——修复全在执行器/编排/校验层）。

## 变更内容

1. **① 期望库变更授权（口径变更=解析订单号，用户拍板）**：expected.json 变更范围**仅限两类**——(a) intent=refund 既有用例期望（话术/审计步序/订单指向）；(b) 新增对抗用例（否定句/点名订单/重复退款/跨产品/引号/PII/shadow/回滚归因等，**≤12 条**）；执行期 RETURN 提交逐 ID 清单，**两类之外任何期望变更=停机**（超范围扩围须用户亲批——0013 课一）；EXPECTED_CASES 常量同步（60→N）。
2. **② base v1.3.0→v1.4.0**：rbac 硬拒元组加 `quote:approve`（service 主体结构性禁签发；service 白名单同步移除若有）+`base/packs/schema.py` 加严（fallback_answer 必填/fallback_status 枚举 {unresolved,escalated}/intent keywords 非空）；bump+两侧契约测试+冻结记录 v1.4 条目；**既有包合规性执行期验证，缺项补包=加法**。
3. **③ 诚实矩阵口径更正**：F-08/B05 行"重开回滚 request_id 粒度"更正为"**after_sales 归因粒度**"（closure.py 实测按 session 全删与签收口径不符——本批修复为归因粒度）；M3 补充包 SIGNOFF 历史件不改写，更正登记于 SEC1 SIGNOFF 附录（0006 历史件纪律）。
4. **④ 契约 §6 refund 例加字段**：退款审计行 tenant_id 补全（加字段合规）；team_handover/cpq_event 等既有例零改动。
5. **⑤ gate 计数不变**：SEC1 零新增 accept 脚本（对抗测试全部入 pytest 族）；gate 数维持派发基线树值；check_doc_numbers 真值联动不变。

## 语义与影响

- judge.py 判定主干零 diff（修复全在执行器/编排/校验/loader 层）——grep 判据延续；A 侧对拍全等保持。
- 检查面只增不减：审计探针→对抗测试（铁律 6 正向）；accept_shadow 去手工 UPDATE=检查严格化。
- 退款口径变更=切片 1 冻结口径的安全化修订（恒首单→解析订单号+未点名转人工）——**演示剧本退款环节在 SEC1 签收前不可演示**（SEC1 签收后解除）。

## 回归义务（批准后强制）

两侧契约测试（v1.4）+全量 pytest+gate 全项 ×2+run_eval（B）N/N ×2+审计探针全转绿复跑——随 SEC1 T01–T11 留证；期望变更逐 ID 清单与边界一致性=审计专项。

## stop_conditions

①expected.json 变更超出①边界两类 → 停机（扩围须用户亲批）；②judge.py 出现 diff → 停机（本单零授权判定层）；③两侧契约测试修后仍红 → 停机；④既有包 schema 合规缺项需删/改既有包语义（非加法补齐）→ 停机；⑤base v1.4 后 B 侧 run_eval 回归红且非期望变更两类 → 停机。
