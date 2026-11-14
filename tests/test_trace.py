"""B-S3 可观测真实化测试（TDD：先写先红）。

trace 行/span 形状唯一口径=横切契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02：
- 行形状 v1：{ts, request_id, tenant_id, session_id, answer_source, spans:[…]}；
  answer_source ∈ {"rule_stand_in","model"}（B-S3 恒 rule_stand_in）。
- span 形状：{step, name, ts, detail, status}；主 span name 与审计 step 同名，
  子 span name 含 ":" 且 step=宿主主 span 的 step；status ∈ ok|denied|degraded。
- judge hits（design §2）：只记实际被评估的层，命中即停、后续层不产生记录；
  fallback 为终态层，走到即 hit=true。判定逻辑零改动，只加 hits 返回字段。
"""
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apps.service.judge import judge, load_pack  # noqa: E402
from base.audit.trace import Trace  # noqa: E402

PACK_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "apps", "service", "packs", "retail_aftersales.json")

TS = "2026-11-15T00:00:00.000+08:00"  # 固定时钟（契约 §3 注入）


def mini_db(tmp_path):
    """迷你库：1 商品 1 订单（同 test_judge，字段值唯一）。"""
    db = sqlite3.connect(str(tmp_path / "mini.db"))
    db.executescript(
        "CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER, stock INTEGER, synthetic INTEGER DEFAULT 1);"
        "CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT, amount_cents INTEGER, created_at TEXT, synthetic INTEGER DEFAULT 1);"
    )
    db.execute("INSERT INTO products VALUES('P-T-001','测试法兰盘',4200,7,1)")
    db.execute("INSERT INTO orders VALUES('SO-T-001','P-T-001','已签收',4200,'2026-11-14T00:00:00',1)")
    db.commit()
    return db


def setup_module(module=None):
    global PACK
    PACK = load_pack(PACK_PATH)


# ---------- Trace 构建器 ----------

def test_trace_row_shape_and_single_flush_line(tmp_path):
    """行形状 v1 + flush 恰 1 行合法 JSON + answer_source 默认 rule_stand_in。"""
    path = str(tmp_path / "trace.jsonl")
    t = Trace(path, TS, "req-abc123def456", "tenant1", "sess-abc123def456")
    t.span("received", "received", {"text_len": 5})
    t.span("judged", "gateway:stand_in",
           {"mode": "rule_stand_in", "model": None, "degraded": False,
            "degrade_reason": None,
            "usage": {"prompt_tokens": None, "completion_tokens": None},
            "cost_cents": None})
    t.span("judged", "judged", {"status": "resolved", "intent": "refund"})
    t.span("metered", "metered", {"event_type": "resolution"})
    t.flush()

    with open(path, encoding="utf-8") as f:
        lines = [l for l in f.read().splitlines() if l.strip()]
    assert len(lines) == 1  # flush 恰 1 行
    row = json.loads(lines[0])
    assert set(row.keys()) == {"ts", "request_id", "tenant_id", "session_id",
                               "answer_source", "spans"}
    assert row["ts"] == TS
    assert row["request_id"] == "req-abc123def456"
    assert row["tenant_id"] == "tenant1"
    assert row["session_id"] == "sess-abc123def456"
    assert row["answer_source"] == "rule_stand_in"  # B-S3 默认/恒为
    assert len(row["spans"]) == 4
    for sp in row["spans"]:  # span 形状（C02）
        assert set(sp.keys()) == {"step", "name", "ts", "detail", "status"}
        assert sp["status"] == "ok"
        assert sp["ts"]  # ISO8601 非空


def test_trace_span_order_and_child_span_host_step(tmp_path):
    """span 顺序追加；子 span（name 含 :）step=宿主主 span 的 step；主 span name=step。"""
    path = str(tmp_path / "trace.jsonl")
    t = Trace(path, TS, "req-abc123def456", "tenant1", "sess-abc123def456")
    t.span("received", "received", {"text_len": 5})
    t.span("judged", "judge:escalation", {"hit": False, "keyword": None, "intent": None})
    t.span("judged", "judge:block", {"hit": True, "keyword": "拆封", "intent": None})
    t.span("judged", "judged", {"status": "escalated", "intent": None})
    t.span("responded", "responded", {"status": "escalated"})
    t.flush()

    with open(path, encoding="utf-8") as f:
        row = json.loads(f.readline())
    names = [sp["name"] for sp in row["spans"]]
    assert names == ["received", "judge:escalation", "judge:block", "judged", "responded"]
    for sp in row["spans"]:
        if ":" in sp["name"]:
            assert sp["step"] == "judged"  # 子 span step=宿主主 span 的 step
        else:
            assert sp["name"] == sp["step"]  # 主 span name 与 step 同名


