"""CPQ 报价域路由（A M4-1 T07，specs/a-m4-1-cpq S1/S5–S8/design §5）。

端点×RBAC×审计=design §5 表逐字（11 端点）。审计=契约 §6 第 11 例 cpq_event
逐字（session_id=null；不写 trace——verify_traces 由 runner 清场取证序列承载）；
签发计量=metered(quote_issued)（状态先行计量随后，S6）。域守卫/404 存在性不
泄漏/审计行=cpq_views 支撑三件委托（T11 拆分）；422 零审计；403=denied 1 行。
"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from apps.factory.costing import quick_estimate
from apps.factory.deps import (
    AUDIT_PATH,
    _error_response,
    _factory_pack,
    _log_denied,
    _request_id,
    require_auth,
)
from apps.factory.cpq_views import (
    build_explanation,
    build_explanation_html,
    cpq_event,
    layers_of,
    ontology_for,
    open_cpq_db,
    process_card_ref,
    quote_or_denied,
    rate_card_obj,
    tenant_no,
)
from apps.factory.quotes import (
    ApprovalError,
    IllegalTransition,
    create_quote,
    ensure_quotes_schema,
    issue_quote,
    record_outcome,
    verify_quote,
)
from apps.factory.ratecard import (
    RateCardAlreadyPublished,
    get_rate_card,
    latest_published,
    list_rate_cards,
    publish_rate_card,
)
from base import clock
from base.audit.log import log_step
from base.billing.meter import record_event
from base.packs.loader import LoadError
from base.tenants.db import ScopeError, open_tenant_db

router = APIRouter()

# 快估响应/标注常量（specs S4/design §5 逐字）
_QUICK_REFUSED = {"refused": True,
                  "reason": "difficult_tier_quick_track_disabled",
                  "synthetic": True}
SEASON_MONTHS = frozenset({11, 12})  # 询盘月份旺季集（S3 冻结；costing/cpq_views 同值）


def cpq_event(request_id: str, tenant_id: str, detail: dict) -> None:
    """cpq_event 审计 1 行（契约 §6 第 11 例；session_id=null；不写 trace）。"""
    log_step(request_id, tenant_id, None, "cpq_event", detail, path=AUDIT_PATH)


@router.get("/api/rate-cards")
def rate_cards_list(request: Request,
                    principal: dict = Depends(require_auth("dashboard:view"))):
    """本租户全部版本行（版本升序确定性；读零审计）。"""
    request_id = _request_id(request)
    db, err = open_cpq_db(principal["tenant_id"], request_id)
    if err:
        return err
    try:
        rows = list_rate_cards(db)
    finally:
        db.close()
    return {"rate_cards": rows, "request_id": request_id, "synthetic": True}


@router.post("/api/rate-cards/{version}/publish")
def rate_card_publish(version: str, request: Request,
                      principal: dict = Depends(require_auth("knowledge:manage"))):
    """发布（S1）：draft→published（published_at=注入 now）；已发布 422；不存在
    404 存在性不泄漏；cpq_event(rate_card_published) 1 行。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        try:
            out = publish_rate_card(db, version, clock.now())
        except RateCardAlreadyPublished:
            return _error_response("E_VALIDATION", request_id,
                                   "费率卡已发布（版本链追加不改写）")
        except KeyError:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                        "missing_rate_card_version")
            return _error_response("E_CROSS_TENANT", request_id)
        cpq_event(request_id, tenant_id,
                   {"event": "rate_card_published", "quote_id": None,
                    "rate_card_version": version, "from": "draft",
                    "to": "published"})
    finally:
        db.close()
    return {**out, "request_id": request_id, "synthetic": True}


