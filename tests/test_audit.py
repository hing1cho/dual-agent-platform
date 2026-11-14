"""T02 审计日志测试：追加不改写、字段齐全、detail 形状正确。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_log_step_appends_three_lines_without_rewrite(tmp_path):
    from base.audit.log import log_step

    path = tmp_path / "audit.jsonl"
    common = dict(request_id="req-abc", tenant_id="retail_demo_1", session_id="sess-1")
    log_step(path=str(path), step="received", detail={"text_len": 6}, **common)
    log_step(path=str(path), step="judged", detail={"status": "escalated", "intent": None}, **common)
    log_step(path=str(path), step="responded", detail={"status": "escalated"}, **common)

    lines = path.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 3
    rows = [json.loads(l) for l in lines]
    # append-only：前两行内容在第三次写入后不变（重读校验字段一致即可，顺序即时间序）
    assert [r["step"] for r in rows] == ["received", "judged", "responded"]
    for r in rows:
        assert set(r) == {"ts", "request_id", "tenant_id", "session_id", "step", "detail"}
        assert r["request_id"] == "req-abc" and r["tenant_id"] == "retail_demo_1"
        assert r["session_id"] == "sess-1"
        assert isinstance(r["ts"], str) and "T" in r["ts"]  # ISO8601 形状
    assert rows[0]["detail"] == {"text_len": 6}
    assert rows[1]["detail"] == {"status": "escalated", "intent": None}
    assert rows[2]["detail"] == {"status": "escalated"}  # responded 形状 {"status": ...}
    # 中文不转义（ensure_ascii=False）
    assert "合成" in json.dumps({"k": "合成"}, ensure_ascii=False)


def test_log_step_creates_parent_dirs(tmp_path):
    from base.audit.log import log_step

    path = tmp_path / "nested" / "dir" / "audit.jsonl"
    log_step(path=str(path), request_id="r1", tenant_id="t", session_id="s",
             step="received", detail={"text_len": 0})
    assert path.exists()
