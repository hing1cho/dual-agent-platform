"""POC 工作台路由（A M5 T03，specs/a-m5-privatization-poc specs.md S3/design §3）。

端点：POST /api/poc/install-template（machining|maintenance 一键装载）、
GET /api/poc/checklist（开箱四判据机器判据逐项）、GET /api/poc/view（T04 HTML 页）。

RBAC=knowledge:manage（admin/knowledge_engineer；矩阵零改动——EXECUTION-NOTES
§1.2）+域归属守卫 require_platform("factory")（B 租户 404 存在性不泄漏）。
审计=install 成功恰 1 行 poc_installed（契约 §6 第 13 例=变更单②：detail 恰
两键{template,tenant_id}，session_id=null 同 retested/cpq_event 先例，不写
trace，不入 chat 不变式）；错模板名 422 零审计行（422 非安全事件）；checklist
只读零审计行。时钟注入：base.clock.now() 全程（契约 §3）。
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from apps.factory.deps import (
    AUDIT_PATH,
    _error_response,
    _request_id,
    require_auth,
    require_platform,
)
from apps.factory.poc import (
    CHECKLIST_URL,
    build_view_html,
    finalize_checklist,
    install_template,
    run_checklist,
)
from base import clock
from base.audit.log import log_step
from base.packs.loader import LoadError
from base.tenants.db import ScopeError, open_tenant_db

router = APIRouter()


@router.post("/api/poc/install-template")
async def poc_install(req: Request,
                      principal: dict = Depends(require_auth("knowledge:manage")),
                      _pg: None = Depends(require_platform("factory"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict) or not isinstance(body.get("template"), str):
        return _error_response("E_VALIDATION", request_id,
                               "template 必须为字符串（machining|maintenance）")
    tenant_id = principal["tenant_id"]
    template = body["template"]
    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        return _error_response("E_TENANT_UNKNOWN", request_id)
    try:
        try:
            result = install_template(db, tenant_id, template, now=clock.now())
        except (ValueError, LoadError) as e:
            return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    # poc_installed 恰 1 行（第 13 例；每成功安装恰 1 行，幂等重装同记）
    log_step(request_id, tenant_id, None, "poc_installed",
             {"template": result["template"], "tenant_id": tenant_id},
             path=AUDIT_PATH)
    return {"installed": result["installed"],
            "data_reused": result["reused"],
            "template": result["template"],
            "checklist_url": CHECKLIST_URL,
            "request_id": request_id}


@router.get("/api/poc/checklist")
def poc_checklist(request: Request,
                  principal: dict = Depends(require_auth("knowledge:manage")),
                  _pg: None = Depends(require_platform("factory"))):
    """开箱四判据机器判据逐项（只读零审计；任一红=如实 failed+原因，S3）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        return _error_response("E_TENANT_UNKNOWN", request_id)
    try:
        report = finalize_checklist(run_checklist(db, tenant_id, clock.now()))
    finally:
        db.close()
    report["request_id"] = request_id
    return report


@router.get("/api/poc/view")
def poc_view(request: Request,
             principal: dict = Depends(require_auth("knowledge:manage")),
             _pg: None = Depends(require_platform("factory"))):
    """POC 页面（T04，S3"POC 页面"）：模板列表/安装说明/checklist 结果渲染
    （string.Template 薄层=ADR-007/cpq_views 先例；页首合成标注，铁律 1；
    只读零审计行零写库；标注校验=tests/factory pytest 承载，不入 check_labels
    TARGETS——A M1 widget 先例 D-T01-2 同款）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        return _error_response("E_TENANT_UNKNOWN", request_id)
    try:
        report = finalize_checklist(run_checklist(db, tenant_id, clock.now()))
    finally:
        db.close()
    return HTMLResponse(build_view_html(tenant_id, report))
