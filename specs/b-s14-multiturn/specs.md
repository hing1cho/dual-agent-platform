# Specs — B-S14 行为规格（WHEN-THEN）

### S1 助手回复落库（护栏：历史完整）
- WHEN chat 链完成响应组装（任意判定结局）
  THEN messages 追加 role=assistant 行（text=最终答案，request_id/session 同）——**判定/计量/审计语义零改动**（messages 是业务库，审计步序不变式不受影响）。
- WHEN 同 session 第二轮请求
  THEN 历史含 user+assistant 交替行（第一轮的问与答均可见）。

### S2 窗口装配器（护栏 1/2/5：预算/硬隔离/可重放）
- WHEN assemble_window(history, budget_chars, max_turns) 被调用
  THEN 只取**同 session_id** 消息（跨会话=0，硬隔离可测）；滚动取最近 max_turns 轮且总量 ≤budget_chars（超预算从最旧丢弃）；输出带轮序号；**纯函数同输入同输出**（可重放）。
- WHEN 预算/轮数参数变化
  THEN 窗口内容确定性变化（无隐藏状态）。

### S3 模型侧多轮接线（护栏 3：判定零触碰）
- WHEN mode=model 且判定 resolved 且答复生成走 RAG/task 段
  THEN model_generate 接收窗口轮+当前问题组成的多轮 messages；**route()/judge() 签名与语义零改动**（判定只看当前 text）；安全层 escalation/block 命中路径与 L0 基线**逐位一致**（回归判据）。
- WHEN mode=rule_stand_in 或判定非 resolved
  THEN 行为零改动（多轮不触发——护栏 3"记忆只参与已 resolved 后的答复生成"）。

### S4 对照题集+真模型轨验收（护栏 6：#16 首值 provisional）
- WHEN 合成多轮对抗题集生成（≥15 条：省略实体/指代回指/正常多轮/跨会话隔离反题/安全层反题，synthetic=1+expected）
  THEN 逐条自校验可判定（题集内部一致）。
- WHEN 真模型轨实测（key 在位）
  THEN 省略实体命中上一轮实体且不重复编号；跨会话取回=0；**#16 首值=provisional（n=题数）登记阈值表**；trace judged 主 span 增 context_turns（引用轮列表，加字段合规）。

### S5 通用
- pytest 全量+gate **25 项**+run_eval 零回归 ×2（mode 缺省 rule_stand_in、单轮题集不受多轮影响——**L0 逐位一致**）+十一验收 rc=0+时钟注入 grep 维持+key 纪律（真模型轨 usage 缓存字段【厂商自报】）。
