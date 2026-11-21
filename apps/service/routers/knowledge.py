"""knowledge 域路由（REF1 T06，specs/refactor1-batch design §3 ②）：kb_* 七端点。

端点原文自 main.py 逐字搬移（S3：行为/审计形状/错误包络/存在性不泄漏逐位不变）；
知识操作不写审计 jsonl 常规行（specs 范围注记）；denied 复用 require_auth 机制。
"""
import csv as _csv
import io as _io
import json

from fastapi import APIRouter, Depends, Request

from apps.service.deps import (
    _error_response,
    _request_id,
    require_auth,
    require_platform,
)
from base.knowledge.chunk import chunk_content
from base.knowledge.search import MAX_QUERY_LEN, search as knowledge_search
from base.knowledge.store import (
    IllegalTransition,
    create_document,
    deprecate as kb_deprecate,
    ensure_schema as kb_ensure_schema,
    publish as kb_publish,
    update_version,
)
from base.tenants.db import open_tenant_db

router = APIRouter()


@router.post("/api/knowledge/documents")
async def kb_create(req: Request,
                    principal: dict = Depends(require_auth("knowledge:manage")),
                    _pg: None = Depends(require_platform("service"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")
    doc_type = body.get("doc_type")
    title = body.get("title")
    content = body.get("content")
    if doc_type not in ("faq", "policy"):
        return _error_response("E_VALIDATION", request_id, "doc_type 非枚举")
    if not isinstance(title, str) or not title.strip():
        return _error_response("E_VALIDATION", request_id, "title 不能为空")
    if not isinstance(content, str) or not content.strip():
        return _error_response("E_VALIDATION", request_id, "content 不能为空")
    db = open_tenant_db(principal["tenant_id"])
    try:
        kb_ensure_schema(db)
        doc = create_document(db, principal["tenant_id"], doc_type, title, content,
                              chunk_content(doc_type, title, content))
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"id": doc["id"], "status": doc["status"], "version": doc["version"],
            "content_hash": doc["content_hash"], "synthetic": True,
            "request_id": request_id}


@router.put("/api/knowledge/documents/{doc_id}")
async def kb_update(doc_id: str, req: Request,
                    principal: dict = Depends(require_auth("knowledge:manage")),
                    _pg: None = Depends(require_platform("service"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    content = body.get("content") if isinstance(body, dict) else None
    change_note = body.get("change_note") if isinstance(body, dict) else ""
    if not isinstance(content, str) or not content.strip():
        return _error_response("E_VALIDATION", request_id, "content 不能为空")
    db = open_tenant_db(principal["tenant_id"])
    try:
        kb_ensure_schema(db)
        doc_type = _kb_doc_type(db, doc_id)
        if doc_type is None:
            return _error_response("E_CROSS_TENANT", request_id)  # 存在性不泄漏
        title = _kb_title(db, doc_id)
        doc = update_version(db, doc_id, content, change_note or "",
                             chunk_content(doc_type, title, content))
    except IllegalTransition:
        return _error_response("E_VALIDATION", request_id, "非法状态迁移")
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"id": doc["id"], "status": doc["status"], "version": doc["version"],
            "content_hash": doc["content_hash"], "request_id": request_id}


def _kb_doc(db, doc_id: str):
    """本租户文档行；不存在/他租户 → None（per-tenant DB 结构性隔离）。"""
    row = db.execute("SELECT doc_type, title FROM knowledge_docs WHERE id=?",
                     (doc_id,)).fetchone()
    return row


def _kb_doc_type(db, doc_id: str):
    row = _kb_doc(db, doc_id)
    return row[0] if row else None


def _kb_title(db, doc_id: str):
    return _kb_doc(db, doc_id)[1]


def _kb_transition(doc_id: str, op: str, req: Request, principal: dict):
    """publish/deprecate 共用骨架（design §6 两端点同形状）。"""
    request_id = _request_id(req)
    db = open_tenant_db(principal["tenant_id"])
    try:
        kb_ensure_schema(db)
        if _kb_doc(db, doc_id) is None:
            return _error_response("E_CROSS_TENANT", request_id)  # 存在性不泄漏
        fn = kb_publish if op == "publish" else kb_deprecate
        doc = fn(db, doc_id)
    except IllegalTransition:
        return _error_response("E_VALIDATION", request_id, "非法状态迁移")
    finally:
        db.close()
    return {"id": doc["id"], "status": doc["status"], "version": doc["version"],
            "request_id": request_id}


@router.post("/api/knowledge/documents/{doc_id}/publish")
def kb_publish_endpoint(doc_id: str, req: Request,
                        principal: dict = Depends(require_auth("knowledge:manage")),
                        _pg: None = Depends(require_platform("service"))):
    return _kb_transition(doc_id, "publish", req, principal)


@router.post("/api/knowledge/documents/{doc_id}/deprecate")
def kb_deprecate_endpoint(doc_id: str, req: Request,
                          principal: dict = Depends(require_auth("knowledge:manage")),
                          _pg: None = Depends(require_platform("service"))):
    return _kb_transition(doc_id, "deprecate", req, principal)


@router.get("/api/knowledge/documents")
def kb_list(principal: dict = Depends(require_auth("knowledge:search")),
            _pg: None = Depends(require_platform("service"))):
    """本租户文档列表（含 draft/deprecated 元数据——管理可见≠检索可见）。"""
    db = open_tenant_db(principal["tenant_id"])
    try:
        kb_ensure_schema(db)
        rows = db.execute(
            "SELECT id, doc_type, title, status, current_version, content_hash,"
            " synthetic, created_at, updated_at FROM knowledge_docs"
            " WHERE tenant_id=? ORDER BY id", (principal["tenant_id"],)).fetchall()
    finally:
        db.close()
    return {"tenant_id": principal["tenant_id"],
            "documents": [
                {"id": r[0], "doc_type": r[1], "title": r[2], "status": r[3],
                 "version": r[4], "content_hash": r[5], "synthetic": bool(r[6]),
                 "created_at": r[7], "updated_at": r[8]} for r in rows]}


@router.get("/api/knowledge/search")
def kb_search(request: Request, q: str = "",
              principal: dict = Depends(require_auth("knowledge:search")),
              _pg: None = Depends(require_platform("service"))):
    """检索（S3）：status/租户过滤与 FTS MATCH 同语句；无命中=200 空列表。"""
    request_id = _request_id(request)
    if not q.strip():
        return _error_response("E_VALIDATION", request_id, "查询不能为空")
    if len(q) > MAX_QUERY_LEN:
        return _error_response("E_VALIDATION", request_id, "查询超长")
    db = open_tenant_db(principal["tenant_id"])
    try:
        kb_ensure_schema(db)
        results = knowledge_search(db, q)
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"tenant_id": principal["tenant_id"], "results": results,
            "request_id": request_id}


@router.post("/api/knowledge/import-csv")
async def kb_import_csv(req: Request,
                        principal: dict = Depends(require_auth("knowledge:manage")),
                        _pg: None = Depends(require_platform("service"))):
    """CSV 批量导入（S5，design §3）：表头 title,type,content；每行=1 文档；
    行级错误逐行报明细，合法行不受非法行牵连（部分成功语义）。全脏行=422。"""
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    doc_type = body.get("doc_type") if isinstance(body, dict) else None
    content = body.get("content") if isinstance(body, dict) else None
    if doc_type is not None and doc_type not in ("faq", "policy"):
        return _error_response("E_VALIDATION", request_id, "doc_type 非枚举")
    if not isinstance(content, str) or not content.strip():
        return _error_response("E_VALIDATION", request_id, "content 不能为空")
    rows_in = list(_csv.reader(_io.StringIO(content)))
    if not rows_in or [c.strip() for c in rows_in[0]] != ["title", "type", "content"]:
        return _error_response("E_VALIDATION", request_id,
                               "CSV 表头必须为 title,type,content")
    db = open_tenant_db(principal["tenant_id"])
    results = []
    try:
        kb_ensure_schema(db)
        for i, row in enumerate(rows_in[1:]):
            row_no = i + 1
            if len(row) != 3:
                results.append({"row": row_no, "ok": False,
                                "error": "列数必须为 3"})
                continue
            r_title, r_type, r_content = (c.strip() for c in row)
            eff_type = doc_type or r_type
            if eff_type not in ("faq", "policy"):
                results.append({"row": row_no, "ok": False,
                                "error": "type 非枚举"})
                continue
            if not r_title or not r_content:
                results.append({"row": row_no, "ok": False,
                                "error": "title/content 不能为空"})
                continue
            try:
                doc = create_document(db, principal["tenant_id"], eff_type, r_title,
                                      r_content,
                                      chunk_content(eff_type, r_title, r_content))
                results.append({"row": row_no, "ok": True, "doc_id": doc["id"]})
            except ValueError as e:
                results.append({"row": row_no, "ok": False, "error": str(e)})
        db.commit()
    finally:
        db.close()
    if not any(r["ok"] for r in results):
        return _error_response("E_VALIDATION", request_id,
                               json.dumps(results, ensure_ascii=False))
    return {"results": results, "request_id": request_id}
