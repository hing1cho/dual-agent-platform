"""CPQ 视图/装载支撑层（A M4-1 T11 自纠拆分：routers/cpq.py 超 check_health
files_over_400 上限——仓库健康规则不削弱，纯函数/渲染面独立成模块，
eval_factory_metrics 先例；router 端点保持薄层）。

承载：本体装载（零件/路线/设备/材料，匹配失败 None——422 拒答不编造）+工艺卡
KB 引用解析（published 且标题含零件号，无=null 留空不猜——S8 下钻可空语义）+
报价/逐层行读取+latest_published 费率卡对象组装+解释页 JSON/HTML 渲染
（S8 逐层下钻+合成标注+draft"草稿未签发"明示）。零业务状态变更（读+渲染；
写路径全在 routers/cpq.py+quotes.py）。
端点支撑三件（routers/cpq.py 委托）：open_cpq_db（域归属守卫 D-A1 同款+开库+
幂等建表）/quote_or_denied（存在性不泄漏 404+denied 1 行）/cpq_event（契约 §6
第 11 例审计行）。零业务状态变更（读+渲染；写路径全在 routers/cpq.py+quotes.py）。
"""
import json
import re

from apps.factory.deps import (
    AUDIT_PATH,
    _error_response,
    _factory_pack,
    _log_denied,
)
from apps.factory.quotes import ensure_quotes_schema
from base.packs.loader import LoadError
from base.tenants.db import ScopeError, open_tenant_db

SEASON_MONTHS = frozenset({11, 12})  # 询盘月份旺季集（S3 冻结；costing 同值）

# 快估响应常量（specs S4/design §5 逐字；SEC1 i1-fix1 自 routers/cpq.py 移入）
_QUICK_REFUSED = {"refused": True,
                  "reason": "difficult_tier_quick_track_disabled",
                  "synthetic": True}


def open_cpq_db(tenant_id: str, request_id: str):
    """域守卫+开库（D-A1 同款）：错平台租户触库前 404+denied（B 租户库无 CPQ 表，
    先守卫防 OperationalError 500）；工厂租户幂等建表。返回 (db, None|err)。"""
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


def quote_or_denied(db, tenant_id: str, quote_id: str, request_id: str):
    """存在性不泄漏（跨租户/不存在同一 404+denied 1 行，chat 会话先例）。

    返回 (row|None, err|None)：row=None 时 err=404 包络（调用方直接 return）。
    """
    row = get_quote_row(db, quote_id)
    if row is None or row["tenant_id"] != tenant_id:
        _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                    "missing_or_cross_tenant_quote")
        return None, _error_response("E_CROSS_TENANT", request_id)
    return row, None


def cpq_event(request_id: str, tenant_id: str, detail: dict) -> None:
    """cpq_event 审计 1 行（契约 §6 第 11 例；session_id=null；不写 trace）。"""
    from base.audit.log import log_step
    log_step(request_id, tenant_id, None, "cpq_event", detail, path=AUDIT_PATH)


def tenant_no(tenant_id: str) -> str:
    """租户号=tenant_id 尾数字（缺省 0——replenish/KB-ID 同款规则，契约 §1）。"""
    n = re.search(r"(\d+)$", tenant_id)
    return n.group(1) if n else "0"


def ontology_for(conn, part_no: str):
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


def process_card_ref(conn, part_no: str):
    """同零件 published 工艺卡 KB 引用（published 且标题含零件号；无=null 留空不猜）。"""
    row = conn.execute(
        "SELECT id FROM knowledge_docs WHERE status='published'"
        " AND title LIKE ? ORDER BY id LIMIT 1", (f"%{part_no}%",)).fetchone()
    return row[0] if row else None


def rate_card_obj(db):
    """latest_published 费率卡对象（无已发布=fail closed——创建路径前置断言）。"""
    from apps.factory.ratecard import get_rate_card, latest_published
    version = latest_published(db)
    if version is None:
        raise ValueError("无已发布费率卡（fail closed）")
    return {"version": version, "params": get_rate_card(db, version)["params"]}


