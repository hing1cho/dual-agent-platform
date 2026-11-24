"""窗口装配器（B-S14 T02，specs/b-s14-multiturn design §2）：短期多轮上下文
L1 的纯函数装配层。

口径（design §2+specs.md S2；轮粒度=用户 2026-11-24 拍板 A：一问一答=一轮）：
- 只取同 session_id 消息（硬隔离可测：跨会话取回=0）；
- 按 (created_at, id) 稳定排序（无时钟依赖，确定性可重放——护栏 5 纯函数）；
- 一问一答=一轮：user 行开启新轮，其后连续 assistant 行属同轮；连续 user 行
  （无 assistant 回复）各自成新轮；
- 滚动取最近 max_turns 轮；累计字符（口径=窗口内全部 text 长度和，role/turn_seq
  不计）超 budget_chars 从最旧**整轮**丢弃；最新一轮自身超预算 → 窗口空（预算
  红线优先=永不超预算，确定性口径）；
- turn_seq=会话内轮序号（1 起，截断后不重编号，供 trace context_turns 引用轮
  /F-06「本轮引用了哪几轮」）；
- 输出 [{turn_seq, role, text}]（扁平时序）。

判定链路（route/judge/safety）零依赖本模块——记忆只参与已 resolved 后的答复
生成（护栏 3）。
"""
from __future__ import annotations

from base.security.mask import mask_pii


def assemble_window(history: list, session_id: str, budget_chars: int = 4000,
                    max_turns: int = 6) -> list:
    """装配同 session 多轮窗口（纯函数：同输入同输出，无隐藏状态）。"""
    if budget_chars <= 0 or max_turns <= 0:
        return []
    rows = [h for h in (history or [])
            if h.get("session_id") == session_id]
    if not rows:
        return []
    rows.sort(key=lambda h: (h.get("created_at") or "", h.get("id") or 0))

    # 标轮：user 行开启新轮；行属于当前轮（turn_seq=会话内轮序号）
    seq = 0
    tagged = []
    for h in rows:
        if h.get("role") == "user" or seq == 0:
            seq += 1
        tagged.append((seq, h))

    # 分轮取最近 max_turns 轮（轮内保时序）
    turn_ids = sorted({s for s, _ in tagged})
    keep_ids = set(turn_ids[-max_turns:])
    selected = [(s, h) for s, h in tagged if s in keep_ids]

    # 预算：从最旧整轮丢弃，直至 ≤budget_chars（text 长度和口径）
    by_turn = {}
    for s, h in selected:
        by_turn.setdefault(s, []).append(h)
    kept_ids = sorted(by_turn)
    total = sum(len(h.get("text") or "")
                for s in kept_ids for h in by_turn[s])
    while kept_ids and total > budget_chars:
        total -= sum(len(h.get("text") or "") for h in by_turn[kept_ids[0]])
        kept_ids = kept_ids[1:]
    if not kept_ids:
        return []

    # F-1 隐私护栏 4（b14-audit-fix T1 / AUDIT Important-1）：历史轮 text 复用
    # F-05 mask_pii 出口脱敏后再进窗口（原文不进模型 messages）；预算 total/while
    # 两处仍按原文长度计算（脱敏后变短=更保守，不重算窗口/不改轮次语义）。
    out = []
    for s in kept_ids:
        for h in by_turn[s]:
            masked, _hits = mask_pii(h.get("text") or "")
            out.append({"turn_seq": s, "role": h.get("role"),
                        "text": masked})
    return out