# ============ 询盘与快估（S4/S5） ============
@router.post("/api/inquiries")
async def inquiry_create(request: Request,
                         principal: dict = Depends(require_auth("quote:write"))):
    """建询盘（S5）：part 不在本体照常建单（询盘本身有效，匹配失败在报价环节
    拒答）；INQ-<租户号>-<4位序>；零审计行（询盘行自身=trail，B workflow 先例）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    try:
        body = await request.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id)
    part_no = body.get("part_no")
    qty = body.get("qty")
    requirements = body.get("requirements")
    if not isinstance(part_no, str) or not part_no.strip() \
            or not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0 \
            or (requirements is not None and not isinstance(requirements, str)):
        # SEC1 T09/S10：requirements 类型校验（{} 等非串 422 写库前——审计 Should 18）
        return _error_response("E_VALIDATION", request_id)
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        row = db.execute("SELECT MAX(CAST(SUBSTR(id, -4) AS INTEGER))"
                         " FROM factory_inquiries WHERE tenant_id=?",
                         (tenant_id,)).fetchone()
        inq_id = f"INQ-{tenant_no(tenant_id)}-{(row[0] or 0) + 1:04d}"
        db.execute(
            "INSERT INTO factory_inquiries(id, tenant_id, part_no, qty,"
            " requirements, status, created_by, created_at, synthetic)"
            " VALUES(?,?,?,?,'open',?,?,?,1)",
            (inq_id, tenant_id, part_no, qty, requirements,
             principal.get("principal_id"),
             clock.now().isoformat(timespec="seconds")))
        db.commit()
    finally:
        db.close()
    return {"id": inq_id, "tenant_id": tenant_id, "part_no": part_no,
            "qty": qty, "status": "open", "request_id": request_id,
            "synthetic": True}



@router.post("/api/inquiries/{inquiry_id}/quick-estimate")
def inquiry_quick_estimate(inquiry_id: str, request: Request,
                           principal: dict = Depends(require_auth("quote:write"))):
    """快估（S4）：可快估档=五层合计×2.5（默认参数直算）；难档 refused 不给假数；
    纯计算零审计行（不落任何状态行）；part 不在本体=422 拒答不编造。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        row = db.execute(
            "SELECT part_no, qty, created_at FROM factory_inquiries"
            " WHERE id=? AND tenant_id=?", (inquiry_id, tenant_id)).fetchone()
        if row is None:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                        "missing_or_cross_tenant_inquiry")
            return _error_response("E_CROSS_TENANT", request_id)
        part_no, qty = row[0], row[1]
        onto = ontology_for(db, part_no)
        if onto is None:
            return _error_response("E_VALIDATION", request_id,
                                   "process_match_failed")
        part, route, equip, material = onto
        out = quick_estimate(part, route, equip, material,
                             rate_card_obj(db), qty)
    finally:
        db.close()
    if out is None:
        return {**_QUICK_REFUSED}
    return {**out, "synthetic": True}


# ============ 报价（S5–S8） ============
@router.post("/api/quotes")
async def quote_create(request: Request,
                       principal: dict = Depends(require_auth("quote:write"))):
    """报价草稿（S5）：工艺匹配本体路线+费率卡 latest_published→正式轨五层明细
    （快估不进签发=结构性排除）；匹配失败 422 process_match_failed 拒答不编造；
    cpq_event(quote_created) 1 行。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    try:
        body = await request.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict) or not isinstance(body.get("inquiry_id"), str):
        return _error_response("E_VALIDATION", request_id)
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        inq = db.execute(
            "SELECT part_no, qty, created_at FROM factory_inquiries"
            " WHERE id=? AND tenant_id=?",
            (body["inquiry_id"], tenant_id)).fetchone()
        if inq is None:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                        "missing_or_cross_tenant_inquiry")
            return _error_response("E_CROSS_TENANT", request_id)
        part_no, qty, created_at = inq
        onto = ontology_for(db, part_no)
        if onto is None:
            return _error_response("E_VALIDATION", request_id,
                                   "process_match_failed")
        part, route, equip, material = onto
        season = 1 if int(created_at[5:7]) in SEASON_MONTHS else 0
        repeat = 1 if db.execute(
            "SELECT 1 FROM factory_quotes WHERE tenant_id=? AND part_no=?"
            " LIMIT 1", (tenant_id, part_no)).fetchone() else 0
        try:
            q = create_quote(db, tenant_id, body["inquiry_id"], part, route,
                             equip, material, rate_card_obj(db), qty,
                             season, repeat,
                             created_by=principal.get("principal_id"),
                             now=clock.now(),
                             process_card_ref=process_card_ref(db, part_no))
        except ValueError:
            return _error_response("E_VALIDATION", request_id,
                                   "process_match_failed")
        cpq_event(request_id, tenant_id,
                   {"event": "quote_created", "quote_id": q["id"],
                    "rate_card_version": q["rate_card_version"], "from": None,
                    "to": "draft"})
    finally:
        db.close()
    return {**{k: q[k] for k in ("id", "tenant_id", "inquiry_id", "part_no",
                                 "qty", "status", "rate_card_version",
                                 "total_cents", "created_by", "created_at")},
            "layers": q["layers"], "request_id": request_id,
            "synthetic": True}


@router.get("/api/quotes/{quote_id}")
def quote_detail(quote_id: str, request: Request,
                 principal: dict = Depends(require_auth("dashboard:view"))):
    """报价单全量（S5：五层明细逐行金额+inputs+refs+审批记录+状态+费率卡版本；
    读零审计）。"""
    request_id = _request_id(request)
    db, err = open_cpq_db(principal["tenant_id"], request_id)
    if err:
        return err
    try:
        q, err = quote_or_denied(db, principal["tenant_id"], quote_id,
                                 request_id)
        if err:
            return err
        q["layers"] = layers_of(db, quote_id)
    finally:
        db.close()
    q["request_id"] = request_id
    return q


@router.post("/api/quotes/{quote_id}/issue")
def quote_issue(quote_id: str, request: Request,
                principal: dict = Depends(require_auth("quote:approve"))):
    """签发（S6）：模块层双重防线（权限+绑定）→draft→issued→审计 2 行
    cpq_event(quote_issued)→metered(quote_issued)（状态先行计量随后）；
    重复签发=422 零审计零计量（幂等保护防刷）。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        _, err = quote_or_denied(db, tenant_id, quote_id, request_id)
        if err:
            return err
        try:
            out = issue_quote(db, quote_id, principal, clock.now())
        except ApprovalError:
            _log_denied(request_id, tenant_id, "E_FORBIDDEN",
                        "quote_issue_rejected")
            return _error_response("E_FORBIDDEN", request_id)
        except IllegalTransition as exc:
            return _error_response("E_VALIDATION", request_id, str(exc))
        cpq_event(request_id, tenant_id,
                   {"event": "quote_issued", "quote_id": quote_id,
                    "rate_card_version": out["rate_card_version"],
                    "from": "draft", "to": "issued"})
        record_event(db, request_id, None, "quote_issued", now=clock.now())
        log_step(request_id, tenant_id, None, "metered",
                 {"event_type": "quote_issued"}, path=AUDIT_PATH)
    finally:
        db.close()
    return {**out, "billable": True, "request_id": request_id,
            "synthetic": True}


