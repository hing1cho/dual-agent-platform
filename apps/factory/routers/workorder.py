"""设备工单域路由（A M4-2 T04，specs/a-m4-2-ops-team-roi S2/S3/design §2）。

六端点（POST create/suggest/confirm-fix/close-visit/backfill+GET 列表），全部
require_auth("workorder:manage")（base v1.3.0 加行=knowledge_engineer/admin；
approver ✗ 403+denied 1 行——require_auth 机制）；域守卫前置（错平台租户触库
前 404+denied——D-A1 同款 open_cpq_db 形态）；跨租户/不存在=404 E_CROSS_TENANT
逐字节（WorkOrderNotFound 同族，存在性不泄漏）；422 零审计；成功路径零常规
审计行（知识/工单操作零审计先例，denied 仅拒绝路径）。

检索处置（S2）：suggest=语义工单查询（equipment+故障）→search_factory 谓词
下推复用（带引用 doc_id/version/seq/process）→top1 片段首行为 fix_plan（截取
原文不生成新句，rag 同款纪律）→diagnosed；**零命中=refused+replenish.open_ticket
复用（A M3 幂等机制）——两域工单衔接点仅此一处**（MW 行 replenish_ticket_id
引用 WO- 补录单 id），不编造处置建议。

回填治理（S3）：backfill 仅限 closed（未办结 422 fail closed）；经
base.knowledge.store.create_document 版本链创建 doc_type=policy 新文档（**draft
态**，chunk metadata={equipment_id, fault_mode, source=workorder, wo_id}）；
publish 走既有知识端点治理链——本路由无 publish 字样（无旁路直写，反题测试
承载）；draft 零召回（base 机制）→publish 后同故障检索命中（飞轮闭环）。
时钟注入：now=base.clock.now()（apps/factory 零本地钟直调，契约 §3）。
"""
import json

from fastapi import APIRouter, Depends, Request

from apps.factory.deps import (
    _error_response,
    _factory_pack,
    _log_denied,
    _request_id,
    require_auth,
)
from apps.factory.replenish import ensure_tickets_schema, open_ticket
from apps.factory.search import search_factory
from apps.factory.workorder import (
    IllegalTransition,
    WorkOrderNotFound,
    apply_diagnosis,
    close_visit,
    confirm_fix,
    create_workorder,
    ensure_workorder_schema,
    get_workorder,
    link_replenish_ticket,
    list_workorders,
)
from base import clock
from base.knowledge.chunk import chunk_content
from base.knowledge.store import create_document
from base.packs.loader import LoadError
from base.tenants.db import ScopeError, open_tenant_db

router = APIRouter()

SUGGEST_K = 5  # 处置建议检索窗口（search_factory DEFAULT_K 同值，显式声明）


def _open_workorder_db(tenant_id: str, request_id: str):
    """域守卫+开库（D-A1 同款）：错平台租户触库前 404+denied；工厂租户幂等建
    工单/补录两表（suggest 拒答转补录共用连接）。返回 (db, None|err)。"""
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
    ensure_workorder_schema(db)
    ensure_tickets_schema(db)
    return db, None


def _wo_or_denied(db, tenant_id: str, workorder_id: str, request_id: str):
    """存在性不泄漏（跨租户/不存在同一 404+denied 1 行）——cpq_views
    quote_or_denied 同款形态。返回 (row|None, err|None)。"""
    try:
        row = get_workorder(db, tenant_id, workorder_id)
    except WorkOrderNotFound:
        _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                    "missing_or_cross_tenant_workorder")
        return None, _error_response("E_CROSS_TENANT", request_id)
    return row, None


async def _json_body(request: Request, request_id: str):
    try:
        body = await request.json()
    except Exception:
        return None, _error_response("E_VALIDATION", request_id,
                                     "请求体必须为 JSON")
    if not isinstance(body, dict):
        return None, _error_response("E_VALIDATION", request_id)
    return body, None


