"""T04 看板扩展测试（TDD：先写先红；specs/m4-batch specs.md S2/design §2；tasks T04）。

授权链=specs/m4-batch tasks T04+proposal 断言影响面盘点（accept_skeleton 检查 5/8
严格化=本 spec 授权）。口径（FR-B08）：
- 四指标：自动办结率（resolved/判定总数）、转人工率（escalated/判定总数）、
  会话量、首响时长中位（received→judged ts 差中位，统计量纯计算）；
- 转人工原因分布=judged detail.escalation_reason 四类分组（拦截词/超权限/低置信/
  客户主动；缺省=客户主动，与写侧组装层口径一致）；
- 全部由审计重算推导，看板数=重算数；比率带分母 n（契约 §4，1 位小数百分比）；
- 指标口径文档：/api/dashboard/metrics 与 dashboard 页内同源；每指标
  {definition, denominator, window, source}+合成标注；CSAT=口径标注"demo 无采集
  机制"（D4=A）；
- ADR-007 评估记录：Superset 引入成本 vs 薄层延续，预设裁决规则=断网整包显著
  变重则薄层延续；命中规则即闭 ADR。
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TENANT = "retail_demo_1"


def _write_audit(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _row(rid, step, ts, status=None, reason=None, tenant=TENANT):
    detail = {"status": status, "intent": None} if step == "judged" else {}
    if reason is not None:
        detail["escalation_reason"] = reason
    return {"ts": ts, "request_id": rid, "tenant_id": tenant,
            "session_id": "s", "step": step, "detail": detail}


def _audit_five(tmp_path):
    """5 判定：2 resolved / 2 escalated（客户主动+拦截词）/ 1 unresolved。"""
    audit = os.path.join(tmp_path, "audit.jsonl")
    rows = [
        _row("r1", "received", "2026-11-16T12:00:00"),
        _row("r1", "judged", "2026-11-16T12:00:01", status="resolved"),
        _row("r2", "received", "2026-11-16T12:01:00"),
        _row("r2", "judged", "2026-11-16T12:01:02", status="resolved"),
        _row("r3", "received", "2026-11-16T12:02:00"),
        _row("r3", "judged", "2026-11-16T12:02:00.500+08:00", status="escalated",
             reason="客户主动"),
        _row("r4", "received", "2026-11-16T12:03:00"),
        _row("r4", "judged", "2026-11-16T12:03:04", status="escalated",
             reason="拦截词"),
        _row("r5", "received", "2026-11-16T12:04:00"),
        _row("r5", "judged", "2026-11-16T12:04:01", status="unresolved"),
        _row("r6", "judged", "2026-11-16T12:05:00", status="escalated",
             reason="超权限", tenant="retail_demo_2"),  # 他租户不计入
    ]
    _write_audit(audit, rows)
    return audit


def test_dashboard_metrics_rates_reasons_recomputed():
    """四指标+原因分布=审计重算推导（比率带分母；他租户零混入）。"""
    import tempfile
    from apps.service.recompute import dashboard_metrics
    with tempfile.TemporaryDirectory() as d:
        audit = _audit_five(d)
        m = dashboard_metrics(audit, TENANT, n_sessions=4)
        assert m["judged_total"] == 5
        assert m["resolution_rate"] == {"num": 2, "den": 5, "value": 40.0}
        assert m["escalation_rate"] == {"num": 2, "den": 5, "value": 40.0}
        assert m["reasons"] == {"拦截词": 1, "超权限": 0, "低置信": 0, "客户主动": 1}
        assert m["session_volume"] == 4


def test_first_response_median_pure_stat():
    """首响时长中位=received→judged ts 差中位（秒；缺 received 行不计入 n）。"""
    import tempfile
    from apps.service.recompute import dashboard_metrics
    with tempfile.TemporaryDirectory() as d:
        audit = os.path.join(d, "audit.jsonl")
        rows = []
        for rid, (r_ts, j_ts) in {
            "a": ("2026-11-16T12:00:00", "2026-11-16T12:00:01"),   # 1s
            "b": ("2026-11-16T12:01:00", "2026-11-16T12:01:02"),   # 2s
            "c": ("2026-11-16T12:02:00", "2026-11-16T12:02:03"),   # 3s
            "d": ("2026-11-16T12:03:00", "2026-11-16T12:03:10"),   # 10s
            "e": (None, "2026-11-16T12:04:05"),                    # 缺 received → 不计
        }.items():
            if r_ts:
                rows.append(_row(rid, "received", r_ts))
            rows.append(_row(rid, "judged", j_ts, status="resolved"))
        _write_audit(audit, rows)
        m = dashboard_metrics(audit, TENANT, n_sessions=0)
        assert m["first_response_median"] == {"median_s": 2.5, "n": 4}


def test_metrics_document_definitions_denominator_window_source():
    """口径文档同源：每指标 definition/denominator/window/source+CSAT 口径标注。"""
    from apps.service.recompute import METRICS_DOC, metrics_document
    doc = metrics_document()
    assert doc["synthetic_notice"] and "合成演示数据" in doc["synthetic_notice"]
    keys = {m["key"] for m in doc["metrics"]}
    assert {"resolution_rate", "escalation_rate", "session_volume",
            "first_response_median", "escalation_reasons", "csat"} <= keys
    for m in doc["metrics"]:
        assert m.get("definition") and m.get("denominator") is not None \
            and m.get("window") and m.get("source")
    csat = [m for m in doc["metrics"] if m["key"] == "csat"][0]
    assert "demo 无采集机制" in csat["definition"]  # D4=A 口径标注
    assert METRICS_DOC is doc["metrics"] or METRICS_DOC == doc["metrics"]


# ============ 端点/页面（HTTP 级；helpers 夹具） ============

def test_dashboard_page_and_metrics_endpoint():
    """看板新增块+metrics 端点：看板数=重算数（渲染值 vs 独立重算逐项相等）；
    CSAT 口径标注在页面；他租户字符串/数据零出现。"""
    from tests.helpers import (BASE, jbody, login, post, reset_state,
                               start_server, stop_server)
    reset_state()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        for text in ("我要退款", "快递到哪了", "我要投诉", "我要退这个已拆封的商品",
                     "今天天气如何"):
            st, raw = post(BASE, "/api/chat", token=token,
                           body={"session_id": None, "text": text})
            assert st == 200
        # /api/dashboard/metrics：同源口径文档
        import urllib.request
        req = urllib.request.Request(f"{BASE}/api/dashboard/metrics",
                                     headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=5) as r:
            doc = json.loads(r.read().decode())
        assert "合成演示数据" in doc["synthetic_notice"]
        keys = {m["key"] for m in doc["metrics"]}
        assert "csat" in keys and "escalation_reasons" in keys
        # 看板页：新增列/块渲染，逐项=重算
        req = urllib.request.Request(f"{BASE}/dashboard",
                                     headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=5) as r:
            dash = r.read().decode()
        # 独立重算（读同一 audit 文件）
        from apps.service.recompute import dashboard_metrics
        audit_path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "logs", "audit.jsonl")
        m = dashboard_metrics(audit_path, "retail_demo_1", n_sessions=4)
        rate = m["resolution_rate"]
        exp_rate = f"{rate['value']:.1f}%（{rate['num']}/{rate['den']}）"
        erate = m["escalation_rate"]
        exp_erate = f"{erate['value']:.1f}%（{erate['num']}/{erate['den']}）"
        row_line = [ln for ln in dash.split("\n") if "<tr><td>retail_demo_1</td>" in ln]
        assert len(row_line) == 1
        row = row_line[0].strip()
        assert exp_rate in row and exp_erate in row            # 比率带分母
        assert "<td>1</td><td>0</td><td>0</td><td>1</td>" in row  # 原因分布四类
        assert "首响时长中位=" in dash and "CSAT" in dash       # 指标块+CSAT 口径
        assert "demo 无采集机制" in dash                        # D4=A 页内标注
        # 渲染中位值=独立重算（同源函数同输入）
        med = m["first_response_median"]
        exp_med = "n/a" if med is None or med["median_s"] is None \
            else f"{med['median_s']:.1f}s"
        assert f"首响时长中位={exp_med}" in dash
        assert "retail_demo_2" not in dash and "SO-2-" not in dash
    finally:
        stop_server(proc)


def test_metrics_endpoint_cross_tenant_absence_and_auth():
    """metrics 端点：admin_2 视角零租户 1 字符串；无 token 401。"""
    from tests.helpers import BASE, login, reset_state, start_server, stop_server
    import urllib.request
    reset_state()
    proc = start_server()
    try:
        t2 = login(BASE, "admin_2", "Admin-Demo-2026")
        req = urllib.request.Request(f"{BASE}/api/dashboard/metrics",
                                     headers={"Authorization": f"Bearer {t2}"})
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read().decode()
        assert "retail_demo_1" not in body and "SO-1-" not in body
        req2 = urllib.request.Request(f"{BASE}/api/dashboard/metrics")
        try:
            urllib.request.urlopen(req2, timeout=5)
            raise AssertionError("无 token 未被拒绝")
        except urllib.error.HTTPError as e:
            assert e.code == 401
    finally:
        stop_server(proc)


def test_adr007_record_exists_with_preset_rule_verdict():
    """ADR-007 评估记录：裁决命中预设规则（断网整包显著变重→薄层延续）。"""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "docs", "adr", "ADR-007-看板.md")
    assert os.path.exists(path), "ADR-007 记录缺失"
    text = open(path, encoding="utf-8").read()
    assert "薄层延续" in text
    assert "预设裁决规则" in text and "断网" in text
    assert "Superset" in text  # 评估对象在案
