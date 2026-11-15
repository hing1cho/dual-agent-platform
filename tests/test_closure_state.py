"""B-S8 T01 售后状态机测试（F-07 reducer，时钟注入铁律，specs.md S1）。

口径：specs/m3-batch-bs8s9 specs.md S1 + design §1。
- reducer 为纯函数 transition(state, event, now, closed_at=None)；
- 合法迁移全图穷举：初始→accepted→verifying→processing→closed→(24h 内重开)→
  reopened（=处理中口径）→processing→closed；
- 非法迁移 ≥6 类全部拒绝（IllegalTransition）；
- 全部时效判断用注入 now（reducer 不取系统时钟）；业务代码零 datetime.now
  （grep 断言，扫 base/workflow|orders|eval 全部 .py）；
- ensure_schema 建 design §1 四表（after_sales/refunds/disputes/handoffs）且幂等。
"""
import datetime
import glob
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.workflow.closure import (  # noqa: E402
    IllegalTransition,
    REOPEN_WINDOW,
    ensure_schema,
    transition,
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T0 = datetime.datetime(2026, 11, 14, 0, 0, 0)  # 固定注入时钟（契约 §3，禁用系统时钟）


def test_legal_transitions_full_map():
    """合法迁移全图：主干链 + reopened 回支，逐条断言。"""
    assert transition(None, "accept", T0) == "accepted"
    assert transition("accepted", "verify", T0) == "verifying"
    assert transition("verifying", "process", T0) == "processing"
    assert transition("processing", "close", T0) == "closed"
    # 办结后 24h 内重开 → reopened（=处理中口径，S2 回滚语义；窗口边界在 T02）
    closed_at = T0 - datetime.timedelta(hours=1)
    assert transition("closed", "reopen", T0, closed_at=closed_at) == "reopened"
    # reopened 回支：可再处理/可再办结
    assert transition("reopened", "process", T0) == "processing"
    assert transition("reopened", "close", T0) == "closed"


def test_illegal_transitions_at_least_six_classes():
    """非法迁移 ≥6 类，全部 IllegalTransition 拒绝。"""
    illegal = [
        (None, "close", None),          # 1 未受理直接办结
        (None, "reopen", None),         # 2 未受理重开
        ("accepted", "close", None),    # 3 未核验直接办结
        ("accepted", "accept", None),   # 4 重复受理
        ("verifying", "close", None),   # 5 核验中直接办结
        ("closed", "process", None),    # 6 办结后直接处理
        ("closed", "close", None),      # 7 重复办结
        ("closed", "accept", None),     # 8 办结后重复受理
        ("reopened", "reopen", None),   # 9 重开态再次重开
        (None, "verify", None),         # 10 未受理先核验
    ]
    for state, event, closed_at in illegal:
        with pytest.raises(IllegalTransition):
            transition(state, event, T0, closed_at=closed_at)


def test_reopen_over_window_is_illegal():
    """办结 ≥24h 后重开=非法迁移（转人工通道，不发生状态迁移）。"""
    closed_at = T0 - REOPEN_WINDOW
    with pytest.raises(IllegalTransition):
        transition("closed", "reopen", T0, closed_at=closed_at)


def test_reopen_without_closed_at_is_illegal():
    """办结时刻缺失时重开拒绝（时效无法判断=fail closed）。"""
    with pytest.raises(IllegalTransition):
        transition("closed", "reopen", T0, closed_at=None)


def test_reducer_uses_injected_clock_only():
    """时钟注入铁律：窗口判断由注入 now/closed_at 决定，同参数同结果（可重放）。"""
    closed_at = T0 - datetime.timedelta(hours=23)
    args = ("closed", "reopen", T0)
    assert transition(*args, closed_at=closed_at) == transition(*args, closed_at=closed_at)
    # 同一 closed_at、now 前移 1h（仍在窗内）→ reopened；now 后移 2h（超窗）→ 拒绝
    assert transition("closed", "reopen", T0 - datetime.timedelta(hours=1),
                      closed_at=closed_at) == "reopened"
    with pytest.raises(IllegalTransition):
        transition("closed", "reopen", T0 + datetime.timedelta(hours=1),
                   closed_at=closed_at)


def test_business_code_zero_datetime_now_grep():
    """grep 断言：base/workflow|orders|eval 业务代码零 datetime.now（种子脚本除外）。"""
    violations = []
    patterns = ["base/workflow/**/*.py", "base/orders/**/*.py", "base/eval/**/*.py"]
    files = sorted({f for p in patterns for f in glob.glob(os.path.join(BASE_DIR, p),
                                                           recursive=True)})
    assert files, "grep 目标目录为空（实现未落地）"
    for path in files:
        with open(path, encoding="utf-8") as f:
            if "datetime.now" in f.read():
                violations.append(os.path.relpath(path, BASE_DIR))
    assert violations == [], f"业务代码出现 datetime.now: {violations}"


def test_ensure_schema_creates_four_tables_and_idempotent():
    """design §1 DDL：after_sales/refunds/disputes/handoffs 四表，幂等。"""
    db = sqlite3.connect(":memory:")
    ensure_schema(db)
    names = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert {"after_sales", "refunds", "disputes", "handoffs"} <= names
    # 幂等：重复执行不抛错、不破坏数据
    db.execute("INSERT INTO after_sales(id, session_id, order_id, state, opened_at,"
               " closed_at, refund_cents, synthetic)"
               " VALUES('AS-T01-001','sess-x','SO-1-001','accepted',"
               "'2026-11-14T00:00:00',NULL,NULL,1)")
    ensure_schema(db)
    row = db.execute("SELECT state FROM after_sales WHERE id='AS-T01-001'").fetchone()
    assert row == ("accepted",)
    db.close()
