"""workflow 域路由（REF1 T09，specs/refactor1-batch design §3 ⑤）：
reopen/approve/labels 端点（B-S8 售后 + F-07 审批 + D5 真值直录）。

端点原文自 main.py 逐字搬移（S3：行为/审计形状/错误包络/存在性不泄漏逐位不变）；
labels 回写走 base.workflow.labels.write_label 唯一出口（T01 口径延续）。
"""
from fastapi import APIRouter, Depends, Request

from apps.service.deps import (
    _error_response,
    _log_denied,
    _request_id,
    require_auth,
)
from base import clock
from base.tenants.db import open_tenant_db
from base.workflow.approval import ApprovalError, approve_refund
from base.workflow.closure import (
    IllegalTransition as ClosureIllegalTransition,  # 别名：knowledge.store 同名异常并存
    ensure_schema as closure_ensure_schema,
    get_after_sales as closure_get_after_sales,
    reopen_after_sales as closure_reopen_after_sales,
)
from base.workflow.labels import (
    LABEL_SOURCES,
    REOPEN_PLACEHOLDER,
    write_label,
)

router = APIRouter()


@router.post("/api/after_sales/{after_sales_id}/reopen")
async def after_sales_reopen(after_sales_id: str, request: Request,
                             principal: dict = Depends(require_auth("chat:send"))):
    """办结后 24h 内重开（FR-B05，specs.md S2，design §6）。

    now 由装配层注入（契约 §3 时钟注入：reducer 纯函数，本端点=注入边界）；
    窗内 → 200 迁移结果+回滚 request 列表（供 recompute 排除对账，误差 0）；
    超窗/非法迁移 → 422（重开超窗走人工通道）；工单不存在/他租户 → 404
    存在性不泄漏（与知识端点同口径）。422/404 不写审计（C02 口径）。
    REF1 T01（specs/refactor1-batch specs.md S1）：body 增可选 reopen_reason
    （回滚语义零改动）→ 迁移成功后 labels 自动写一行(source=reopen,
    label=reopen_reason，缺省=占位「（未提供原因）」——真值不允许蒸发；
    labeler=principal；人工事件回写 synthetic=0）。
    """
    request_id = _request_id(request)
    reopen_reason = None
    try:
        body = await request.json()
        if isinstance(body, dict):
            v = body.get("reopen_reason")
            if isinstance(v, str) and v.strip():
                reopen_reason = v.strip()
    except Exception:
        reopen_reason = None  # 无/非法 body=缺省占位路径（S1）
    db = open_tenant_db(principal["tenant_id"])
    try:
        closure_ensure_schema(db)
        if closure_get_after_sales(db, after_sales_id) is None:
            return _error_response("E_CROSS_TENANT", request_id)  # 存在性不泄漏
        info = closure_reopen_after_sales(db, after_sales_id, clock.now())
        write_label(db, source="reopen",
                    label=reopen_reason or REOPEN_PLACEHOLDER,
                    labeler=principal["principal_id"], now=clock.now(),
                    request_id=request_id, synthetic=0)
    except ClosureIllegalTransition:
        return _error_response("E_VALIDATION", request_id,
                               "非法状态迁移（重开超窗走人工通道）")
    finally:
        db.close()
    return {"after_sales_id": info["after_sales_id"], "state": info["state"],
            "session_id": info["session_id"],
            "rolled_back": info["rolled_back"], "synthetic": True,
            "request_id": request_id}


@router.post("/api/refunds/{request_id}/approve")
async def refund_approve(request_id: str, request: Request,
                         principal: dict = Depends(require_auth("admin:approve"))):
    """退款审批（F-07 审批分离，specs.md S4，design §3/§6）。

    鉴权=admin:approve（仅 admin；svc 白名单不含→403）；自批自签/发起不可证 →
    403 E_FORBIDDEN + denied 审计（自批路径 reason=self_approval_or_unproven）；
    退款不存在/他租户 → 404 存在性不泄漏。422/404 不写审计（C02 口径）。
    REF1 T01（specs/refactor1-batch specs.md S1）：body 增可选 resolution
    （审批语义零改动）→ 审批成功后 labels(source=approve, label=resolution)；
    不带 resolution 零 labels 行；审批被拒不写。
    """
    request_id_of_call = _request_id(request)
    resolution = None
    try:
        body = await request.json()
        if isinstance(body, dict):
            v = body.get("resolution")
            if isinstance(v, str) and v.strip():
                resolution = v.strip()
    except Exception:
        resolution = None
    db = open_tenant_db(principal["tenant_id"])
    try:
        closure_ensure_schema(db)
        exists = db.execute("SELECT 1 FROM refunds WHERE request_id=?",
                            (request_id,)).fetchone()
        if exists is None:
            return _error_response("E_CROSS_TENANT", request_id_of_call)
        result = approve_refund(db, request_id, principal, clock.now())
        if resolution is not None:
            write_label(db, source="approve", label=resolution,
                        labeler=principal["principal_id"], now=clock.now(),
                        request_id=request_id, synthetic=0)
    except ApprovalError as e:
        _log_denied(request_id_of_call, principal["tenant_id"], "E_FORBIDDEN",
                    "self_approval_or_unproven_initiator")
        return _error_response("E_FORBIDDEN", request_id_of_call, str(e))
    finally:
        db.close()
    return {**result, "synthetic": True, "request_id": request_id_of_call}


@router.post("/api/labels")
async def labels_direct(req: Request,
                        principal: dict = Depends(require_auth("labels:write"))):
    """labels 直录端点（REF1 T01，specs/refactor1-batch specs.md S1 第 3 条）。

    RBAC=labels:write（admin+agent；viewer/svc 403+denied 审计由 require_auth
    机制写）；source 四枚举越界/label 空 → 422（不写审计，C02 口径）；
    request_id 可空（case-only 抽检先例）；非空时须属本租户 messages——
    他租户/不存在 → 404 E_CROSS_TENANT 两响应逐字段一致（存在性不泄漏，
    trace 端点同款）+1 行 denied。人工直录 synthetic=0（人工真值，D5 列语义）。
    """
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")
    source = body.get("source")
    label = body.get("label")
    rid = body.get("request_id")
    if source not in LABEL_SOURCES:
        return _error_response("E_VALIDATION", request_id,
                               "source 非法（reopen/approve/escalation_closed/抽检）")
    if not isinstance(label, str) or not label.strip():
        return _error_response("E_VALIDATION", request_id, "label 必备（非空）")
    if rid is not None and not isinstance(rid, str):
        return _error_response("E_VALIDATION", request_id, "request_id 类型非法")
    db = open_tenant_db(principal["tenant_id"])
    try:
        if rid is not None:
            owned = db.execute("SELECT 1 FROM messages WHERE request_id=?",
                               (rid,)).fetchone()
            if not owned:
                # 存在性不泄漏：他租户与不存在同响应（trace 端点同款）
                _log_denied(request_id, principal["tenant_id"], "E_CROSS_TENANT",
                            "cross_tenant_or_missing_request")
                return _error_response("E_CROSS_TENANT", request_id)
        info = write_label(db, source=source, label=label.strip(),
                           labeler=principal["principal_id"], now=clock.now(),
                           request_id=rid, synthetic=0)
    finally:
        db.close()
    return {"ok": True, "label_id": info["id"], "source": source,
            "synthetic": False, "request_id": request_id}