@router.post("/api/workorders")
async def workorder_create(request: Request,
                           principal: dict = Depends(
                               require_auth("workorder:manage"))):
    """创建（S2）：MW-<租户号>-<4位序>；status=reported；必填 equipment_id/
    fault_desc（422 fail closed）；成功零常规审计行。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    body, err = await _json_body(request, request_id)
    if err:
        return err
    db, err = _open_workorder_db(tenant_id, request_id)
    if err:
        return err
    try:
        try:
            row = create_workorder(db, tenant_id, body.get("equipment_id"),
                                   body.get("fault_desc"), request_id,
                                   clock.now().isoformat(timespec="seconds"))
        except ValueError as e:
            return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {**row, "request_id": request_id, "synthetic": True}


@router.get("/api/workorders")
def workorder_list(request: Request,
                   principal: dict = Depends(require_auth("workorder:manage"))):
    """本租户工单列表（tenant 谓词入库查询，id 序确定性；读零审计）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = _open_workorder_db(tenant_id, request_id)
    if err:
        return err
    try:
        rows = list_workorders(db, tenant_id)
    finally:
        db.close()
    return {"workorders": rows, "request_id": request_id, "synthetic": True}


@router.post("/api/workorders/{workorder_id}/suggest")
def workorder_suggest(workorder_id: str, request: Request,
                      principal: dict = Depends(require_auth("workorder:manage"))):
    """检索处置建议（S2）：语义查询（equipment+故障）→search_factory 谓词下推
    （带引用）→top1 首行为 fix_plan→diagnosed；零命中=refused+自动建补录工单
    （幂等复用；MW 行引用 WO- 补录单 id=两域衔接唯一出口），不编造处置。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = _open_workorder_db(tenant_id, request_id)
    if err:
        return err
    try:
        row, err = _wo_or_denied(db, tenant_id, workorder_id, request_id)
        if err:
            return err
        query = f"{row['equipment_id']} {row['fault_desc']}"
        # D-T04-2：处置建议=AND 精确匹配 fail closed（零命中即拒答，弱 OR 匹配
        # 不构成处置依据——拒答不编造）；OR 兜底仅 RAG chat 路径（rag.py 不变）
        hits = search_factory(db, query, tenant_id, clock.now(), k=SUGGEST_K,
                              allow_or_fallback=False)
        if row["status"] == "closed":
            # 只读咨询态（D-T04-1）：办结工单不再触发状态迁移/补录建单——建议
            # 仅供参考（回访后复核形态），零状态变更零补录
            return {"workorder_id": workorder_id, "status": row["status"],
                    "refused": not hits,
                    "reason": None if hits else "closed_advisory_no_evidence",
                    "ticket_id": None, "citations": [
                        {"doc_id": h["doc_id"], "version": h["version"],
                         "seq": h["seq"], "process": h["process"]}
                        for h in hits[:3]],
                    "request_id": request_id, "synthetic": True}
        if not hits:
            ticket = open_ticket(db, tenant_id, query, request_id,
                                 clock.now().isoformat(timespec="seconds"))
            link_replenish_ticket(db, tenant_id, workorder_id, ticket["id"])
            return {"workorder_id": workorder_id, "status": row["status"],
                    "refused": True, "reason": "no_evidence_no_fabrication",
                    "ticket_id": ticket["id"], "citations": [],
                    "request_id": request_id, "synthetic": True}
        citations = [{"doc_id": h["doc_id"], "version": h["version"],
                      "seq": h["seq"], "process": h["process"]}
                     for h in hits[:3]]
        text_row = db.execute(
            "SELECT text FROM knowledge_chunks WHERE doc_id=? AND version=?"
            " AND seq=?", (hits[0]["doc_id"], hits[0]["version"],
                           hits[0]["seq"])).fetchone()
        fix_plan = text_row[0].splitlines()[0].strip() if text_row else ""
        d = apply_diagnosis(db, tenant_id, workorder_id, fix_plan, citations,
                            clock.now().isoformat(timespec="seconds"))
    finally:
        db.close()
    return {"workorder_id": workorder_id, "status": d["status"],
            "refused": False, "fix_plan": d["fix_plan"],
            "citations": citations, "request_id": request_id,
            "synthetic": True}


@router.post("/api/workorders/{workorder_id}/confirm-fix")
async def workorder_confirm_fix(workorder_id: str, request: Request,
                                principal: dict = Depends(
                                    require_auth("workorder:manage"))):
    """处置确认（S2）：reported/diagnosed→fix_confirmed；处置摘要必填（回填
    素材）；closed 终态再确认=422（双步门/终态反题承载）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    body, err = await _json_body(request, request_id)
    if err:
        return err
    db, err = _open_workorder_db(tenant_id, request_id)
    if err:
        return err
    try:
        _, err = _wo_or_denied(db, tenant_id, workorder_id, request_id)
        if err:
            return err
        try:
            row = confirm_fix(db, tenant_id, workorder_id,
                              body.get("fix_summary"),
                              clock.now().isoformat(timespec="seconds"))
        except IllegalTransition as e:
            return _error_response("E_VALIDATION", request_id, str(e))
        except ValueError as e:
            return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {**row, "request_id": request_id, "synthetic": True}


