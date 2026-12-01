"""报价小组路由（A M4-2 T05，specs/a-m4-2-ops-team-roi S4/design §3）。

POST /api/team/quote-run（quote:write 发起——approver/admin 不持=403，发起与
审批分离铁律 7 的入口面）：body={inquiry_id, mode?}；编排=apps.factory.team.
run_team（交接审计+trace 全在编排骨架内）；询盘不存在/跨租户=404 存在性不泄漏
（KeyError 族）；422 零审计；成功路径零常规审计行（team_handover=独立链路操作行，
session_id=null，不入 chat 不变式）。

**编排不持 quote:approve**（结构性不可绕过）：本路由无 issue 端点、不调用
issue_quote；签发=人类审批人经既有 POST /factory/api/quotes/{id}/issue
（quote:approve=approver token）——T06 反题亲测承载。
"""
from fastapi import APIRouter, Depends, Request

from apps.factory.deps import (
    _error_response,
    _factory_pack,
    _log_denied,
    _request_id,
    require_auth,
)
from apps.factory.quotes import ensure_quotes_schema
from apps.factory.team import ensure_team_schema, run_team
from base import clock
from base.packs.loader import LoadError
from base.tenants.db import ScopeError, open_tenant_db

router = APIRouter()

TEAM_MODES = ("rule", "model")


def _open_team_db(tenant_id: str, request_id: str):
    """域守卫+开库（D-A1 同款）：错平台租户触库前 404+denied；工厂租户幂等建
    报价/台账表（编排终点落 draft 复用 CPQ 表族）。"""
    try:
        _factory_pack(tenant_id)
    except LoadError:
        _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                    "cross_platform_domain")
        return None, _error_response("E_CROSS_TENANT", request_id)
    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        return None, _error_response("E_TENANT_UNKNOWN", request_id)
    ensure_quotes_schema(db)
    ensure_team_schema(db)
    return db, None


@router.post("/api/team/quote-run")
async def team_quote_run(request: Request,
                         principal: dict = Depends(require_auth("quote:write"))):
    """四站编排发起（S4）：TR- run_id；难档/合规 fail=refused 如实（不给假数）；
    happy path 终点=draft+待人类审批（不签发）；team_handover 恰 3 行+
    trace 子 span 投影对账（成功路径）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    try:
        body = await request.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict) or not isinstance(body.get("inquiry_id"), str) \
            or not body["inquiry_id"].strip():
        return _error_response("E_VALIDATION", request_id)
    mode = body.get("mode", "rule")
    if mode not in TEAM_MODES:
        return _error_response("E_VALIDATION", request_id,
                               "mode 必须为 rule|model")
    collaborative = body.get("collaborative", False)
    if not isinstance(collaborative, bool):
        return _error_response("E_VALIDATION", request_id,
                               "collaborative 必须为布尔")
    db, err = _open_team_db(tenant_id, request_id)
    if err:
        return err
    try:
        exists = db.execute(
            "SELECT 1 FROM factory_inquiries WHERE id=? AND tenant_id=?",
            (body["inquiry_id"], tenant_id)).fetchone()
        if exists is None:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                        "missing_or_cross_tenant_inquiry")
            return _error_response("E_CROSS_TENANT", request_id)
        try:
            out = run_team(db, tenant_id, body["inquiry_id"],
                           principal.get("principal_id"), clock.now(),
                           request_id, mode=mode,
                           collaborative=collaborative)
        except KeyError:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                        "missing_or_cross_tenant_inquiry")
            return _error_response("E_CROSS_TENANT", request_id)
        except ValueError as e:
            return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {**out, "request_id": request_id}
