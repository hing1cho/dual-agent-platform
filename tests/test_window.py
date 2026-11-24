"""B-S14 T02 窗口装配器（单元级，纯函数）：隔离/预算/轮数/确定性/轮序号。

授权链=CHANGE-PLAN-B14-L1-v1+specs/b-s14-multiturn specs.md S2/design §2/tasks T02。
轮粒度口径（用户 2026-11-24 拍板=A）：一问一答=一轮（user 行开启新轮，其后 assistant
行属同轮）；窗口按轮取最近 max_turns 轮，超预算整轮从最旧丢弃；turn_seq=会话内
轮序号（截断后不重编号，供 trace 引用轮/F-06）。
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.dialogue.window import assemble_window  # noqa: E402


def _h(i, sid, role, text, created_at):
    return {"id": i, "session_id": sid, "role": role, "text": text,
            "created_at": created_at}


def _hist_a(n=3, sid="sess-a", prefix="问", reply="答"):
    """sess-a 的 n 轮标准交替历史（id 与时间均递增）。"""
    rows = []
    i = 0
    for t in range(1, n + 1):
        i += 1
        rows.append(_h(i, sid, "user", f"{prefix}{t}",
                       f"2026-11-20T10:00:{t:02d}"))
        i += 1
        rows.append(_h(i, sid, "assistant", f"{reply}{t}",
                       f"2026-11-20T10:00:{t:02d}"))
    return rows


# ============ S2 隔离：只取同 session（跨会话=0） ============

def test_same_session_only_cross_session_zero():
    hist = _hist_a(2) + [
        _h(99, "sess-b", "user", "他 session 的问题", "2026-11-20T10:05:00"),
        _h(100, "sess-b", "assistant", "他 session 的回答", "2026-11-20T10:05:01"),
    ]
    out = assemble_window(hist, "sess-a", budget_chars=4000, max_turns=6)
    assert out, "同 session 历史应装配非空窗口"
    assert all(o["text"] not in ("他 session 的问题", "他 session 的回答")
               for o in out)
    assert len(out) == 4  # sess-a 恰 2 轮=4 条


def test_empty_history_returns_empty():
    assert assemble_window([], "sess-a") == []


def test_only_cross_session_returns_empty():
    """跨会话反题：目标 session 无任何行 → 窗口空（硬隔离可测）。"""
    hist = _hist_a(2, sid="sess-b")
    assert assemble_window(hist, "sess-a") == []


# ============ S2 轮数与轮序号 ============

def test_max_turns_keeps_latest_turns():
    out = assemble_window(_hist_a(5), "sess-a", budget_chars=10**6, max_turns=2)
    assert [o["turn_seq"] for o in out] == [4, 4, 5, 5]
    assert [o["text"] for o in out] == ["问4", "答4", "问5", "答5"]


def test_turn_seq_is_session_absolute_not_renumbered():
    """turn_seq=会话内轮序号，截断后不重编号（F-06 引用轮可审计）。"""
    out = assemble_window(_hist_a(5), "sess-a", budget_chars=10**6, max_turns=1)
    assert [o["turn_seq"] for o in out] == [5, 5]


def test_user_user_consecutive_starts_new_turn():
    """连续 user 行（无 assistant 回复）各自成新轮（防御形态）。"""
    rows = [
        _h(1, "sess-a", "user", "问1", "2026-11-20T10:00:01"),
        _h(2, "sess-a", "user", "问2", "2026-11-20T10:00:02"),
        _h(3, "sess-a", "assistant", "答2", "2026-11-20T10:00:03"),
    ]
    out = assemble_window(rows, "sess-a", budget_chars=10**6, max_turns=6)
    assert [o["turn_seq"] for o in out] == [1, 2, 2]


# ============ S2 预算：超预算从最旧丢弃（整轮） ============

def test_budget_drops_oldest_turns():
    hist = _hist_a(3)  # 每轮 2 字符×2 条
    out = assemble_window(hist, "sess-a", budget_chars=4, max_turns=6)
    # 预算 4 字符=恰装下最后 1 轮（问3+答3）
    assert [o["turn_seq"] for o in out] == [3, 3]


def test_budget_zero_returns_empty():
    assert assemble_window(_hist_a(3), "sess-a", budget_chars=0) == []


def test_single_turn_over_budget_returns_empty():
    """最新一轮即超预算 → 窗口空（预算红线优先，确定性口径见 window.py 头注）。"""
    rows = [_h(1, "sess-a", "user", "很长很长很长的输入",
               "2026-11-20T10:00:01"),
            _h(2, "sess-a", "assistant", "答", "2026-11-20T10:00:02")]
    assert assemble_window(rows, "sess-a", budget_chars=4) == []


# ============ S2 确定性：纯函数同输入同输出 ============

def test_pure_function_replay_identical():
    hist = _hist_a(4)
    a = assemble_window(hist, "sess-a", budget_chars=100, max_turns=3)
    b = assemble_window(hist, "sess-a", budget_chars=100, max_turns=3)
    assert a == b and a


def test_no_hidden_state_between_calls():
    """预算/轮数参数变化 → 输出确定性变化（无隐藏状态）。"""
    hist = _hist_a(5)
    small = assemble_window(hist, "sess-a", budget_chars=10**6, max_turns=1)
    big = assemble_window(hist, "sess-a", budget_chars=10**6, max_turns=5)
    assert len(big) > len(small)


def test_sort_stable_by_created_at_then_id():
    """排序键=(created_at, id) 稳定；同秒乱序 id 仍确定。"""
    rows = [
        _h(2, "sess-a", "assistant", "答1", "2026-11-20T10:00:01"),
        _h(1, "sess-a", "user", "问1", "2026-11-20T10:00:01"),
    ]
    out = assemble_window(rows, "sess-a", budget_chars=10**6, max_turns=6)
    assert [o["role"] for o in out] == ["user", "assistant"]


def test_output_shape_keys():
    out = assemble_window(_hist_a(1), "sess-a")
    assert set(out[0]) == {"turn_seq", "role", "text"}


# ============ F-1 隐私护栏 4（b14-audit-fix T1 / AUDIT Important-1） ============

def test_history_phone_pii_masked_in_window_output():
    """上一轮用户文本含手机号 → 窗口输出 text 含 *** 且不含原文（Important-1）。"""
    rows = [
        _h(1, "sess-a", "user",
           "我的手机号 13812345678，订单号 SO-1-001 怎么退",
           "2026-11-20T10:00:01"),
        _h(2, "sess-a", "assistant", "答1", "2026-11-20T10:00:02"),
    ]
    out = assemble_window(rows, "sess-a")
    assert out, "窗口应非空"
    blob = " ".join(o["text"] for o in out)
    assert "13812345678" not in blob, "手机号原文不得出现在窗口输出"
    assert "***" in blob, "手机号应被替换为 ***"


def test_non_pii_order_id_not_masked():
    """负样本：订单号 SO-1-001 非 PII，不得被误脱敏（停止条件⑥ 脱敏误伤）。"""
    rows = [
        _h(1, "sess-a", "user", "订单 SO-1-001 怎么退",
           "2026-11-20T10:00:01"),
        _h(2, "sess-a", "assistant", "答1", "2026-11-20T10:00:02"),
    ]
    out = assemble_window(rows, "sess-a")
    blob = " ".join(o["text"] for o in out)
    assert "SO-1-001" in blob, "订单号非 PII，不得被误脱敏"
    assert "***" not in blob, "非 PII 文本不得触发脱敏"
