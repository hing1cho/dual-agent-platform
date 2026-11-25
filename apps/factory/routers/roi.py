"""ROI 看板路由（A M4-2 T07，specs/a-m4-2-ops-team-roi S5/design §4）。

GET /api/roi（dashboard:view）：JSON 四指标全重算+口径文档同源（definition/
denominator/window/source per 指标）+窗口（since/until 可选查询参数，until=
注入 now 缺省）；GET /api/roi/view：HTML string.Template 薄层（ADR-007，
cpq_views 先例，页首合成标注+截尾/挂起/口径页内明示）。

本租户谓词（token 唯一租户来源）；域守卫=D-A1 同款（错平台租户 404+denied）；
读零审计；零宿主域 import；时钟注入=base.clock（apps/factory 零本地钟直调）。
"""
import os

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from apps.factory.deps import (
    AUDIT_PATH,
    _error_response,
    _factory_pack,
    _log_denied,
    _request_id,
    require_auth,
)
from apps.factory.quotes import ensure_quotes_schema
from apps.factory.roi import compute_roi, render_roi_view
from base import clock
from base.packs.loader import LoadError
from base.tenants.db import ScopeError, open_tenant_db

router = APIRouter()

# 可选 G-A60 replay 源指针（I-3 / eval_golden.py:47 GA60_PATH 先例）：环境变量只存
# 路径、key 不落盘；缺省/文件不可读/形态非法→compute_roi 既有 suspended 回落。
GOLDEN_RESULTS_PATH_ENV = "ROI_GOLDEN_RESULTS_PATH"


def _golden_results_path():
    """读指针路径（仅路径，不读内容）；缺省返回 None（默认行为逐位不变）。"""
    return os.environ.get(GOLDEN_RESULTS_PATH_ENV) or None


def _open_roi_db(tenant_id: str, request_id: str):
    """域守卫+开库（D-A1 同款）：错平台租户触库前 404+denied；工厂租户幂等
    建报价族表（重算面依赖）。返回 (db, None|err)。"""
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
    return db, None


@router.get("/api/roi")
def roi_metrics(request: Request,
                principal: dict = Depends(require_auth("dashboard:view"))):
    """ROI JSON（S5）：四指标全重算+口径文档同源+窗口；since/until=可选查询
    参数（ISO 串，ISO 字典序=时间序）；读零审计。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    since = request.query_params.get("since") or None
    until = request.query_params.get("until") or None
    db, err = _open_roi_db(tenant_id, request_id)
    if err:
        return err
    try:
        now = clock.now()
        golden_path = _golden_results_path()
        try:
            if golden_path:
                payload = compute_roi(db, tenant_id, AUDIT_PATH, now,
                                      since=since, until=until,
                                      golden_results_path=golden_path)
            else:
                payload = compute_roi(db, tenant_id, AUDIT_PATH, now,
                                      since=since, until=until)
        except ValueError as e:
            return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {**payload, "request_id": request_id}


@router.get("/api/roi/view")
def roi_view(request: Request,
             principal: dict = Depends(require_auth("dashboard:view"))):
    """ROI HTML（S5）：string.Template 薄层+页首合成标注+截尾/挂起/口径页内
    明示（B-S11 先例形态）；读零审计。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    since = request.query_params.get("since") or None
    until = request.query_params.get("until") or None
    db, err = _open_roi_db(tenant_id, request_id)
    if err:
        return err
    try:
        golden_path = _golden_results_path()
        if golden_path:
            payload = compute_roi(db, tenant_id, AUDIT_PATH, clock.now(),
                                  since=since, until=until,
                                  golden_results_path=golden_path)
        else:
            payload = compute_roi(db, tenant_id, AUDIT_PATH, clock.now(),
                                  since=since, until=until)
        html = render_roi_view(payload)
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return HTMLResponse(html)
