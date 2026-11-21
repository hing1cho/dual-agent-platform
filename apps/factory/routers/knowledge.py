"""A 知识域路由（A M2 T07，specs/a-m2-knowledge S7/design §4）。

端点：POST /api/knowledge/documents（JSON 直存 | base64 PDF 上传→S2 解析→字段
入库；解析失败=422 E_VALIDATION+逐字段缺失报告（包络 message 承载），不入库）、
PUT documents/{id}（新版本）、POST publish（body 可选 published_processes）、
POST deprecate、GET search（S6 谓词下推检索）。

错误映射与 B 侧同构独立实现（apps/service/routers/knowledge.py 同形状）：
未知/跨租户文档=404 E_CROSS_TENANT（存在性不泄漏）；IllegalTransition=422；
ValueError=422 str(e)；知识操作零审计常规行（B-S5 先例=A M2 同口径，
design §4）；denied 复用 require_auth 机制（403/401 各 1 行）。

RBAC=A M1 矩阵（S7 控制口径）：manage=knowledge:manage（admin/knowledge_engineer），
search=knowledge:search（admin/knowledge_engineer）——**D-T07-1**：S7 括注
"knowledge:search=knowledge_engineer/approver/admin_f1"与 A M1 签收矩阵
（rbac.py+test_factory_rbac.py EXPECTED_A 逐字：approver 无 knowledge:search）
冲突，矩阵改动零授权→按矩阵执行（approver search=403），申报交审计定性。

doc_type=process_card（S5；D-T06-1 base LEGAL 加枚举值）；分块=chunking.
chunk_process_card（工序段+metadata）；效期/工序白名单=set_ext_valid_to/
set_published_processes（factory_knowledge_ext 附属表，design §3）；now=base.clock
（apps/factory 零本地钟直调——契约 §3 时钟铁律）。
"""
import base64
import binascii
import os
import tempfile

from fastapi import APIRouter, Depends, Request

from apps.factory.chunking import chunk_process_card
from apps.factory.deps import (
    _error_response,
    _request_id,
    require_auth,
    require_platform,
)
from apps.factory.importers import import_rows
from apps.factory.parse import FIELDS as PARSE_FIELDS, parse_pdf
from apps.factory.search import (
    ensure_factory_schema,
    search_factory,
    set_ext_valid_to,
    set_published_processes,
)
from base import clock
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


def _open_knowledge_db(tenant_id: str):
    """打开租户库+幂等 ensure 知识系表（base 三表+FTS+factory ext 附属表）。"""
    db = open_tenant_db(tenant_id)
    kb_ensure_schema(db)
    ensure_factory_schema(db)
    return db


def _missing_fields(fields: dict) -> list:
    return [k for k in PARSE_FIELDS if not (fields or {}).get(k)]


def _field_report(fields: dict) -> str:
    missing = _missing_fields(fields)
    if not missing:
        return "字段齐全"
    return "缺失字段: " + ", ".join(missing)


def _create_from_upload(db, tenant_id: str, body: dict, request_id: str):
    """base64 上传形态：解码→临时文件→S2 解析→字段入库（失败=422 不入库）。"""
    content_b64 = body.get("content_b64")
    if not isinstance(content_b64, str):
        return _error_response("E_VALIDATION", request_id, "content_b64 必须为字符串")
    try:
        pdf_bytes = base64.b64decode(content_b64, validate=True)
    except (binascii.Error, ValueError):
        return _error_response("E_VALIDATION", request_id, "content_b64 解码失败")
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(pdf_bytes)
            tmp_path = tmp.name
        parsed = parse_pdf(tmp_path)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
    fields = parsed["fields"]
    if not parsed["text_layer"]:
        # 扫描件形态（S2：不抛不编造；S7：解析失败=422 逐字段缺失报告，不入库）
        return _error_response(
            "E_VALIDATION", request_id,
            "解析失败（无文本层，影像走人工补录），" + _field_report(fields))
    if not fields or "工序路线" not in fields:
        # 无可抽取字段或工序路线缺失（分块不可能）=解析失败，不入库
        return _error_response("E_VALIDATION", request_id,
                               "解析失败，" + _field_report(fields))
    title = body.get("filename") or fields.get("名称") or "未命名工艺卡"
    content = "\n".join(f"{k}：{v}" for k, v in fields.items())
    chunks = chunk_process_card({"title": title, "content": content,
                                 "fields": fields})
    doc = create_document(db, tenant_id, "process_card", title, content, chunks)
    set_ext_valid_to(db, doc["id"], fields.get("效期止"))
    return doc, fields


