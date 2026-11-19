"""A 补录工单端点（specs/a-m3-qa-eval S3/design §3）。

GET /api/replenish（本租户列表）/POST /api/replenish/{ticket_id}/retest（同题
复测，唯一关闭出口）——均 require_auth("knowledge:manage")（RBAC=A M1 矩阵零
改动：admin/knowledge_engineer ✓、approver ✗ 403——**D-T03-1**：S3 括注
"knowledge_engineer 越权=403"与 A M1 矩阵冲突，按 S7/D-T07-1 控制口径
"RBAC=A M1 矩阵"执行，交审计定性）。

错误映射=knowledge 域同构：未知/跨租户工单=404 E_CROSS_TENANT 两响应逐字节一致
（存在性不泄漏）；工单操作审计=design §3：retest 成功路径恰 1 行 step=retested
（detail={ticket_id, resolution}；session_id=null 同 denied 先例——工单操作无会
话），列表/建单零额外审计行（建单随 chat responded 行承载 ticket_id）。
"""
from fastapi import APIRouter, Depends, Request

from apps.factory.deps import (
    AUDIT_PATH,
    _error_response,
    _request_id,
    require_auth,
)
from apps.factory.replenish import (
    TicketNotFound,
    ensure_tickets_schema,
    list_tickets,
    retest as ticket_retest,
)
from base import clock
from base.audit.log import log_step
from base.tenants.db import open_tenant_db

router = APIRouter()


def _open_factory_db(tenant_id: str):
    db = open_tenant_db(tenant_id)
    ensure_tickets_schema(db)  # 幂等（跨租户库首次触达同建，B 租户库零业务行）
    return db


@router.get("/api/replenish")
def replenish_list(request: Request,
                   principal: dict = Depends(require_auth("knowledge:manage"))):
    """本租户工单列表（tenant 谓词入库查询；知识操作零审计常规行先例）。"""
    request_id = _request_id(request)
    db = _open_factory_db(principal["tenant_id"])
    try:
        tickets = list_tickets(db, principal["tenant_id"])
    finally:
        db.close()
    return {"tickets": tickets, "request_id": request_id}


@router.post("/api/replenish/{ticket_id}/retest")
def replenish_retest(ticket_id: str, request: Request,
                     principal: dict = Depends(require_auth("knowledge:manage"))):
    """同题复测（S3）：以工单 query_text 原文重跑 RAG 路径；答出（resolved+
    citations 非空）→工单 resolved/retest_green；仍拒→open 保持，响应如实。
    审计恰 1 行 step=retested（design §3）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db = _open_factory_db(tenant_id)
    try:
        try:
            out = ticket_retest(db, ticket_id, tenant_id, clock.now(),
                                rag_fn=lambda q: _rag_for_retest(db, q, tenant_id))
        except TicketNotFound:
            return _error_response("E_CROSS_TENANT", request_id)  # 存在性不泄漏
        log_step(request_id, tenant_id, None, "retested",
                 {"ticket_id": ticket_id, "resolution": out["resolution"]},
                 path=AUDIT_PATH)
    finally:
        db.close()
    out["request_id"] = request_id
    return out


def _rag_for_retest(db, query: str, tenant_id: str) -> dict:
    """复测 RAG 路径（S3：以工单 query_text 原文重跑 S1 路径）——接线 T04 后与
    chat 编排层同源（pack 加载+fallback_answer 话术复用）；本模块独立直调
    _factory_pack 避免循环 import。"""
    from apps.factory.deps import _factory_pack
    from apps.factory.rag import rag_answer

    pack, _pack_version = _factory_pack(tenant_id)
    return rag_answer(db, query, tenant_id, clock.now(), pack)
