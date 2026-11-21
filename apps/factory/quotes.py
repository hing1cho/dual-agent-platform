"""报价对象+状态机+签名（A M4-1 T05，specs/a-m4-1-cpq specs.md S5/S6/S7/design §4；
FR-A05+铁律 7）。

状态机（design §4 纯函数 reducer，穷举测试守护）：
    (初始) --create--> draft --issue--> issued；其余一切迁移=IllegalTransition
    （issued→任何/draft+未知事件——签发即终态，重复签发=幂等保护防刷口径）。

审批分离（S6，approval.py 双重防线同构独立实现）：issue_quote=权限层 authorize
("quote:approve")失败 或 绑定校验 created_by==approver.principal_id 或 created_by
空（发起不可证）→ApprovalError（端点映射 403 E_FORBIDDEN+denied 1 行；端点层
require_auth("quote:approve") 先拦=T07，本模块再校验防非端点路径绕过）。
**created_by 身份域=principal_id**（base resolve_token 形状——绑定可比性，
生成器/端点同域；U-F-xxx）。

签名（S6/S7，Demo 口径防篡改指纹——生产=非对称签名留生产设计，诚实矩阵标注）：
quote_signature=sha256(json.dumps([id, rate_card_version, total_cents,
[(layer, amount_cents)...]], sort_keys=True))（canonical 形状逐字；与生成器
gen_factory_cpq_data.py 为同 spec 两实现——端到端 verify(valid) 互证）。
verify 三态（S7 逐字）：draft→not_issued；签名重算不一致→signature_mismatch；
rate_card_version≠latest_published→rate_card_superseded（旧口径不得继续对外
承诺）；否则 valid。

创建（S5）：create_quote 经 costing.compute_layers 正式轨五层明细（快估不进
签发=结构性排除——本模块无快估入口），ID=Q-<租户号>-<4位序> 只增不复用。
outcome（S7）：UPSERT 覆盖（quote_id PRIMARY KEY，一次回访一次事实修正，行数
不涨）；回流不自动改费率卡（治理动作=publish，S7）。
时钟注入（契约 §3）：created_at/issued_at/recorded_at=注入 now；零系统取时。
"""
import datetime
import hashlib
import json

from apps.factory.costing import compute_layers
from base.tenants.rbac import authorize

STATES = ("draft", "issued")
TRANSITIONS = {None: {"create": "draft"}, "draft": {"issue": "issued"}}

QUOTES_DDL = """
CREATE TABLE IF NOT EXISTS factory_inquiries(
  id TEXT PRIMARY KEY, tenant_id TEXT, part_no TEXT, qty INTEGER,
  requirements TEXT, status TEXT, created_by TEXT, created_at TEXT,
  synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_quotes(
  id TEXT PRIMARY KEY, tenant_id TEXT, inquiry_id TEXT, part_no TEXT,
  qty INTEGER, status TEXT, rate_card_version TEXT, total_cents INTEGER,
  created_by TEXT, created_at TEXT, issued_by TEXT, issued_at TEXT,
  signature TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_quote_layers(
  quote_id TEXT, tenant_id TEXT, layer TEXT, name TEXT,
  amount_cents INTEGER, inputs TEXT, refs TEXT, synthetic INTEGER,
  PRIMARY KEY(quote_id, layer));
CREATE TABLE IF NOT EXISTS factory_quote_outcomes(
  quote_id TEXT PRIMARY KEY, tenant_id TEXT, won INTEGER, reason TEXT,
  actual_minutes INTEGER, actual_yield TEXT, recorded_by TEXT,
  recorded_at TEXT, synthetic INTEGER);
"""


class IllegalTransition(Exception):
    """非法状态迁移（issued 终态/未知事件）：调用方映射 422，不由本模块决定。"""


class ApprovalError(Exception):
    """审批拒绝（权限不足/自批自签/发起不可证）：端点映射 403 E_FORBIDDEN。"""


class QuoteNotFound(KeyError):
    """报价不存在或不属本租户：端点映射 404 存在性不泄漏（KeyError 同族，
    approval.py 退款不存在先例同款）。"""


def iso(ts: datetime.datetime) -> str:
    """注入时钟→ISO8601 存储串（契约 §3 naive 本地时间，closure.py 同款）。"""
    return ts.isoformat(timespec="seconds")


def ensure_quotes_schema(db) -> None:
    """幂等建表（apps/factory 自持；seed.py FACTORY_SCHEMA 同 DDL——replenish 先例）。"""
    db.executescript(QUOTES_DDL)


def _tenant_no(tenant_id: str) -> str:
    import re
    n = re.search(r"(\d+)$", tenant_id)
    return n.group(1) if n else "0"


