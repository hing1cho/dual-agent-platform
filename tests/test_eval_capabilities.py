"""能力专项评测测试（合成探针、零网络）。"""
from scripts.eval_capabilities import _inject, _memory_recall, _tool_call_integrity


def test_reviewer_shape_and_arbitration():
    board = {
        "review": {"concern": True, "reasons": ["成本异常"], "track": "rule"},
        "resolution": "escalated_to_human",
    }
    out = _inject("t", "q", board)
    assert out["reviewer_shape_ok"] is True
    assert out["arbitration_ok"] is True


def test_arbitration_fails_when_concern_not_escalated():
    board = {
        "review": {"concern": True, "reasons": ["x"], "track": "model"},
        "resolution": "approved",  # concern 却签发=违规
    }
    out = _inject("t", "q", board)
    assert out["arbitration_ok"] is False


def test_memory_recall_injects_facts():
    facts = [("order_id", "SO-1-001"), ("preference", "顺丰")]
    out = _memory_recall(facts, "刚才那个订单到哪了")
    assert out["recall_ok"] is True
    assert out["followup_has_explicit_id"] is False


def test_memory_recall_empty_facts_is_not_recall():
    out = _memory_recall([], "你好")
    assert out["recall_ok"] is False


def test_tool_integrity_detects_amount_leak():
    board = {
        "analyzer": {}, "costing": {}, "compliance": {},
        "review": {"concern": False, "reasons": [], "price": 9900},
    }
    out = _tool_call_integrity(board, ("price", "amount", "cents", "金额"))
    assert out["stages_present"] is True
    assert out["integrity_ok"] is False
    assert "price" in out["amount_leak_keys"]
