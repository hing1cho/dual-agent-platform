"""B-S3 verify_traces 对账测试（TDD：先写先红）。

口径：specs.md S5 / design §5——逐 request_id 校验：①两侧 request_id 集合相等
（多/少/重复行均报）；②主 span 投影 step 序列 == 审计 step 序列（C02 对账不变式）；
③trace 行级字段齐全（C02 形状）；④spans 顺序规则（received 首、末端恰其一、
子 span 宿主 step 正确）。任一违例输出 FAIL <request_id> <原因> 并非 0 退出。
脚本仅标准库、不起服务、不 import 仓库业务模块；json 解析失败=红。
"""
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO_ROOT, "scripts", "verify_traces.py")

TS = "2026-11-15T00:00:00.000+08:00"


def _span(step, name, detail=None, status="ok"):
    return {"step": step, "name": name, "ts": TS, "detail": detail or {}, "status": status}


def valid_audit_rows():
    """合法样本：req-ok1=resolved（3 行）；req-ok2=resolved（3 行）；req-deny=denied（1 行）。"""
    rows = []
    for rid, last in (("req-ok1", "metered"), ("req-ok2", "metered")):
        rows.append({"ts": TS, "request_id": rid, "tenant_id": "t1", "session_id": "s1",
                     "step": "received", "detail": {"text_len": 4}})
        rows.append({"ts": TS, "request_id": rid, "tenant_id": "t1", "session_id": "s1",
                     "step": "judged", "detail": {"status": "resolved", "intent": "refund"}})
        rows.append({"ts": TS, "request_id": rid, "tenant_id": "t1", "session_id": "s1",
                     "step": last, "detail": {"event_type": "resolution"}})
    rows.append({"ts": TS, "request_id": "req-deny", "tenant_id": "t1", "session_id": None,
                 "step": "denied", "detail": {"error_code": "E_AUTH",
                                              "reason": "missing_or_invalid_token"}})
    return rows


def valid_trace_rows():
    """与 valid_audit_rows 对应的合法 trace（主 span 投影==审计序列）。"""
    rows = []
    for rid in ("req-ok1", "req-ok2"):
        rows.append({"ts": TS, "request_id": rid, "tenant_id": "t1", "session_id": "s1",
                     "answer_source": "rule_stand_in", "spans": [
                         _span("received", "received", {"text_len": 4}),
                         _span("judged", "judge:escalation",
                               {"hit": False, "keyword": None, "intent": None}),
                         _span("judged", "judge:intent",
                               {"hit": True, "keyword": "退款", "intent": "refund"}),
                         _span("judged", "gateway:stand_in",
                               {"mode": "rule_stand_in", "model": None, "degraded": False,
                                "degrade_reason": None,
                                "usage": {"prompt_tokens": None,
                                          "completion_tokens": None},
                                "cost_cents": None}),
                         _span("judged", "judged",
                               {"status": "resolved", "intent": "refund",
                                "pack_version": "retail_aftersales@deadbeef"}),
                         _span("metered", "metered", {"event_type": "resolution"}),
                     ]})
    rows.append({"ts": TS, "request_id": "req-deny", "tenant_id": "t1", "session_id": None,
                 "answer_source": "rule_stand_in", "spans": [
                     _span("denied", "denied",
                           {"error_code": "E_AUTH", "reason": "missing_or_invalid_token"},
                           status="denied")]})
    return rows


def _write(tmp_path, name, rows):
    path = tmp_path / name
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return str(path)


def run_verify(tmp_path, audit_rows=None, trace_rows=None, extra_args=()):
    audit_rows = valid_audit_rows() if audit_rows is None else audit_rows
    trace_rows = valid_trace_rows() if trace_rows is None else trace_rows
    a = _write(tmp_path, "audit.jsonl", audit_rows)
    t = _write(tmp_path, "trace.jsonl", trace_rows)
    proc = subprocess.run(
        [sys.executable, SCRIPT, "--audit", a, "--trace", t, *extra_args],
        capture_output=True, text=True, cwd=REPO_ROOT)
    return proc.returncode, proc.stdout + proc.stderr


def test_valid_pair_green(tmp_path):
    rc, out = run_verify(tmp_path)
    assert rc == 0, out
    assert "FAIL" not in out


def test_missing_trace_line_red(tmp_path):
    """删 1 行 trace（req-ok2 整行）→红且输出该 request_id。"""
    rows = [r for r in valid_trace_rows() if r["request_id"] != "req-ok2"]
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0
    assert "req-ok2" in out and "FAIL" in out


def test_altered_step_sequence_red(tmp_path):
    """改 step 序列（judged/metered 主 span 互换）→红。"""
    rows = valid_trace_rows()
    for row in rows:
        if row["request_id"] == "req-ok1":
            main = [sp for sp in row["spans"] if ":" not in sp["name"]]
            main[1]["step"], main[2]["step"] = main[2]["step"], main[1]["step"]
            main[1]["name"], main[2]["name"] = main[2]["name"], main[1]["name"]
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0 and "req-ok1" in out and "FAIL" in out


def test_altered_request_id_red(tmp_path):
    """改 request_id（trace 侧改成 req-xxx）→红（两侧集合不等，新既单均定位）。"""
    rows = valid_trace_rows()
    for row in rows:
        if row["request_id"] == "req-ok2":
            row["request_id"] = "req-xxx"
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0 and "FAIL" in out
    assert "req-ok2" in out and "req-xxx" in out


def test_duplicate_trace_row_red(tmp_path):
    """重复行（同一 request_id 两行）→红。"""
    rows = valid_trace_rows() + [valid_trace_rows()[0]]
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0 and "req-ok1" in out and "FAIL" in out


def test_row_missing_required_field_red(tmp_path):
    """行级字段缺失（去 answer_source）→红（C02 形状校验）。"""
    rows = valid_trace_rows()
    del rows[0]["answer_source"]
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0 and "req-ok1" in out and "FAIL" in out


def test_span_shape_violation_red(tmp_path):
    """span 形状违例（缺 status 字段）→红。"""
    rows = valid_trace_rows()
    del rows[0]["spans"][0]["status"]
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0 and "req-ok1" in out and "FAIL" in out


def test_child_span_wrong_host_step_red(tmp_path):
    """子 span 宿主 step 错误（judge:* 的 step 不是 judged）→红。"""
    rows = valid_trace_rows()
    for row in rows:
        if row["request_id"] == "req-ok1":
            for sp in row["spans"]:
                if sp["name"] == "judge:intent":
                    sp["step"] = "received"
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0 and "req-ok1" in out and "FAIL" in out


def test_missing_terminal_span_red(tmp_path):
    """缺末端主 span（只到 judged）→红（末端 metered/responded/denied 恰其一）。"""
    rows = valid_trace_rows()
    for row in rows:
        if row["request_id"] == "req-ok1":
            row["spans"] = [sp for sp in row["spans"] if sp["name"] != "metered"]
    rc, out = run_verify(tmp_path, trace_rows=rows)
    assert rc != 0 and "req-ok1" in out and "FAIL" in out


def test_invalid_json_red(tmp_path):
    """json 解析失败→红。"""
    a = _write(tmp_path, "audit.jsonl", valid_audit_rows())
    t = _write(tmp_path, "trace.jsonl", valid_trace_rows())
    with open(t, "a", encoding="utf-8") as f:
        f.write("not-json{\n")
    proc = subprocess.run([sys.executable, SCRIPT, "--audit", a, "--trace", t],
                          capture_output=True, text=True, cwd=REPO_ROOT)
    assert proc.returncode != 0