def _next_quote_id(db, tenant_id: str) -> str:
    """Q-<租户号>-<4 位序>；序号只增不复用（契约 §1，replenish 同款规则）。"""
    row = db.execute(
        "SELECT MAX(CAST(SUBSTR(id, -4) AS INTEGER)) FROM factory_quotes"
        " WHERE tenant_id=?", (tenant_id,)).fetchone()
    seq = (row[0] or 0) + 1
    return f"Q-{_tenant_no(tenant_id)}-{seq:04d}"


def _get_quote(db, quote_id: str):
    row = db.execute(
        "SELECT id, tenant_id, inquiry_id, part_no, qty, status,"
        " rate_card_version, total_cents, created_by, created_at, issued_by,"
        " issued_at, signature, synthetic FROM factory_quotes WHERE id=?",
        (quote_id,)).fetchone()
    if row is None:
        raise QuoteNotFound(quote_id)  # 跨租户与未知同响应（存在性不泄漏）
    return dict(zip(("id", "tenant_id", "inquiry_id", "part_no", "qty",
                     "status", "rate_card_version", "total_cents",
                     "created_by", "created_at", "issued_by", "issued_at",
                     "signature", "synthetic"), row))


def _stored_layers(db, quote_id: str) -> list:
    rows = db.execute(
        "SELECT layer, name, amount_cents FROM factory_quote_layers"
        " WHERE quote_id=? ORDER BY layer", (quote_id,)).fetchall()
    return [dict(zip(("layer", "name", "amount_cents"), r)) for r in rows]


def transition_quote(state, event: str) -> str:
    """纯函数 reducer（design §4）：查迁移表，未登记即 IllegalTransition。"""
    target = TRANSITIONS.get(state, {}).get(event)
    if target is None:
        raise IllegalTransition(f"非法迁移: {state!r} + {event!r}")
    return target


def quote_signature(quote_row: dict, layers: list) -> str:
    """签名（S6 canonical 形状；SEC1 T09 加严：覆盖 qty/part_no——签名对象变更
    即失效语义完整[审计小项：原 payload 不含 qty/part_no，同价不同料/不同量不可分]）。

    payload=[id, rate_card_version, total_cents, part_no, qty, [(layer,amount)...]]，
    layers=[{layer, amount_cents}...]按 layer 升序 canonical（与生成器同 spec
    两实现同改——端到端 verify valid 互证；既有 quote 行含两字段零 schema 变更）。
    """
    payload = [quote_row["id"], quote_row["rate_card_version"],
               quote_row["total_cents"], quote_row["part_no"], quote_row["qty"],
               [[l["layer"], l["amount_cents"]]
                for l in sorted(layers, key=lambda x: x["layer"])]]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def create_quote(db, tenant_id: str, inquiry_id, part: dict, route: list,
                 equipment_map: dict, material, rate_card: dict, qty: int,
                 season_flag: int, repeat_flag: int, created_by: str, now,
                 process_card_ref=None) -> dict:
    """报价草稿（S5）：工艺匹配本体路线+费率卡 latest_published 由调用方装载→
    正式轨五层明细（costing.compute_layers）→落库 draft+逐层行。

    匹配失败（零件无路线/缺设备/缺材料）由 compute_layers fail closed
    ValueError 承载（端点映射 422 E_VALIDATION reason=process_match_failed，
    拒答不编造——T07）。created_by=principal_id（S6 绑定可比身份域）。
    """
    result = compute_layers(part, route, equipment_map, material, rate_card,
                            qty, season_flag, repeat_flag,
                            process_card_ref=process_card_ref)
    quote_id = _next_quote_id(db, tenant_id)
    row = {"id": quote_id, "tenant_id": tenant_id, "inquiry_id": inquiry_id,
           "part_no": part["part_no"], "qty": qty, "status": "draft",
           "rate_card_version": rate_card.get("version"),
           "total_cents": result["total_cents"], "created_by": created_by,
           "created_at": iso(now), "issued_by": None, "issued_at": None,
           "signature": None, "synthetic": 1}
    db.execute(
        "INSERT INTO factory_quotes(id, tenant_id, inquiry_id, part_no, qty,"
        " status, rate_card_version, total_cents, created_by, created_at,"
        " issued_by, issued_at, signature, synthetic)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
        (quote_id, tenant_id, inquiry_id, part["part_no"], qty, "draft",
         rate_card.get("version"), result["total_cents"], created_by,
         row["created_at"], None, None, None))
    db.executemany(
        "INSERT INTO factory_quote_layers(quote_id, tenant_id, layer, name,"
        " amount_cents, inputs, refs, synthetic) VALUES(?,?,?,?,?,?,?,1)",
        [(quote_id, tenant_id, l["layer"], l["name"], l["amount_cents"],
          json.dumps(l["inputs"], ensure_ascii=False, sort_keys=True),
          json.dumps(l["refs"], ensure_ascii=False, sort_keys=True))
         for l in result["layers"]])
    db.commit()
    return {**row, "layers": result["layers"]}


