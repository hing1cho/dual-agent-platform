"""REF1 T02 重放自动回写测试（TDD：先写先红；specs/refactor1-batch specs.md S1 第 4 条/tasks T02）。

口径（specs.md S1 第 4 条 J1 验收判据 + design §1 回放器扩展消费侧）：
- 重放工具（run_eval/影子回放）在 escalated/reopened/disputed 事件处写
  labels(synthetic=1)——事件→source 映射：escalated→escalation_closed
  （labels.py 模块注释口径：chat 判定 escalated 的重放回写）/reopened→reopen/
  disputed→approve（争议处置）；
- J1 验收判据（机器可否证，落在 run_eval 重放器）：labels 行数=三类事件计数
  （逐 request 恰 1 行）且全部 synthetic=1（铁律 1）；
- 重放回写行 synthetic=1（与 T01 人工行 synthetic=0 相对）。
"""
import datetime
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.run_eval import (  # noqa: E402
    REPLAY_LABELER,
    THREE_EVENT_SOURCES,
    check_labels_criterion,
    write_replay_label,
)
from tests.helpers import (  # noqa: E402
    BASE,
    jbody,
    login,
    post,
    reset_state,
    start_server,
    stop_server,
)

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）
TENANT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "data", "tenants", "retail_demo_1.db")

LABEL_COLS = "id, request_id, source, label, labeler, created_at, synthetic"


def _labels_rows():
    from base.workflow.labels import ensure_labels_table
    db = sqlite3.connect(TENANT_DB)
    try:
        ensure_labels_table(db)  # 幂等：零行路径（表未建）下查询合法
        return db.execute(f"SELECT {LABEL_COLS} FROM labels ORDER BY id").fetchall()
    finally:
        db.close()


# ============ 映射常量（事件类→source 枚举） ============

def test_three_event_source_mapping_literal():
    """三类事件→source 映射逐字：escalated→escalation_closed/reopened→reopen/
    disputed→approve；映射值域⊆labels 四枚举（T01 LABEL_SOURCES）。"""
    from base.workflow.labels import LABEL_SOURCES
    assert THREE_EVENT_SOURCES == {"escalated": "escalation_closed",
                                   "reopened": "reopen",
                                   "disputed": "approve"}
    assert set(THREE_EVENT_SOURCES.values()) <= set(LABEL_SOURCES)


def test_replay_labeler_constant():
    """重放回写 labeler 缺省常量=replay:run_eval（机器可溯源自重放器）。"""
    assert REPLAY_LABELER == "replay:run_eval"


# ============ write_replay_label：重放回写行 synthetic=1 ============

def test_write_replay_label_row_shape_synthetic_1():
    """回写行形状：source 按映射/label 固定文案/labeler 缺省/synthetic=1
    （S1 第 4 条「重放行全部 synthetic=1」）/request_id 关联/注入钟。"""
    reset_state()
    write_replay_label("retail_demo_1", "req-t02-01", "escalated", now=T0)
    rows = _labels_rows()
    assert len(rows) == 1
    r = rows[0]
    assert r[1] == "req-t02-01" and r[2] == "escalation_closed"
    assert r[4] == "replay:run_eval" and r[5] == T0.isoformat(timespec="seconds")
    assert r[6] == 1  # 重放回写 synthetic=1（J1 判据组成）


def test_write_replay_label_all_three_events():
    """三类事件各写一行：source 逐映射； reopened/disputed 同 escalated 形状。"""
    reset_state()
    write_replay_label("retail_demo_1", "req-t02-r1", "reopened", now=T0)
    write_replay_label("retail_demo_1", "req-t02-d1", "disputed", now=T0)
    rows = _labels_rows()
    assert len(rows) == 2
    by_rid = {r[1]: r[2] for r in rows}
    assert by_rid == {"req-t02-r1": "reopen", "req-t02-d1": "approve"}
    assert all(r[6] == 1 for r in rows)


def test_write_replay_label_invalid_event_rejected():
    """事件类越界 → ValueError 不落库（映射外的 status 不产生真值行）。"""
    reset_state()
    with pytest.raises(ValueError):
        write_replay_label("retail_demo_1", "req-t02-x", "resolved", now=T0)
    assert _labels_rows() == []


# ============ check_labels_criterion：J1 验收判据（机器可否证） ============

def _rows(rids, synthetic=1):
    return [(f"LBL-{i:012d}", rid, "escalation_closed", "x", "replay:run_eval",
             T0.isoformat(timespec="seconds"), synthetic)
            for i, rid in enumerate(rids, 1)]


def test_criterion_pass_when_rows_equal_events():
    """行数=事件计数+逐 request 恰 1 行+全部 synthetic=1 → 判据过。"""
    events = [("retail_demo_1", "r1", "escalated"), ("retail_demo_1", "r2", "escalated")]
    check_labels_criterion(events, _rows(["r1", "r2"]))


def test_criterion_fails_row_count_mismatch():
    """行数≠三类事件计数 → AssertionError（J1 机器可否证）。"""
    events = [("retail_demo_1", "r1", "escalated"), ("retail_demo_1", "r2", "escalated")]
    with pytest.raises(AssertionError):
        check_labels_criterion(events, _rows(["r1"]))


def test_criterion_fails_duplicate_request_row():
    """同 request 两行（逐 request 恰 1 行被破坏）→ AssertionError。"""
    events = [("retail_demo_1", "r1", "escalated")]
    with pytest.raises(AssertionError):
        check_labels_criterion(events, _rows(["r1", "r1"]))


def test_criterion_fails_synthetic_not_1():
    """重放回写行 synthetic!=1（铁律 1 蒸发）→ AssertionError。"""
    events = [("retail_demo_1", "r1", "escalated")]
    with pytest.raises(AssertionError):
        check_labels_criterion(events, _rows(["r1"], synthetic=0))


def test_criterion_events_missing_rid_rejected():
    """事件缺 request_id（None）→ AssertionError（真值行必须可溯源到 request）。"""
    events = [("retail_demo_1", None, "escalated")]
    with pytest.raises(AssertionError):
        check_labels_criterion(events, _rows([None]))


# ============ 端到端：chat 判定 escalated → 回写一行 ============

def test_chat_escalated_end_to_end_replay_writeback():
    """端到端消费链路：chat 判定 escalated（handoff 既有链路零改动）→
    write_replay_label 回写 1 行 source=escalation_closed/synthetic=1/
    request_id=响应 rid（逐 request 恰 1 行）。"""
    reset_state()
    main = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None, "text": "找你们领导投诉"})
        body = jbody(raw)
        assert st == 200 and body["status"] == "escalated"
        write_replay_label("retail_demo_1", body["request_id"], body["status"], now=T0)
        rows = _labels_rows()
        assert len(rows) == 1
        assert rows[0][1] == body["request_id"] and rows[0][2] == "escalation_closed"
        assert rows[0][6] == 1
    finally:
        stop_server(main)
