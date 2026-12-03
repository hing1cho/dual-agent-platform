"""客服工具动作端点：POST /api/tool-actions。

真实操作边界：per-tenant SQLite 沙库写 + 哈希链审计；无外部 API 凭据不发起网络请求。
鉴权沿用现有 chat:send 动作；租户来自 token，不接受 body 指定 tenant_id。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from apps.service.deps import (
    _error_response,
    _request_id,
    require_auth,
)
from base.tools.audit import tenant_scoped_path
from base.tools.orchestrator import handle_question
from base.tenants.db import ScopeError, open_tenant_db

router = APIRouter()


@router.post("/api/tool-actions")
async def tool_actions(req: Request, principal: dict = Depends(require_auth("chat:send"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict) or not isinstance(body.get("text"), str) or not body["text"].strip():
        return _error_response("E_VALIDATION", request_id, "text 必填且非空")

    tenant_id = principal["tenant_id"]
    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        return _error_response("E_CROSS_TENANT", request_id)
    try:
        out = handle_question(
            db, body["text"].strip(),
            request_id=request_id,
            tenant_id=tenant_id,
            session_id=body.get("session_id"),
            principal_id=principal.get("principal_id"),
            dry_run=bool(body.get("dry_run", False)),
            audit_path=tenant_scoped_path("logs/tool_audit.jsonl", tenant_id),
            trace_path=tenant_scoped_path("logs/tool_trace.jsonl", tenant_id),
            state_path=tenant_scoped_path("logs/tool_audit.state", tenant_id),
            refund_audit_path=tenant_scoped_path(
                "logs/refund_exec_audit.jsonl", tenant_id),
        )
    finally:
        db.close()
    return out
