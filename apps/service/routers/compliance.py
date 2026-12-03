"""合规裁决端点：POST /api/compliance/decide。

生产边界：
- 高置信白名单 → 返回结构化裁决（结论/条款/理由/置信度），不自动执行资金/履约写；
- 低置信/未覆盖/复合题 → 真实创建 handoff 交接单（写库+审计），返回 abstain；
- 租户来自 token，不接受 body 指定；转人工失败时不谎报已转人工。

与 model 轨 / LLM judge 分轨；本端点是规则裁决器的生产入口。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from apps.service.deps import _error_response, _request_id, require_auth
from base.compliance.decision import decide as decide_compliance
from base.tenants.db import ScopeError, open_tenant_db
from base.tools.audit import tenant_scoped_path
from base.tools.registry import execute_tool

router = APIRouter()


@router.post("/api/compliance/decide")
async def compliance_decide(req: Request,
                            principal: dict = Depends(require_auth("chat:send"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict) or not isinstance(body.get("question"), str) \
            or not body["question"].strip():
        return _error_response("E_VALIDATION", request_id, "question 必填且非空")

    tenant_id = principal["tenant_id"]
    text = body["question"].strip()
    d = decide_compliance(text)
    result = {
        "kind": d.kind,
        "label": d.label,
        "article": d.article,
        "reason": d.reason,
        "confidence": d.confidence,
        "abstain": d.abstain,
        "answer": d.to_answer(),
        "handoff_created": False,
    }

    if d.abstain and not body.get("dry_run", False):
        try:
            db = open_tenant_db(tenant_id)
        except ScopeError:
            return _error_response("E_CROSS_TENANT", request_id)
        try:
            out = execute_tool(
                db, "create_handoff",
                {"session_id": body.get("session_id") or request_id,
                 "chat_text": f"合规裁决转人工：{text}（{d.reason}）"},
                request_id=request_id, tenant_id=tenant_id,
                session_id=body.get("session_id") or request_id,
                category="return_eligibility",
                principal_id=principal.get("principal_id"),
                audit_path=tenant_scoped_path("logs/tool_audit.jsonl", tenant_id),
                trace_path=tenant_scoped_path("logs/tool_trace.jsonl", tenant_id),
                state_path=tenant_scoped_path("logs/tool_audit.state", tenant_id),
                refund_audit_path=tenant_scoped_path(
                    "logs/refund_exec_audit.jsonl", tenant_id),
            )
            # 只有真实建单成功才声称已转人工，否则保留 abstain 但不谎报
            result["handoff_created"] = bool(out.get("executed"))
            result["handoff_status"] = out.get("status")
            if not result["handoff_created"]:
                result["answer"] = f"{d.label}；{d.reason}（转人工交接未成功，请人工介入）"
        finally:
            db.close()
    return result