def issue_quote(db, quote_id: str, approver: dict, now) -> dict:
    """签发（S6 双重防线模块层）：权限 authorize("quote:approve")失败/绑定
    created_by==principal_id/发起不可证→ApprovalError（403）；通过→reducer
    draft→issued+issued_by/issued_at=注入 now+签名落库。

    重复签发=IllegalTransition（issued 终态，零状态变更幂等保护）；不存在=
    QuoteNotFound（404 存在性不泄漏）。审计 2 行（cpq_event→metered）由端点
    在本函数成功返回后写（审计在路由层，A M1 先例）。
    """
    row = _get_quote(db, quote_id)
    # 1) 权限层：quote:approve 仅 approver 行（T06 RBAC 加行；svc 白名单不含）
    if not authorize(approver, "quote:approve"):
        raise ApprovalError("签发权限不足（quote:approve 仅 approver）")
    # 2) 绑定校验：发起主体=审批主体 或 发起不可证 → 拒（铁律 7 自批自签）
    if not row["created_by"]:
        raise ApprovalError("发起主体不可证，拒绝签发（fail closed）")
    if row["created_by"] == approver.get("principal_id"):
        raise ApprovalError("自批自签禁止（发起主体=审批主体）")
    new_state = transition_quote(row["status"], "issue")
    signature = quote_signature(row, _stored_layers(db, quote_id))
    db.execute(
        "UPDATE factory_quotes SET status=?, issued_by=?, issued_at=?,"
        " signature=? WHERE id=?",
        (new_state, approver.get("principal_id"), iso(now), signature,
         quote_id))
    db.commit()
    out = _get_quote(db, quote_id)
    out["previous_status"] = row["status"]
    return out


def verify_quote(db, quote_id: str, latest_published_version) -> dict:
    """验签三态（S7 逐字）：draft→not_issued；签名重算不一致→signature_mismatch；
    rate_card_version≠latest→rate_card_superseded；否则 valid。

    重算=quote_signature(存储行, 存储层行)（append-only 语义：费率卡 bump 不改
    报价行——签名仍一致，版本比较承载失效）。
    """
    row = _get_quote(db, quote_id)
    if row["status"] != "issued":
        return {"valid": False, "reason": "not_issued"}  # 未经审批不可签发
    recomputed = quote_signature(row, _stored_layers(db, quote_id))
    if recomputed != row["signature"]:
        return {"valid": False, "reason": "signature_mismatch"}
    if row["rate_card_version"] != latest_published_version:
        return {"valid": False, "reason": "rate_card_superseded"}
    return {"valid": True}


def record_outcome(db, tenant_id: str, quote_id: str, won: int, reason,
                   actual_minutes: int, actual_yield, recorded_by: str,
                   now) -> dict:
    """回流（S7）：UPSERT 覆盖（quote_id PRIMARY KEY，行数不涨）；回流不自动改
    费率卡（治理动作=publish 人工触发）。返回落地行 dict。"""
    recorded_at = iso(now)
    db.execute(
        "INSERT INTO factory_quote_outcomes(quote_id, tenant_id, won, reason,"
        " actual_minutes, actual_yield, recorded_by, recorded_at, synthetic)"
        " VALUES(?,?,?,?,?,?,?,?,1)"
        " ON CONFLICT(quote_id) DO UPDATE SET won=excluded.won,"
        " reason=excluded.reason, actual_minutes=excluded.actual_minutes,"
        " actual_yield=excluded.actual_yield, recorded_by=excluded.recorded_by,"
        " recorded_at=excluded.recorded_at",
        (quote_id, tenant_id, int(bool(won)), reason, actual_minutes,
         actual_yield, recorded_by, recorded_at))
    db.commit()
    row = db.execute(
        "SELECT quote_id, tenant_id, won, reason, actual_minutes, actual_yield,"
        " recorded_by, recorded_at FROM factory_quote_outcomes WHERE quote_id=?",
        (quote_id,)).fetchone()
    return dict(zip(("quote_id", "tenant_id", "won", "reason",
                     "actual_minutes", "actual_yield", "recorded_by",
                     "recorded_at"), row))
