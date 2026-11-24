# Design — B-S14 技术设计

> 依赖白名单：零新增（jieba 既有；真模型轨走既有 litellm/deepseek 通路+转发器先例）。护栏 3 铁律：route/judge/safety 签名与语义零改动。

## 1. 助手落库（routers/chat.py 落库段）

响应组装后（计量/落库段）：messages INSERT role=assistant, text=最终 answer（finalize 后），request_id/session 同，created_at=clock.now()（装配层取钟既有口径）。判据：任意判定结局均落库（resolved/escalated/unresolved/shadow 全落——shadow 的 assistant 行=影子建议文本）。

## 2. 窗口装配器（base/dialogue/window.py 新模块，纯函数）

`assemble_window(history: list[dict], session_id: str, budget_chars: int = 4000, max_turns: int = 6) -> list[dict]`：
- 过滤同 session_id（硬隔离）；按 created_at+id 稳定排序；取最近 max_turns 轮；累计字符超 budget 从最旧丢弃；输出 [{turn_seq, role, text}]（turn_seq=会话内序号，供 trace 引用轮）。
- 无时钟依赖（排序确定性）；**护栏 5=纯函数可重放**（同输入同输出测试）。

## 3. 多轮接线（chat_segments 答复生成段）

- model_generate 增可选 `history: list | None = None`：None=既有单条 user 行为逐字；非 None=messages=[...窗口轮, 当前 user]（role 交替）。
- 注入点：chat_segments._rag_segment（mode=model 分支）装配窗口传入；**判定段（route/judge/safety）零触碰**。
- trace：judged 主 span detail 增 `context_turns=[轮序号]`（仅 mode=model+resolved+窗口非空；契约 §6 judged 条件字段扩展=加字段合规，base_schema 同步）。

## 4. 对照题集（data/eval/multiturn_cases.json）

≥15 条×schema {case_id:"c-mt-###", session_id:"sess-mt-###", turns:[{role,text}...], final_text, expected:{entity_hit:bool, no_repeat:bool}, synthetic:1}；反题=跨会话同实体（隔离）+block 词多轮（安全层逐位）。生成器 scripts/gen_multiturn_cases.py（--source rules|model 双路，D1 先例沿用；rules 可复现）。#16 首值=真模型轨 run 命中率（n=题数）。

## 5. 测试策略与验收

- TDD：窗口（隔离/预算/轮数/确定性）、落库（四结局全落）、多轮接线（mode 门控/L0 逐位一致/判定签名不变）、跨会话=0、context_turns 形状、题集自校验。
- 真模型轨：mock 不可测实体命中→DeepSeek 实测（key 钥匙串+转发器先例）；#16 provisional 登记。
- L0 逐位一致回归：rule_stand_in 全量（gate 25+run_eval）+安全层反题（多轮+block 词→escalated 逐字不变）。

## 6. 任务序列

T00 同步+前置（REF1 签收 ✓+key 预检）；T01 助手落库（TDD）；T02 窗口装配器（TDD）；T03 多轮接线+trace（TDD）；T04 对照题集+自校验；T05 真模型轨验收+#16 首值登记；T06 文本同步（诚实矩阵 FR-B03/04 边界行"多轮未做"→已实现 Demo 口径+阈值 #16 provisional+总汇）+终态回归 ×2+RETURN+停止交审计。