def get_quote_row(db, quote_id: str):
    """本租户报价行（dict 或 None——存在性判定由调用方做 404+denied）。"""
    row = db.execute(
        "SELECT id, tenant_id, inquiry_id, part_no, qty, status,"
        " rate_card_version, total_cents, created_by, created_at, issued_by,"
        " issued_at, signature, synthetic FROM factory_quotes WHERE id=?",
        (quote_id,)).fetchone()
    if row is None:
        return None
    return dict(zip(("id", "tenant_id", "inquiry_id", "part_no", "qty",
                     "status", "rate_card_version", "total_cents",
                     "created_by", "created_at", "issued_by", "issued_at",
                     "signature", "synthetic"), row))


def layers_of(db, quote_id: str) -> list:
    """逐层行（inputs/refs JSON 文本→dict；layer 升序确定性）。"""
    return [{"layer": r[0], "name": r[1], "amount_cents": r[2],
             "inputs": json.loads(r[3]), "refs": json.loads(r[4])}
            for r in db.execute(
        "SELECT layer, name, amount_cents, inputs, refs FROM"
        " factory_quote_layers WHERE quote_id=? ORDER BY layer", (quote_id,))]


def historical_refs(db, tenant_id: str, part_no: str, quote_id: str) -> list:
    """同零件 issued 报价 id 列表（排除自身；S8 历史报价引用）。"""
    return [r[0] for r in db.execute(
        "SELECT id FROM factory_quotes WHERE tenant_id=? AND part_no=?"
        " AND status='issued' AND id<>? ORDER BY id",
        (tenant_id, part_no, quote_id))]


def build_explanation(db, tenant_id: str, quote_id: str, quote: dict) -> dict:
    """解释页 JSON 数据面（S8）：逐层 {layer,name,amount_cents,公式回放(inputs),
    refs}+历史报价引用+费率卡版本+总价（不含 request_id——端点层附加）。"""
    return {"quote_id": quote_id, "part_no": quote["part_no"],
            "qty": quote["qty"], "status": quote["status"],
            "rate_card_version": quote["rate_card_version"],
            "total_cents": quote["total_cents"],
            "layers": layers_of(db, quote_id),
            "historical_refs": historical_refs(db, tenant_id,
                                               quote["part_no"], quote_id),
            "notice": "合成演示数据"}


def build_explanation_html(quote: dict, layers: list) -> str:
    """解释页 HTML（S8）：widget 内联 HTML 先例形态；页首合成标注（铁律 1）+
    draft 明示"草稿未签发"；下钻口径行。"""
    draft_banner = ("<p style=\"color:#b00\">草稿未签发——本页为草稿态解释页，"
                    "不得对外承诺</p>") if quote["status"] == "draft" else ""
    rows_html = "".join(
        f"<tr><td>{l['layer']}</td><td>{l['name']}</td>"
        f"<td style=\"text-align:right\">{l['amount_cents']}</td>"
        f"<td><code>{json.dumps(l['inputs'], ensure_ascii=False)}</code></td>"
        f"<td>费率卡 {l['refs'].get('rate_card_version')}"
        f"｜工时来源 {l['refs'].get('hours_source') or '—'}"
        f"｜工艺卡 {l['refs'].get('process_card') or '—（留空不猜）'}</td></tr>"
        for l in layers)
    return f"""<!DOCTYPE html>
<html lang="zh">
<head><meta charset="utf-8">
<title>报价解释页 {quote['id']}（合成演示数据）</title></head>
<body>
<h1>报价解释页（可发客户的解释页）</h1>
<p><strong>合成演示数据</strong> · 零件号 {quote['part_no']} · 数量 {quote['qty']} ·
费率卡版本 {quote['rate_card_version']} ·
总价 {quote['total_cents']} 分 · 状态 {quote['status']}</p>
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