def test_trace_denied_status_and_explicit_answer_source(tmp_path):
    """denied 单主 span：status="denied"；answer_source 可显式传入。"""
    path = str(tmp_path / "trace.jsonl")
    t = Trace(path, TS, "req-abc123def456", None, None, answer_source="rule_stand_in")
    t.span("denied", "denied", {"error_code": "E_AUTH", "reason": "missing_or_invalid_token"},
           status="denied")
    t.flush()

    with open(path, encoding="utf-8") as f:
        row = json.loads(f.readline())
    assert row["tenant_id"] is None and row["session_id"] is None  # 401 时 tenant_id=null（design §3）
    assert len(row["spans"]) == 1
    sp = row["spans"][0]
    assert sp["step"] == "denied" and sp["name"] == "denied"
    assert sp["status"] == "denied"
    assert sp["detail"] == {"error_code": "E_AUTH", "reason": "missing_or_invalid_token"}


def test_trace_append_only_multiple_requests(tmp_path):
    """多次 flush=append-only 多行，不改写既有行。"""
    path = str(tmp_path / "trace.jsonl")
    for rid in ("req-aaa", "req-bbb"):
        t = Trace(path, TS, rid, "tenant1", "sess-aaa")
        t.span("received", "received", {"text_len": 1})
        t.flush()
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(l) for l in f if l.strip()]
    assert [r["request_id"] for r in rows] == ["req-aaa", "req-bbb"]


# ---------- judge hits（design §2，只加字段） ----------

def test_judge_hits_escalation_hit_stops(tmp_path):
    """escalation 命中：hits=[escalation hit=true]，无后续层记录。"""
    db = mini_db(tmp_path)
    r = judge("我要投诉", PACK, db)
    assert r["status"] == "escalated"  # 判定结果与既有行为一致
    assert r["intent"] is None
    assert r["hits"] == [{"layer": "escalation", "hit": True, "keyword": "投诉", "intent": None}]


def test_judge_hits_block_hit_keyword(tmp_path):
    """block 命中：escalation 被评估未命中(hit=false) + block hit=true keyword=命中词。"""
    db = mini_db(tmp_path)
    r = judge("我要退这个已拆封的商品", PACK, db)
    assert r["status"] == "escalated"
    assert r["intent"] is None
    assert r["hits"] == [
        {"layer": "escalation", "hit": False, "keyword": None, "intent": None},
        {"layer": "block", "hit": True, "keyword": "拆封", "intent": None},
    ]


def test_judge_hits_intent_hit(tmp_path):
    """intent 命中：escalation/block 被评估未命中 + intent hit=true（intent 名+命中词）。"""
    db = mini_db(tmp_path)
    r = judge("我要退款", PACK, db)
    assert r["status"] == "resolved"
    assert r["intent"] == "refund"
    assert r["hits"] == [
        {"layer": "escalation", "hit": False, "keyword": None, "intent": None},
        {"layer": "block", "hit": False, "keyword": None, "intent": None},
        {"layer": "intent", "hit": True, "keyword": "退款", "intent": "refund"},
    ]


def test_judge_hits_fallback_terminal(tmp_path):
    """fallback：终态层，走到即 hit=true；intent 层被评估未命中。"""
    db = mini_db(tmp_path)
    r = judge("今天天气如何", PACK, db)
    assert r["status"] == "unresolved"
    assert r["intent"] is None
    assert r["hits"] == [
        {"layer": "escalation", "hit": False, "keyword": None, "intent": None},
        {"layer": "block", "hit": False, "keyword": None, "intent": None},
        {"layer": "intent", "hit": False, "keyword": None, "intent": None},
        {"layer": "fallback", "hit": True, "keyword": None, "intent": None},
    ]


def test_judge_hits_escalation_beats_block(tmp_path):
    """四级顺序在 hits 中可见：escalation 命中即停，block 不产生记录。"""
    db = mini_db(tmp_path)
    r = judge("我要投诉已拆封商品退款", PACK, db)
    assert r["status"] == "escalated"
    assert r["answer"] == PACK["escalation_answer"]
    assert [h["layer"] for h in r["hits"]] == ["escalation"]
    assert r["hits"][0]["hit"] is True