@router.get("/api/quotes/{quote_id}/verify")
def quote_verify(quote_id: str, request: Request,
                 principal: dict = Depends(require_auth("dashboard:view"))):
    """验签三态（S7 逐字；读零审计）。"""
    request_id = _request_id(request)
    db, err = open_cpq_db(principal["tenant_id"], request_id)
    if err:
        return err
    try:
        _, err = quote_or_denied(db, principal["tenant_id"], quote_id,
                                 request_id)
        if err:
            return err
        out = verify_quote(db, quote_id, latest_published(db))
    finally:
        db.close()
    return out


@router.get("/api/quotes/{quote_id}/explanation")
def quote_explanation(quote_id: str, request: Request,
                      principal: dict = Depends(require_auth("dashboard:view"))):
    """解释页 JSON（S8）：逐层 {layer,name,amount_cents,公式回放(inputs),
    refs}+历史报价引用（同零件 issued 报价 id 列表）+费率卡版本+总价；读零审计。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        q, err = quote_or_denied(db, tenant_id, quote_id, request_id)
        if err:
            return err
        payload = build_explanation(db, tenant_id, quote_id, q)
    finally:
        db.close()
    return {**payload, "request_id": request_id, "synthetic": True}


@router.get("/api/quotes/{quote_id}/explanation/page")
def quote_explanation_page(quote_id: str, request: Request,
                           principal: dict = Depends(require_auth("dashboard:view"))):
    """解释页 HTML（S8）：widget 内联 HTML 先例形态；页首合成标注（铁律 1）+
    draft 明示"草稿未签发"；可发客户的解释页形态。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        q, err = quote_or_denied(db, tenant_id, quote_id, request_id)
        if err:
            return err
        html = build_explanation_html(q, layers_of(db, quote_id))
    finally:
        db.close()
    return HTMLResponse(html)


@router.post("/api/quotes/{quote_id}/outcome")
async def quote_outcome(quote_id: str, request: Request,
                        principal: dict = Depends(require_auth("quote:write"))):
    """回流（S7）：UPSERT 覆盖（一次回访一次事实修正，行数不涨）；回流不自动改
    费率卡；cpq_event(outcome_recorded) 1 行。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    try:
        body = await request.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict) or "won" not in body:
        return _error_response("E_VALIDATION", request_id)
    _am = body.get("actual_minutes")
    if _am is not None and (not isinstance(_am, int) or isinstance(_am, bool)):
        # SEC1 T09/S10：actual_minutes 类型校验（审计 Should 18 写库前 422）
        return _error_response("E_VALIDATION", request_id, "actual_minutes 必须为整数或 null")
    db, err = open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        q, err = quote_or_denied(db, tenant_id, quote_id, request_id)
        if err:
            return err
        out = record_outcome(db, tenant_id, quote_id,
                             won=1 if body.get("won") else 0,
                             reason=body.get("reason"),
                             actual_minutes=body.get("actual_minutes"),
                             actual_yield=body.get("actual_yield"),
                             recorded_by=principal.get("principal_id"),
                             now=clock.now())
        cpq_event(request_id, tenant_id,
                   {"event": "outcome_recorded", "quote_id": quote_id,
                    "rate_card_version": q["rate_card_version"],
                    "from": None, "to": None})
    finally:
        db.close()
    return {**out, "request_id": request_id, "synthetic": True}
