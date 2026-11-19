"""CPQ 报价域路由（A M4-1 T07，specs/a-m4-1-cpq specs.md S1/S5–S8/design §5）。

端点×RBAC×审计（design §5 表逐字）：
  GET  /api/rate-cards                       dashboard:view    零额外行（读）
  POST /api/rate-cards/{v}/publish           knowledge:manage  cpq_event 1 行
  POST /api/inquiries                        quote:write       零额外行（行自身=trail）
  POST /api/inquiries/{id}/quick-estimate    quote:write       零行（纯计算；难档 refused）
  POST /api/quotes                           quote:write       cpq_event(quote_created) 1 行
  GET  /api/quotes/{id}（/explanation /page /verify） dashboard:view 零额外行
  POST /api/quotes/{id}/issue                quote:approve     cpq_event+metered 恰 2 行
  POST /api/quotes/{id}/outcome              quote:write       cpq_event 1 行

审计形状（契约 §6 第 11 例 cpq_event 逐字；session_id=null=retested 先例；
**不写 trace**——verify_traces 全量对账由 T11 runner 清场取证序列承载，0013 课三）：
  detail={"event":"<quote_created|quote_issued|rate_card_published|
  outcome_recorded>","quote_id":<Q-…|null>,"rate_card_version":<v…|null>,
  "from":<…|null>,"to":<…|null>}；签发计量=metered(detail={"event_type":
  "quote_issued"})（状态先行计量随后，S6；record_event session_id=null 报价操作
  无会话；meter.ensure_schema 幂等迁移 billing_id+防刷索引白嫖）。

域归属守卫（D-A1 同款）：principal 租户 pack 必须经工厂注册表可载
（错平台租户在触库前 404 E_CROSS_TENANT+denied——B 租户库无 CPQ 表，先守卫防
OperationalError 500）。跨租户/不存在=404 逐字节一致+denied 1 行（存在性不泄漏，
chat 会话/trace 查询先例）；校验失败=422 E_VALIDATION（零审计）；绑定/权限
403=denied 1 行。时钟注入=base.clock（apps/factory 零本地钟直调）。
"""
import json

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
SEASON_MONTHS = frozenset({11, 12})  # 询盘月份旺季集（S3 冻结；costing 同值）


def _open_cpq_db(tenant_id: str, request_id: str):
    """域守卫+开库（D-A1 同款）：错平台租户触库前 404+denied；工厂租户幂等建表。"""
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


def _cpq_event(request_id: str, tenant_id: str, detail: dict) -> None:
    """cpq_event 审计 1 行（契约 §6 第 11 例；session_id=null；不写 trace）。"""
    log_step(request_id, tenant_id, None, "cpq_event", detail, path=AUDIT_PATH)


def _ontology_for(conn, part_no: str):
    """本体装载（零件/路线/设备/材料；缺任一=匹配失败 None——422 拒答不编造）。"""
    part_row = conn.execute(
        "SELECT part_no, name, blank_l_mm, blank_w_mm, blank_h_mm,"
        " material_grade, drawing_no FROM factory_parts WHERE part_no=?",
        (part_no,)).fetchone()
    if part_row is None:
        return None
    part = dict(zip(("part_no", "name", "blank_l_mm", "blank_w_mm",
                     "blank_h_mm", "material_grade", "drawing_no"), part_row))
    route = [dict(zip(("seq", "name", "equipment_id", "minutes_per_piece",
                       "outsourced"), r)) for r in conn.execute(
        "SELECT seq, name, equipment_id, minutes_per_piece, outsourced"
        " FROM factory_processes WHERE part_no=? ORDER BY seq", (part_no,))]
    equip = {r[0]: {"equipment_id": r[0], "name": r[1],
                    "rate_cents_per_hour": r[2]} for r in conn.execute(
        "SELECT equipment_id, name, rate_cents_per_hour FROM factory_equipment")}
    mat_row = conn.execute(
        "SELECT grade, unit_price_cents_per_kg, density_g_cm3"
        " FROM factory_materials WHERE grade=?",
        (part["material_grade"],)).fetchone()
    if not route or mat_row is None:
        return None
    material = dict(zip(("grade", "unit_price_cents_per_kg", "density_g_cm3"),
                        mat_row))
    return part, route, equip, material


def _process_card_ref(conn, part_no: str):
    """同零件 published 工艺卡 KB 引用（published 且标题含零件号；无=null 留空不猜）。"""
    row = conn.execute(
        "SELECT id FROM knowledge_docs WHERE status='published'"
        " AND title LIKE ? ORDER BY id LIMIT 1", (f"%{part_no}%",)).fetchone()
    return row[0] if row else None


# ============ 费率卡（S1） ============


