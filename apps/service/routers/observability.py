"""observability+dashboard 域路由（REF1 T07，specs/refactor1-batch design §3 ③）：
trace/dashboard/widget/static/health。

端点原文自 main.py 逐字搬移（S3：行为/审计形状/trace 投影/错误包络/存在性不泄漏
逐位不变）；鉴权依赖/包络/审计经 apps.service.deps 共享。
"""
import json
import os

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, HTMLResponse

from apps.service.deps import (
    AUDIT_PATH,
    TRACE_PATH,
    _error_response,
    _log_denied,
    _platform_conn,
    _request_id,
    require_auth,
    require_platform,
)
from base.tenants.db import open_tenant_db

router = APIRouter()


@router.get("/api/health")
def health():
    return {"ok": True}


@router.get("/api/trace/{request_id}")
def trace_detail(request_id: str, request: Request,
                 principal: dict = Depends(require_auth("dashboard:view")),
                 _pg: None = Depends(require_platform("service"))):
    """trace 查询端点（B-S3 design §4）：dashboard:view 鉴权、本租户限定。

    logs/trace.jsonl 线性查找该 request_id（Demo 尺度可接受，文件索引不做）；
    属本租户→200 返回该行 JSON（原样，含 spans）；不存在或属他租户→404
    E_CROSS_TENANT，两响应体逐字节一致（存在性不泄漏）+ 1 行 denied 审计/trace。
    """
    tenant_id = principal["tenant_id"]
    row = None
    if os.path.exists(TRACE_PATH):
        with open(TRACE_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    candidate = json.loads(line)
                except ValueError:
                    continue
                if candidate.get("request_id") == request_id:
                    row = candidate
                    break
    if row is None or row.get("tenant_id") != tenant_id:
        rid = _request_id(request)
        _log_denied(rid, tenant_id, "E_CROSS_TENANT", "cross_tenant_or_missing_trace")
        return _error_response("E_CROSS_TENANT", rid)
    return row


@router.get("/widget")
def widget():
    return FileResponse(os.path.join("apps", "service", "static", "widget.html"),
                        media_type="text/html")


@router.get("/static/widget.js")
def widget_js():
    return FileResponse(os.path.join("apps", "service", "static", "widget.js"),
                        media_type="application/javascript")


@router.get("/dashboard")
def dashboard(principal: dict = Depends(require_auth("dashboard:view"))):
    # 仅渲染登录租户 1 行 6 计数；HTML 不得出现他租户名称或计数（specs.md design §6）
    conn = _platform_conn()
    try:
        row = conn.execute("SELECT username FROM users WHERE id=?",
                           (principal["principal_id"],)).fetchone()
    finally:
        conn.close()
    username = row[0] if row else principal["principal_id"]
    return HTMLResponse(render_dashboard(principal["tenant_id"], username))


def render_dashboard(tenant_id: str, username: str) -> str:
    """服务端渲染看板（string.Template，不引模板引擎——ADR-007 薄层延续）。

    计数来源：sessions/messages/billable_events 查业务库；三态计数查审计日志
    judged 行；M4 T04 新增块（四指标+原因分布+口径文档）全部由审计重算推导
    （apps.service.recompute.dashboard_metrics，看板数=重算数，specs/m4-batch
    specs.md S2/检查 5 严格化）；口径文档与 /api/dashboard/metrics 同源渲染。
    """
    import json
    from string import Template

    from apps.service.recompute import METRICS_DOC, dashboard_metrics

    status_counts = {"resolved": 0, "escalated": 0, "unresolved": 0}
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("step") == "judged" and row.get("tenant_id") == tenant_id:
                    st = row.get("detail", {}).get("status")
                    if st in status_counts:
                        status_counts[st] += 1

    db = open_tenant_db(tenant_id, readonly=True)  # 看板只读（受控入口）
    try:
        n_sessions = db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        n_messages = db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        n_events = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
    finally:
        db.close()
    sc = status_counts
    m = dashboard_metrics(AUDIT_PATH, tenant_id, n_sessions=n_sessions)
    rate = m["resolution_rate"]
    rate_s = ("n/a（0/0）" if rate["value"] is None
              else f"{rate['value']:.1f}%（{rate['num']}/{rate['den']}）")
    erate = m["escalation_rate"]
    erate_s = ("n/a（0/0）" if erate["value"] is None
               else f"{erate['value']:.1f}%（{erate['num']}/{erate['den']}）")
    rsn = m["reasons"]
    table_rows = (
        f"<tr><td>{tenant_id}</td><td>{n_sessions}</td><td>{n_messages}</td>"
        f"<td>{sc['resolved']}</td><td>{sc['escalated']}</td><td>{sc['unresolved']}</td>"
        f"<td>{n_events}</td>"
        f"<td>{rate_s}</td><td>{erate_s}</td>"
        f"<td>{rsn['拦截词']}</td><td>{rsn['超权限']}</td>"
        f"<td>{rsn['低置信']}</td><td>{rsn['客户主动']}</td></tr>")
    med = m["first_response_median"]
    med_s = "n/a" if med is None else f"{med['median_s']:.1f}s"
    first_response_line = (f"首响时长中位={med_s}（n={med['n'] if med else 0}）"
                           " · 会话量见 sessions 列")
    doc_rows = "".join(
        f"<tr><td>{d['name']}</td><td>{d['definition']}</td>"
        f"<td>{d['denominator']}</td><td>{d['window']}</td>"
        f"<td>{d['source']}</td></tr>" for d in METRICS_DOC)

    tpl_path = os.path.join("apps", "service", "templates", "dashboard.html")
    with open(tpl_path, encoding="utf-8") as f:
        return Template(f.read()).safe_substitute(
            table_rows=table_rows, logged_in=username,
            first_response_line=first_response_line, metrics_doc_rows=doc_rows)


@router.get("/api/dashboard/metrics")
def dashboard_metrics_endpoint(
        principal: dict = Depends(require_auth("dashboard:view"))):
    """指标口径文档端点（FR-B08 验收=口径文档化带分母；specs/m4-batch specs.md S2）。

    与看板页同源（apps.service.recompute.metrics_document 单一出口）；本租户
    指标现值附于 each metric 的 current 字段（跨租户数据零出现——仅本租户重算）。
    """
    from apps.service.recompute import dashboard_metrics, metrics_document
    tenant_id = principal["tenant_id"]
    db = open_tenant_db(tenant_id, readonly=True)
    try:
        n_sessions = db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    finally:
        db.close()
    m = dashboard_metrics(AUDIT_PATH, tenant_id, n_sessions=n_sessions)
    doc = metrics_document()
    current = {
        "resolution_rate": m["resolution_rate"],
        "escalation_rate": m["escalation_rate"],
        "session_volume": m["session_volume"],
        "first_response_median": m["first_response_median"],
        "escalation_reasons": m["reasons"],
        "csat": None,  # demo 无采集机制（D4=A 口径标注）
    }
    metrics = [{**d, "current": current.get(d["key"])} for d in doc["metrics"]]
    return {"tenant_id": tenant_id,
            "synthetic_notice": doc["synthetic_notice"],
            "metrics": metrics}
