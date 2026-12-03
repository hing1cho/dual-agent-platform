"""客服共性问答 → 真实工具链单测（本地沙库，不接外部 API）。"""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from base.tools.audit import verify_chain
from base.tools.orchestrator import handle_question
from base.tools.registry import TOOL_REGISTRY, execute_tool
from base.tools.schema import ensure_tool_schema
from base.tools.taxonomy import CATEGORIES, classify_text
from base.workflow.closure import ensure_schema as ensure_closure_schema

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/tenants/retail_demo_1.db"
NOW = datetime(2026, 12, 2, 14, 0, 0)


def _db(tmp_path, name="tool.db"):
    dst = tmp_path / name
    shutil.copy(SRC, dst)
    db = sqlite3.connect(dst)
    ensure_tool_schema(db)
    ensure_closure_schema(db)
    return db


def _paths(tmp_path):
    return {
        "audit_path": str(tmp_path / "tool_audit.jsonl"),
        "trace_path": str(tmp_path / "tool_trace.jsonl"),
        "state_path": str(tmp_path / "tool_audit.state"),
        "refund_audit_path": str(tmp_path / "refund_audit.jsonl"),
    }


def test_taxonomy_whitelist_fully_registered():
    for meta in CATEGORIES.values():
        for tool in meta["tools"]:
            assert tool in TOOL_REGISTRY, tool


def test_classify_priority_complaint_beats_logistics():
    assert classify_text("投诉快递太慢") == "complaint_urgent"
    assert classify_text("查询订单物流") == "logistics"


def test_refund_real_write_and_idempotency(tmp_path):
    db = _db(tmp_path)
    oid = db.execute("SELECT id FROM orders ORDER BY id LIMIT 1").fetchone()[0]
    args = {"order_id": oid, "amount_cents": 3200, "initiator": "pytest"}
    kw = dict(request_id="req-refund-test", tenant_id="retail_demo_1",
              now=NOW, **_paths(tmp_path))
    first = execute_tool(db, "execute_refund", args, **kw)
    second = execute_tool(db, "execute_refund", args, **kw)
    assert first["status"] == "executed"
    assert second["status"] == "duplicate"
    assert db.execute("SELECT COUNT(*) FROM refunds WHERE request_id=?",
                      ("req-refund-test",)).fetchone()[0] == 1
    assert db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0] == "refunded"
    assert verify_chain(kw["audit_path"])["ok"] is True


def test_over_limit_no_money_write(tmp_path):
    db = _db(tmp_path)
    oid = db.execute("SELECT id FROM orders ORDER BY id LIMIT 1").fetchone()[0]
    out = execute_tool(
        db, "execute_refund", {"order_id": oid, "amount_cents": 10001},
        request_id="req-over-limit", tenant_id="retail_demo_1", now=NOW,
        **_paths(tmp_path))
    assert out["status"] == "over_limit"
    assert db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 0


def test_shadow_mode_never_claims_execution(tmp_path):
    db = _db(tmp_path)
    out = handle_question(
        db, "订单 SO-1-001 我要换货", request_id="req-shadow",
        tenant_id="retail_demo_1", session_id="S-SHADOW", now=NOW,
        dry_run=True, **_paths(tmp_path))
    assert all(s["status"] == "would_execute" for s in out["steps"])
    assert "未执行任何写操作" in out["answer"]
    assert db.execute("SELECT COUNT(*) FROM change_requests").fetchone()[0] == 0


def test_need_info_zero_write(tmp_path):
    db = _db(tmp_path)
    out = handle_question(
        db, "我要退款但没有订单号", request_id="req-need-info",
        tenant_id="retail_demo_1", now=NOW, **_paths(tmp_path))
    assert out["need_info"]
    assert out["steps"] == []
    assert db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 0


def test_complaint_creates_complaint_and_handoff(tmp_path):
    db = _db(tmp_path)
    out = handle_question(
        db, "投诉快递太慢", request_id="req-complaint",
        tenant_id="retail_demo_1", session_id="S-CMP", now=NOW,
        **_paths(tmp_path))
    assert [s["tool"] for s in out["steps"]] == ["create_complaint", "create_handoff"]
    assert db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM handoffs").fetchone()[0] == 1
    assert verify_chain(_paths(tmp_path)["audit_path"])["ok"] is True


def test_full_training_set_new_categories(tmp_path):
    """全量训练集逐条归类后新增的 5 类：分类 + 真实工具 + 留痕。"""
    db = _db(tmp_path)
    oid = db.execute("SELECT id FROM orders ORDER BY id LIMIT 1").fetchone()[0]
    expect = [
        (f"订单 {oid} 少了一件漏发了", "quality_issue", ["create_after_sales"]),
        ("拆封了还能无理由退吗", "return_eligibility", ["search_kb", "create_handoff"]),
        ("有什么推荐的洗衣液吗", "product_recommend", ["search_kb"]),
        ("可以优惠价么", "promotion_inquiry", ["search_kb"]),
        ("今天天气怎么样", "small_talk", ["search_kb"]),
    ]
    for i, (text, cat, tools) in enumerate(expect):
        out = handle_question(
            db, text, request_id=f"req-new-cat-{i}", tenant_id="retail_demo_1",
            session_id=f"S-NEW-{i}", now=NOW, **_paths(tmp_path))
        assert out["category"] == cat, (text, out["category"])
        assert [s["tool"] for s in out["steps"]] == tools, (text, out["steps"])
    # 瑕疵建售后单是真实写；退货资格转人工是真实写
    assert db.execute("SELECT COUNT(*) FROM after_sales").fetchone()[0] >= 1
    assert db.execute("SELECT COUNT(*) FROM handoffs").fetchone()[0] >= 1
    assert verify_chain(_paths(tmp_path)["audit_path"])["ok"] is True


def test_general_chat_fallback_readonly(tmp_path):
    """未归类口语：严格只读检索；无命中真实转人工建单，不自动执行资金/履约写。"""
    db = _db(tmp_path)
    out = handle_question(
        db, "538872953711是纸皮核桃吗", request_id="req-gc",
        tenant_id="retail_demo_1", now=NOW, **_paths(tmp_path))
    assert out["category"] == "general_chat"
    tools = [s["tool"] for s in out["steps"]]
    assert tools[0] == "search_kb"
    # 严格 AND 口径未命中 → 追加真实转人工交接；命中则只有只读检索
    if "create_handoff" in tools:
        assert db.execute("SELECT COUNT(*) FROM handoffs").fetchone()[0] >= 1
        # 转人工不产生资金/履约写
        assert all(s["tool"] not in ("execute_refund", "cancel_order", "address_change")
                   for s in out["steps"])
    else:
        assert tools == ["search_kb"]
    assert db.execute("SELECT COUNT(*) FROM change_requests").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0] == 0


def test_taxonomy_extraction_rows_exist():
    """全量逐条抽取产物存在且条数可复核。"""
    import json
    rows_path = ROOT / "reports/common_qa_taxonomy_rows.jsonl"
    report_path = ROOT / "reports/common_qa_taxonomy.json"
    assert rows_path.exists() and report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    with open(rows_path, encoding="utf-8") as f:
        actual = sum(1 for _ in f)
    assert actual == report["total_rows"] >= 30000
    assert report["coverage"]["defined_categories"] == len(CATEGORIES)
