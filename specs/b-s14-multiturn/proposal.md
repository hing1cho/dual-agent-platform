# Proposal — B-S14 切片：短期多轮上下文（L1）

> 日期：2026-11-19 ｜ 状态：spec 起草完成；**派发前置=REF1 签收 ✓（routers/chat.py 终态=T10 已冻结，T11–T13 不触 chat 结构，起草前置实际已满足）+key 在位（真模型轨验收需要，钥匙串在位余额 ¥5.59）**
> 授权链：CHANGE-PLAN-B14-L1-v1（D12=A 立项裁定，权威源=记忆策略 ADR ③：§3 做L1不做L2/§4 七护栏/§5.5 窗口）+路线图 B-S14 行（2026-11-18 P0 登记）+阈值表 #16 行（⏸ 已登记）。

## 为什么是"补规划内缺口"

外部审计 AUD-18：裁决已做、承接物为零（无切片号/无 spec/无阈值行——前两项已补，本 spec=第三件）；地基三步实测定案：①messages 表已建但**助手回复 0 落库**（全仓唯一 INSERT role=user）②写了没人读（无任何回读上下文路径）③模型侧 messages 恒为 system+单条 user。本切片=把"会话续接"从 session_id 续接升级为内容续接。

## 范围

1. **助手回复落库**：chat 链响应组装后写 messages(role=assistant, text=最终答案, request_id 同)——历史从此完整。
2. **窗口装配器**（base/dialogue/window.py 纯函数）：同 session 历史滚动窗口（最近 k 轮+字符预算截断），输出带轮序号（可审计"引用了哪几轮"）；**跨会话取回=0**（只收同 session_id，硬隔离可测）；确定性可重放（同输入同输出，护栏 5）。
3. **模型侧多轮接线**：model_generate 增可选 `history` 参数（messages 数组=窗口轮+当前 user）；**注入点=已 resolved 的 RAG/task 答复生成段**（mode=model 时）；判定链路（route/judge/safety）签名与语义零改动——上下文不进判定（护栏 3）。
4. **对照题集**：合成多轮对抗题集 ≥15 条（省略实体/指代回指/正常多轮/跨会话隔离反题/安全层反题），synthetic=1+逐题 expected。
5. **真模型轨验收**（key 在位）：DeepSeek 实测省略实体命中+**阈值 #16 首值 provisional**（n=题数）+trace judged 主 span 增 `context_turns`（加字段合规）。

## 范围外

L2 长期记忆（③ §3 永不做，§5 触发条件才重议）；流式；摘要压缩的模型化实现（demo=规则截断）；判定链路多轮化（违护栏 3）；CSAT。

## 断言影响面盘点（0013 课二）

- model_generate 加参 → test_gateway/test_gateway_model 调用族等价迁移（加参缺省零改动，既有用例逐字保留）。
- chat 落库段加 assistant 行 → test_* 中 messages 计数断言族（accept_skeleton n_msgs、test_middleware 等）**逐处盘点**：assistant 行使 messages 计数+1 → 计数断言随行为更新（严格化，授权=本 spec）；跨会话/存在性断言零改动。
- judged 主 span detail 加 context_turns → test_trace_api judged detail 键集断言更新（条件字段：仅多轮生效时携带——缺省路径零改动）。
- 阈值表 #16 行已登记（不改）；SIMLIB/对账/发布闸不受影响（messages 落库不改审计步序——**审计"恰 3 行/4 行"不变式不受影响**：messages 是业务库非审计）。
- REF1 手术纪律沿用：每步全量绿再 commit。