@router.post("/api/workorders/{workorder_id}/close-visit")
def workorder_close_visit(workorder_id: str, request: Request,
                          principal: dict = Depends(
                              require_auth("workorder:manage"))):
    """回访办结（S2 两步门）：仅 fix_confirmed→closed（未 confirm 直接 close=
    422 IllegalTransition 缺处置确认不闭合）；closed_at=注入钟。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = _open_workorder_db(tenant_id, request_id)
    if err:
        return err
    try:
        _, err = _wo_or_denied(db, tenant_id, workorder_id, request_id)
        if err:
            return err
        try:
            row = close_visit(db, tenant_id, workorder_id,
                              clock.now().isoformat(timespec="seconds"))
        except IllegalTransition as e:
            return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {**row, "request_id": request_id, "synthetic": True}


@router.post("/api/workorders/{workorder_id}/backfill")
def workorder_backfill(workorder_id: str, request: Request,
                       principal: dict = Depends(
                           require_auth("workorder:manage"))):
    """办结回填走治理（S3）：仅 closed（未办结 422）；处置记录结构化 dict
    （equipment_id/故障模式/处置摘要/工单引用）→base.knowledge.store 版本链
    创建 doc_type=policy 新文档（draft 态；chunk metadata 素材四键）；publish
    走既有知识端点（本路由无 publish 字样=无旁路，反题测试承载）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = _open_workorder_db(tenant_id, request_id)
    if err:
        return err
    try:
        row, err = _wo_or_denied(db, tenant_id, workorder_id, request_id)
        if err:
            return err
        if row["status"] != "closed" or not row["fix_summary"]:
            return _error_response("E_VALIDATION", request_id,
                                   "回填仅限已办结工单（closed+处置摘要）")
        fault_mode = row["fault_desc"]
        title = (f"{row['equipment_id']} {fault_mode} 处置记录"
                 f"（合成演示数据）")
        content = (
            f"设备：{row['equipment_id']}\n"
            f"故障模式：{fault_mode}\n"
            f"处置摘要：{row['fix_summary']}\n"
            f"工单引用：{row['id']}（合成演示数据）")
        record = {"equipment_id": row["equipment_id"], "fault_mode": fault_mode,
                  "fix_summary": row["fix_summary"], "wo_id": row["id"]}
        chunks = [
            dict(c, metadata={"equipment_id": record["equipment_id"],
                              "fault_mode": record["fault_mode"],
                              "source": "workorder",
                              "wo_id": record["wo_id"]})
            for c in chunk_content("policy", title, content)]
        doc = create_document(db, tenant_id, "policy", title, content, chunks,
                              now=clock.now().isoformat(timespec="seconds"))
    finally:
        db.close()
    return {"workorder_id": workorder_id, "doc_id": doc["id"],
            "status": doc["status"], "version": doc["version"],
            "record": record, "request_id": request_id, "synthetic": True}