@router.post("/api/knowledge/documents")
async def kb_create(req: Request,
                    principal: dict = Depends(require_auth("knowledge:manage")),
                    _pg: None = Depends(require_platform("factory"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")
    tenant_id = principal["tenant_id"]
    db = _open_knowledge_db(tenant_id)
    try:
        if "content_b64" in body:
            result = _create_from_upload(db, tenant_id, body, request_id)
            if isinstance(result, tuple):  # (doc, fields) 入库成功
                doc, fields = result
                return {"id": doc["id"], "status": doc["status"],
                        "version": doc["version"],
                        "parsed_fields": fields,
                        "missing_fields": _missing_fields(fields),
                        "synthetic": True, "request_id": request_id}
            return result  # 422 错误响应（不入库）
        # JSON 直存形态（S7 ①：title/content/process_card 结构化字段）
        title = body.get("title")
        content = body.get("content")
        fields = body.get("fields")
        if not isinstance(title, str) or not title.strip():
            return _error_response("E_VALIDATION", request_id, "title 不能为空")
        if not isinstance(content, str) or not content.strip():
            return _error_response("E_VALIDATION", request_id, "content 不能为空")
        if not isinstance(fields, dict):
            return _error_response("E_VALIDATION", request_id,
                                   "fields 必须为 process_card 结构化字段对象")
        if not fields.get("工序路线"):
            return _error_response("E_VALIDATION", request_id,
                                   "工序路线缺失（工艺卡入库必填，分块不可能）")
        _vt = fields.get("效期止")
        if _vt is not None and not isinstance(_vt, str):
            # SEC1 T09/S10：效期止写库前类型校验（零半写入——ext 失败则 doc 不建，
            # 审计 2.11 孤儿 doc 反题）
            return _error_response("E_VALIDATION", request_id,
                                   "效期止 必须为 ISO 日期串或 null")
        chunks = chunk_process_card({"title": title, "content": content,
                                     "fields": fields})
        doc = create_document(db, tenant_id, "process_card", title, content,
                              chunks)
        set_ext_valid_to(db, doc["id"], fields.get("效期止"))
    except IllegalTransition:
        return _error_response("E_VALIDATION", request_id, "非法状态迁移")
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"id": doc["id"], "status": doc["status"], "version": doc["version"],
            "synthetic": True, "request_id": request_id}


@router.put("/api/knowledge/documents/{doc_id}")
async def kb_update(doc_id: str, req: Request,
                    principal: dict = Depends(require_auth("knowledge:manage")),
                    _pg: None = Depends(require_platform("factory"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    content = body.get("content") if isinstance(body, dict) else None
    fields = body.get("fields") if isinstance(body, dict) else None
    change_note = body.get("change_note") if isinstance(body, dict) else ""
    if not isinstance(content, str) or not content.strip():
        return _error_response("E_VALIDATION", request_id, "content 不能为空")
    if not isinstance(fields, dict) or not fields.get("工序路线"):
        return _error_response("E_VALIDATION", request_id,
                               "fields 必含工序路线（工艺卡入库必填）")
    _vt = fields.get("效期止")
    if _vt is not None and not isinstance(_vt, str):
        return _error_response("E_VALIDATION", request_id,
                               "效期止 必须为 ISO 日期串或 null")  # SEC1 S10
    db = _open_knowledge_db(principal["tenant_id"])
    try:
        row = db.execute("SELECT title FROM knowledge_docs WHERE id=?",
                         (doc_id,)).fetchone()
        if row is None:
            return _error_response("E_CROSS_TENANT", request_id)  # 存在性不泄漏
        chunks = chunk_process_card({"title": row[0], "content": content,
                                     "fields": fields})
        doc = update_version(db, doc_id, content, change_note or "", chunks)
        set_ext_valid_to(db, doc_id, fields.get("效期止"))
    except IllegalTransition:
        return _error_response("E_VALIDATION", request_id, "非法状态迁移")
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"id": doc["id"], "status": doc["status"], "version": doc["version"],
            "request_id": request_id}


def _kb_doc_exists(db, doc_id: str) -> bool:
    return db.execute("SELECT 1 FROM knowledge_docs WHERE id=?",
                      (doc_id,)).fetchone() is not None


def _transition(doc_id: str, op: str, req: Request, principal: dict,
                published_processes=None):
    request_id = _request_id(req)
    db = _open_knowledge_db(principal["tenant_id"])
    try:
        if not _kb_doc_exists(db, doc_id):
            return _error_response("E_CROSS_TENANT", request_id)  # 存在性不泄漏
        fn = kb_publish if op == "publish" else kb_deprecate
        doc = fn(db, doc_id)
        if op == "publish":
            set_published_processes(db, doc_id, published_processes)
    except IllegalTransition:
        return _error_response("E_VALIDATION", request_id, "非法状态迁移")
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"id": doc["id"], "status": doc["status"], "version": doc["version"],
            "request_id": request_id}


@router.post("/api/knowledge/documents/{doc_id}/publish")
async def kb_publish_endpoint(doc_id: str, req: Request,
                              principal: dict = Depends(
                                  require_auth("knowledge:manage")),
                              _pg: None = Depends(require_platform("factory"))):
    """发布（S7：body 可选 published_processes，缺省=全部工序；持久化于 ext 表）。"""
    published_processes = None
    try:
        body = await req.json()
        if isinstance(body, dict) and "published_processes" in body:
            published_processes = body.get("published_processes")
            if published_processes is not None and \
                    not isinstance(published_processes, list):
                return _error_response("E_VALIDATION", _request_id(req),
                                       "published_processes 必须为工序名列表")
    except Exception:
        published_processes = None  # 空 body=缺省发布（全部工序）
    return _transition(doc_id, "publish", req, principal, published_processes)


@router.post("/api/knowledge/documents/{doc_id}/deprecate")
def kb_deprecate_endpoint(doc_id: str, req: Request,
                          principal: dict = Depends(
                              require_auth("knowledge:manage")),
                          _pg: None = Depends(require_platform("factory"))):
    return _transition(doc_id, "deprecate", req, principal)


@router.get("/api/knowledge/search")
def kb_search(request: Request, q: str = "",
              principal: dict = Depends(require_auth("knowledge:search")),
              _pg: None = Depends(require_platform("factory"))):
    """S6 谓词下推检索（MATCH+published+tenant+效期+工序白名单同语句）；
    now=base.clock（时钟注入，apps/factory 零本地钟直调）；无命中=200 空列表。"""
    request_id = _request_id(request)
    if not q.strip():
        return _error_response("E_VALIDATION", request_id, "查询不能为空")
    db = _open_knowledge_db(principal["tenant_id"])
    try:
        results = search_factory(db, q, principal["tenant_id"], clock.now())
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"tenant_id": principal["tenant_id"], "results": results,
            "request_id": request_id}


@router.post("/api/knowledge/import-batch")
async def kb_import_batch(req: Request,
                          principal: dict = Depends(
                              require_auth("knowledge:manage")),
                          _pg: None = Depends(require_platform("factory"))):
    """ERP/MES 批量导入（S8）：rows 逐行校验（apps.factory.importers 单口径，
    与 CLI 同源）；invalid 行零入库+per-row 报告；dry_run=true 零入库；
    报告落 logs/imports/<ts>_report.json（可被外部调度器经 CLI 调用——
    Demo 无常驻进程，诚实矩阵标注）。"""
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict) or not isinstance(body.get("rows"), list):
        return _error_response("E_VALIDATION", request_id,
                               "rows 必须为行对象列表")
    dry_run = bool(body.get("dry_run", False))
    db = _open_knowledge_db(principal["tenant_id"])
    try:
        report = import_rows(db, principal["tenant_id"], body["rows"],
                             dry_run=dry_run)
    except ValueError as e:
        return _error_response("E_VALIDATION", request_id, str(e))
    finally:
        db.close()
    return {"report": report, "request_id": request_id}