@router.get("/api/rate-cards")
def rate_cards_list(request: Request,
                    principal: dict = Depends(require_auth("dashboard:view"))):
    """本租户全部版本行（版本升序确定性；读零审计）。"""
    request_id = _request_id(request)
    db, err = _open_cpq_db(principal["tenant_id"], request_id)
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
    db, err = _open_cpq_db(tenant_id, request_id)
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
        _cpq_event(request_id, tenant_id,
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
            or not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
        return _error_response("E_VALIDATION", request_id)
    db, err = _open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        row = db.execute("SELECT MAX(CAST(SUBSTR(id, -4) AS INTEGER))"
                         " FROM factory_inquiries WHERE tenant_id=?",
                         (tenant_id,)).fetchone()
        inq_id = f"INQ-{_tenant_no(tenant_id)}-{(row[0] or 0) + 1:04d}"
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


def _tenant_no(tenant_id: str) -> str:
    import re
    n = re.search(r"(\d+)$", tenant_id)
    return n.group(1) if n else "0"


@router.post("/api/inquiries/{inquiry_id}/quick-estimate")
def inquiry_quick_estimate(inquiry_id: str, request: Request,
                           principal: dict = Depends(require_auth("quote:write"))):
    """快估（S4）：可快估档=五层合计×2.5（默认参数直算）；难档 refused 不给假数；
    纯计算零审计行（不落任何状态行）；part 不在本体=422 拒答不编造。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = _open_cpq_db(tenant_id, request_id)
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
        onto = _ontology_for(db, part_no)
        if onto is None:
            return _error_response("E_VALIDATION", request_id,
                                   "process_match_failed")
        part, route, equip, material = onto
        out = quick_estimate(part, route, equip, material,
                             _rate_card_obj(db), qty)
    finally:
        db.close()
    if out is None:
        return {**_QUICK_REFUSED}
    return {**out, "synthetic": True}


# ============ 报价（S5–S8） ============


def _rate_card_obj(db):
    """latest_published 费率卡对象（无已发布=fail closed——创建路径前置断言）。"""
    version = latest_published(db)
    if version is None:
        raise ValueError("无已发布费率卡（fail closed）")
    return {"version": version, "params": get_rate_card(db, version)["params"]}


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
    db, err = _open_cpq_db(tenant_id, request_id)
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
        onto = _ontology_for(db, part_no)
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
                             equip, material, _rate_card_obj(db), qty,
                             season, repeat,
                             created_by=principal.get("principal_id"),
                             now=clock.now(),
                             process_card_ref=_process_card_ref(db, part_no))
        except ValueError:
            return _error_response("E_VALIDATION", request_id,
                                   "process_match_failed")
        _cpq_event(request_id, tenant_id,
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


def _get_quote_or_404(db, tenant_id: str, quote_id: str, request_id: str):
    """存在性不泄漏（跨租户/不存在同一 404 逐字节+denied 1 行）。"""
    try:
        row = db.execute(
            "SELECT id, tenant_id, inquiry_id, part_no, qty, status,"
            " rate_card_version, total_cents, created_by, created_at,"
            " issued_by, issued_at, signature, synthetic FROM factory_quotes"
            " WHERE id=?", (quote_id,)).fetchone()
    except Exception:
        row = None
    if row is None or row[1] != tenant_id:
        _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                    "missing_or_cross_tenant_quote")
        return None
    return dict(zip(("id", "tenant_id", "inquiry_id", "part_no", "qty",
                     "status", "rate_card_version", "total_cents",
                     "created_by", "created_at", "issued_by", "issued_at",
                     "signature", "synthetic"), row))


def _layers_of(db, quote_id: str) -> list:
    return [{"layer": r[0], "name": r[1], "amount_cents": r[2],
             "inputs": json.loads(r[3]), "refs": json.loads(r[4])}
            for r in db.execute(
        "SELECT layer, name, amount_cents, inputs, refs FROM"
        " factory_quote_layers WHERE quote_id=? ORDER BY layer", (quote_id,))]


@router.get("/api/quotes/{quote_id}")
def quote_detail(quote_id: str, request: Request,
                 principal: dict = Depends(require_auth("dashboard:view"))):
    """报价单全量（S5：五层明细逐行金额+inputs+refs+审批记录+状态+费率卡版本；
    读零审计）。"""
    request_id = _request_id(request)
    db, err = _open_cpq_db(principal["tenant_id"], request_id)
    if err:
        return err
    try:
        q = _get_quote_or_404(db, principal["tenant_id"], quote_id, request_id)
        if q is None:
            return _error_response("E_CROSS_TENANT", request_id)
        q["layers"] = _layers_of(db, quote_id)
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
    db, err = _open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        if _get_quote_or_404(db, tenant_id, quote_id, request_id) is None:
            return _error_response("E_CROSS_TENANT", request_id)
        try:
            out = issue_quote(db, quote_id, principal, clock.now())
        except ApprovalError:
            _log_denied(request_id, tenant_id, "E_FORBIDDEN",
                        "quote_issue_rejected")
            return _error_response("E_FORBIDDEN", request_id)
        except IllegalTransition as exc:
            return _error_response("E_VALIDATION", request_id, str(exc))
        _cpq_event(request_id, tenant_id,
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
    db, err = _open_cpq_db(principal["tenant_id"], request_id)
    if err:
        return err
    try:
        if _get_quote_or_404(db, principal["tenant_id"], quote_id,
                             request_id) is None:
            return _error_response("E_CROSS_TENANT", request_id)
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
    db, err = _open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        q = _get_quote_or_404(db, tenant_id, quote_id, request_id)
        if q is None:
            return _error_response("E_CROSS_TENANT", request_id)
        layers = _layers_of(db, quote_id)
        hist = [r[0] for r in db.execute(
            "SELECT id FROM factory_quotes WHERE tenant_id=? AND part_no=?"
            " AND status='issued' AND id<>? ORDER BY id",
            (tenant_id, q["part_no"], quote_id))]
    finally:
        db.close()
    return {"quote_id": quote_id, "part_no": q["part_no"], "qty": q["qty"],
            "status": q["status"], "rate_card_version": q["rate_card_version"],
            "total_cents": q["total_cents"], "layers": layers,
            "historical_refs": hist, "notice": "合成演示数据",
            "request_id": request_id, "synthetic": True}


@router.get("/api/quotes/{quote_id}/explanation/page")
def quote_explanation_page(quote_id: str, request: Request,
                           principal: dict = Depends(require_auth("dashboard:view"))):
    """解释页 HTML（S8）：widget 内联 HTML 先例形态；页首合成标注（铁律 1）+
    draft 明示"草稿未签发"；可发客户的解释页形态。"""
    request_id = _request_id(request)
    tenant_id = principal["tenant_id"]
    db, err = _open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        q = _get_quote_or_404(db, tenant_id, quote_id, request_id)
        if q is None:
            return _error_response("E_CROSS_TENANT", request_id)
        layers = _layers_of(db, quote_id)
    finally:
        db.close()
    draft_banner = ("<p style=\"color:#b00\">草稿未签发——本页为草稿态解释页，"
                    "不得对外承诺</p>") if q["status"] == "draft" else ""
    rows_html = "".join(
        f"<tr><td>{l['layer']}</td><td>{l['name']}</td>"
        f"<td style=\"text-align:right\">{l['amount_cents']}</td>"
        f"<td><code>{json.dumps(l['inputs'], ensure_ascii=False)}</code></td>"
        f"<td>费率卡 {l['refs'].get('rate_card_version')}"
        f"｜工时来源 {l['refs'].get('hours_source') or '—'}"
        f"｜工艺卡 {l['refs'].get('process_card') or '—（留空不猜）'}</td></tr>"
        for l in layers)
    html = f"""<!DOCTYPE html>
<html lang="zh">
<head><meta charset="utf-8">
<title>报价解释页 {quote_id}（合成演示数据）</title></head>
<body>
<h1>报价解释页（可发客户的解释页）</h1>
<p><strong>合成演示数据</strong> · 零件号 {q['part_no']} · 数量 {q['qty']} ·
费率卡版本 {q['rate_card_version']} ·
总价 {q['total_cents']} 分 · 状态 {q['status']}</p>
{draft_banner}
<table border="1" cellpadding="4" cellspacing="0">
<tr><th>层</th><th>名称</th><th>金额（分）</th><th>公式回放（输入值逐项）</th>
<th>下钻</th></tr>
{rows_html}
</table>
<p>下钻口径：费率卡版本→GET /factory/api/rate-cards；工时定额来源→工序/设备行；
工艺卡引用→knowledge KB 或留空不猜。</p>
</body>
</html>
"""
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
    db, err = _open_cpq_db(tenant_id, request_id)
    if err:
        return err
    try:
        q = _get_quote_or_404(db, tenant_id, quote_id, request_id)
        if q is None:
            return _error_response("E_CROSS_TENANT", request_id)
        out = record_outcome(db, tenant_id, quote_id,
                             won=1 if body.get("won") else 0,
                             reason=body.get("reason"),
                             actual_minutes=body.get("actual_minutes"),
                             actual_yield=body.get("actual_yield"),
                             recorded_by=principal.get("principal_id"),
                             now=clock.now())
        _cpq_event(request_id, tenant_id,
                   {"event": "outcome_recorded", "quote_id": quote_id,
                    "rate_card_version": q["rate_card_version"],
                    "from": None, "to": None})
    finally:
        db.close()
    return {**out, "request_id": request_id, "synthetic": True}
