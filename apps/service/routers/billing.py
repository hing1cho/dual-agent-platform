"""billing 域路由（REF1 T08，specs/refactor1-batch design §3 ④）：月度对账单端点。

端点原文自 main.py 逐字搬移（S3：行为/审计形状/错误包络/存在性不泄漏逐位不变）。
"""
import csv as _csv
import io as _io
import json
import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from apps.service.deps import (
    AUDIT_PATH,
    _error_response,
    _log_denied,
    _platform_conn,
    _request_id,
    require_auth,
)
from base import clock
from base.tenants.db import open_tenant_db
from base.workflow.closure import ensure_schema as closure_ensure_schema

router = APIRouter()

_MONTH_RE = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


@router.get("/api/billing/statement")
def billing_statement(request: Request, month: str = "", tenant_id: str = "",
                      principal: dict = Depends(require_auth("dashboard:view"))):
    """月度对账单（CSV 导出，specs/m4-batch specs.md S1/design §1，tasks T03）。

    dashboard:view 鉴权；租户身份=token（query tenant_id 仅允许显式指名本租户）；
    他租户/不存在租户 → 404 E_CROSS_TENANT 响应体逐字节一致（存在性不泄漏，
    与 trace 端点同口径）+1 行 denied；month 非 YYYY-MM → 422（不写审计）。
    逐条四态（billable/pending_24h/rolled_back/disputed——disputed=disputes 表
    关联，PRD-B §10② 暂不计入结算）+汇总阶梯计价（pricing_tiers 租户级 JSON，
    缺省=合成演示默认单档；demo 只计价不收费）+影子期免费说明行。
    """
    request_id = _request_id(request)
    if tenant_id and tenant_id != principal["tenant_id"]:
        _log_denied(request_id, principal["tenant_id"], "E_CROSS_TENANT",
                    "cross_tenant_statement")
        return _error_response("E_CROSS_TENANT", request_id)
    if not _MONTH_RE.fullmatch(month or ""):
        return _error_response("E_VALIDATION", request_id, "month 必须为 YYYY-MM")
    target = tenant_id or principal["tenant_id"]

    from base.billing.meter import (
        DEFAULT_TIERS,
        ensure_pricing_column,
        ensure_schema as meter_ensure_schema,
        tier_cost_cents,
    )
    from apps.service.recompute import STATEMENT_STATUSES, statement_rows

    db = open_tenant_db(target)
    try:
        meter_ensure_schema(db)  # BE- 列迁移幂等（T01）
        rows = db.execute(
            "SELECT billing_id, request_id, session_id, created_at"
            " FROM billable_events").fetchall()
        closure_ensure_schema(db)  # disputes 表运行期建表（幂等）
        disputes = db.execute(
            "SELECT request_id, reason, created_at FROM disputes").fetchall()
    finally:
        db.close()
    table_rows = [{"billing_id": r[0], "request_id": r[1], "session_id": r[2],
                   "created_at": r[3]} for r in rows]
    # disputed 关联=disputes 表当前状态（关联判定不限月）；段落只列本月争议行
    out = statement_rows(AUDIT_PATH, target, month, clock.now(),
                         table_rows,
                         disputed_request_ids={d[0] for d in disputes})

    counts = {s: 0 for s in STATEMENT_STATUSES}
    for r in out:
        counts[r["status"]] += 1
    conn = _platform_conn()
    try:
        ensure_pricing_column(conn)
        prow = conn.execute(
            "SELECT pricing_tiers FROM tenant_config WHERE tenant_id=?",
            (target,)).fetchone()
    finally:
        conn.close()
    tiers = json.loads(prow[0]) if prow and prow[0] else DEFAULT_TIERS
    total = tier_cost_cents(counts["billable"], tiers)

    buf = _io.StringIO()
    buf.write("# 合成演示数据 · 规则替身（非模型判定）· 只计量不收费 · "
              "月度对账单（自然月）\n")
    buf.write("section=rows\n")
    buf.write("billing_id,session_id,request_id,judged_ts,metered_created_at,"
              "ack_at_24h,status\n")
    writer = _csv.writer(buf, lineterminator="\n")
    for r in out:
        writer.writerow([r["billing_id"] or "", r["session_id"] or "",
                         r["request_id"], r["judged_ts"],
                         r["metered_created_at"], r["ack_at"], r["status"]])
    buf.write("section=summary\n")
    buf.write(f"month,{month}\n")
    buf.write(f"tenant_id,{target}\n")
    for s_name in STATEMENT_STATUSES:
        buf.write(f"{s_name},{counts[s_name]}\n")
    buf.write(f"pricing_tiers,{json.dumps(tiers, ensure_ascii=False)}\n")
    buf.write(f"total_cents,{total}\n")
    buf.write("shadow_note,影子期免费：shadow_mode=1 租户会话零计量不计费"
              "（合成演示数据）\n")
    buf.write("section=disputes\n")
    buf.write("request_id,reason,created_at\n")
    for d in disputes:
        if str(d[2] or "").startswith(month):
            writer.writerow([d[0], d[1], d[2]])
    return Response(content=buf.getvalue(), media_type="text/csv; charset=utf-8")
