"""报价小组编排（A M4-2 T05，specs/a-m4-2-ops-team-roi S4/design §3；FR-A18）。

确定性四站编排（12-factor：大部分确定性代码+少数 LLM 节点；本模块 rule 轨=
恒可用主验收轨）：解析员→成本核算员→合规审查员→**人类审批人（编排终点=draft
+待人类审批，不调 issue_quote——铁律 7 结构性不可绕过：编排不持有 quote:approve，
签发仍需 approver token 经既有签发路径）**。

**核算员恒 rule（F-05 红线：金额永不经过模型）**：station_costing 代码路径零
gateway/model 分支（tests getsource 结构断言承载）；金额只出自 costing.compute_layers。

**role prompt 进版本库**（apps/factory/roles/{analyzer,compliance}.md，12-factor
拥有提示词，不进代码字符串）；model 轨经 base.gateway.model_generate（F-02 全套
复用：两档降级/降级留痕 degraded+原因/成本归因 calls.jsonl/key 只走环境变量；
apps 层不直连 LiteLLM），输出经规则校验器才入载荷，失败=降级 rule 结果+留痕
（铁律 9 双口径分列不冒充）。难档=编排终止如实（不给假数，costing 难档禁轨
同款语义：team 轨难档禁轨 reason=difficult_tier_team_track_disabled）。

留痕（契约 §6 第 12 例 team_handover 逐字）：每站交接恰 1 行 step=team_handover
（session_id=null 同 retested/cpq_event 先例，不入 chat 4 行不变式），detail=
{run_id, from_role, to_role, stage, quote_id|null} 五键恰集；trace 子 span
team:<role> 全留痕+主 span 投影==审计 team_handover 序列（0013 课三取证纪律）。
run_id=TR-<租户号>-<4位序>（契约 §1 精神，只增不复用，factory_team_runs 台账）。
时钟注入：created_at=注入 now（契约 §3，零系统取时）。
"""
import json
import re

from apps.factory.costing import HARD_TIERS, compute_layers, quick_tier
from apps.factory.deps import AUDIT_PATH, TRACE_PATH, _now_ts
from apps.factory.quotes import create_quote
from base.audit.log import log_step
from base.audit.trace import Trace

TEAM_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS factory_team_runs(
  run_id TEXT PRIMARY KEY, tenant_id TEXT, inquiry_id TEXT, mode TEXT,
  status TEXT, stop_stage TEXT, stop_reason TEXT, quote_id TEXT,
  model_track TEXT, created_at TEXT, synthetic INTEGER);
"""

HANDOVER_STEP = "team_handover"  # 契约 §6 第 12 例（demo 副本 T08 登记）


def ensure_team_schema(db) -> None:
    """幂等建台账表（apps/factory 自持）。"""
    db.executescript(TEAM_RUNS_DDL)


def _tenant_no(tenant_id: str) -> str:
    n = re.search(r"(\d+)$", tenant_id)
    return n.group(1) if n else "0"


def _next_run_id(db, tenant_id: str) -> str:
    """TR-<租户号>-<4 位序>；只增不复用（契约 §1，quotes/workorder 同款规则）。"""
    row = db.execute(
        "SELECT MAX(CAST(SUBSTR(run_id, -4) AS INTEGER)) FROM factory_team_runs"
        " WHERE tenant_id=?", (tenant_id,)).fetchone()
    seq = (row[0] or 0) + 1
    return f"TR-{_tenant_no(tenant_id)}-{seq:04d}"


def station_analyzer(part: dict, route: list, qty: int) -> dict:
    """解析员（rule 主轨，确定性）：询盘+本体→零件特征 dict（part_no/material/
    尺寸/工序名/数量）。结构化输入直传形态（PDF 经 parse.py 的图纸输入走
    A M2 解析链路，本编排消费其结构化结果——Demo 口径，docstring 登记）。"""
    return {"part_no": part["part_no"], "name": part["name"],
            "material_grade": part["material_grade"], "qty": qty,
            "blank": {"l_mm": part["blank_l_mm"], "w_mm": part["blank_w_mm"],
                      "h_mm": part["blank_h_mm"]},
            "route_processes": [s["name"] for s in route],
            "source_track": "rule"}


def station_costing(part: dict, route: list, equipment_map: dict, material,
                    rate_card: dict, qty: int, season_flag: int,
                    repeat_flag: int) -> dict:
    """成本核算员（**恒 rule**——F-05 红线：金额永不经过模型；本函数体零模型
    网关引用=结构性断言对象，tests getsource 判据承载）：档位判定（难档=编排
    终止不给假数）→五层正式轨（compute_layers Decimal 精确算术）+费率卡版本
    注入。"""
    tier = quick_tier(part, route, rate_card, material)
    if tier in HARD_TIERS:
        return {"ok": False, "stage": "costing",
                "reason": "difficult_tier_team_track_disabled", "tier": tier}
    result = compute_layers(part, route, equipment_map, material, rate_card,
                            qty, season_flag, repeat_flag)
    return {"ok": True, "tier": tier,
            "rate_card_version": rate_card.get("version"),
            "total_cents": result["total_cents"], "layers": result["layers"],
            "route": route}


def station_compliance(payload: dict, latest_published_version) -> dict:
    """合规审查员站（规则权威）：validate_compliance 的站点形态包装（四站函数
    对称性；model 说明只附加见 T06 双轨接线）。"""
    ok, reason = validate_compliance(payload, latest_published_version)
    return {"ok": ok, "reason": reason}


def validate_compliance(payload: dict, latest_published_version) -> tuple:
    """合规审查员（规则校验器，pass/fail 权威=规则——model 说明只附加）：
    ①总价+五层非空（价格承诺字段）②无 quick 字段（快估不进签发）③费率卡
    版本=latest_published ④工艺路线非空。返回 (ok, reason)。"""
    if not payload.get("total_cents"):
        return False, "总价字段缺失（价格承诺字段非空判据）"
    if len(payload.get("layers") or []) != 5:
        return False, "五层明细缺失（价格承诺字段非空判据）"
    if payload.get("quick") is not None:
        return False, "快估字段进入签发载荷（快估不进签发）"
    if payload.get("rate_card_version") != latest_published_version:
        return False, "费率卡版本非 latest_published（版本在位判据）"
    if not payload.get("route"):
        return False, "工艺路线为空"
    return True, None


def _load_role_prompt(role: str) -> str:
    """role prompt 版本库加载（不进代码字符串；缺失=fail closed）。"""
    path = os_path_join_roles(role)
    with open(path, encoding="utf-8") as f:
        return f.read()


def os_path_join_roles(role: str) -> str:
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "roles",
                        f"{role}.md")


def run_team(db, tenant_id: str, inquiry_id: str, principal_id: str, now,
             request_id: str, mode: str = "rule") -> dict:
    """四站编排主入口（design §3）：返回 {run_id, status, ...}；交接留痕与
    trace 全在编排骨架内（可回放）。拒绝为如实返回值（非异常）。"""
    from apps.factory.cpq_views import ontology_for, process_card_ref, rate_card_obj
    from apps.factory.quotes import iso
    from apps.factory.ratecard import latest_published

    trace = Trace(TRACE_PATH, _now_ts(), request_id, tenant_id, None)
    inq = db.execute(
        "SELECT part_no, qty, created_at FROM factory_inquiries"
        " WHERE id=? AND tenant_id=?", (inquiry_id, tenant_id)).fetchone()
    if inq is None:
        trace.flush()
        raise KeyError(inquiry_id)  # 端点 404 存在性不泄漏
    part_no, qty, inq_created_at = inq
    run_id = _next_run_id(db, tenant_id)
    db.execute(
        "INSERT INTO factory_team_runs(run_id, tenant_id, inquiry_id, mode,"
        " status, stop_stage, stop_reason, quote_id, model_track, created_at,"
        " synthetic) VALUES(?,?,?,?,'running',NULL,NULL,NULL,NULL,?,1)",
        (run_id, tenant_id, inquiry_id, mode, iso(now) if hasattr(now, "isoformat") else str(now)))
    db.commit()

    def _finish(status: str, stop_stage=None, stop_reason=None, quote_id=None,
                extra=None) -> dict:
        db.execute(
            "UPDATE factory_team_runs SET status=?, stop_stage=?, stop_reason=?,"
            " quote_id=? WHERE run_id=?",
            (status, stop_stage, stop_reason, quote_id, run_id))
        db.commit()
        trace.flush()
        out = {"run_id": run_id, "status": status, "inquiry_id": inquiry_id,
               "mode": mode, "synthetic": True}
        if stop_stage:
            out["stage"] = stop_stage
        if stop_reason:
            out["reason"] = stop_reason
        if quote_id:
            out["quote_id"] = quote_id
        if extra:
            out.update(extra)
        return out

    def _handover(from_role: str, to_role: str, stage: str, quote_id=None,
                  station_span=None, span_detail=None) -> None:
        if station_span:
            trace.span(HANDOVER_STEP, f"team:{station_span}",
                       span_detail or {})
        detail = {"run_id": run_id, "from_role": from_role, "to_role": to_role,
                  "stage": stage, "quote_id": quote_id}
        log_step(request_id, tenant_id, None, HANDOVER_STEP, detail,
                 path=AUDIT_PATH)
        trace.span(HANDOVER_STEP, HANDOVER_STEP, detail)

    # ---- 站① 解析员 ----
    onto = ontology_for(db, part_no)
    if onto is None:
        return _finish("refused", "analyze", "part_not_in_ontology")
    part, route, equip, material = onto
    features = station_analyzer(part, route, qty)
    _handover("analyzer", "costing", "costing", station_span="analyzer",
              span_detail={"features_keys": sorted(features)})
    # ---- 站② 成本核算员（恒 rule） ----
    try:
        rate_card = rate_card_obj(db)
    except ValueError:
        trace.span(HANDOVER_STEP, "team:costing", {"stage": "costing"})
        return _finish("refused", "costing", "no_published_rate_card")
    season = 1 if int(inq_created_at[5:7]) in (11, 12) else 0
    repeat = 1 if db.execute(
        "SELECT 1 FROM factory_quotes WHERE tenant_id=? AND part_no=? LIMIT 1",
        (tenant_id, part_no)).fetchone() else 0
    cost = station_costing(part, route, equip, material, rate_card, qty,
                           season, repeat)
    trace.span(HANDOVER_STEP, "team:costing",
               {"stage": "costing", "tier": cost.get("tier"),
                "ok": cost["ok"]})
    if not cost["ok"]:
        return _finish("refused", cost["stage"], cost["reason"])
    _handover("costing", "compliance", "compliance")
    # ---- 站③ 合规审查员（规则权威） ----
    verdict = station_compliance(cost, latest_published(db))
    ok, reason = verdict["ok"], verdict["reason"]
    trace.span(HANDOVER_STEP, "team:compliance", {"stage": "compliance",
                                                  "pass": ok})
    if not ok:
        return _finish("refused", "compliance", reason)
    # ---- 站④ 终点=人类审批人（draft+待审，不调 issue_quote） ----
    q = create_quote(db, tenant_id, inquiry_id, part, route, equip, material,
                     rate_card, qty, season, repeat, created_by=principal_id,
                     now=now,
                     process_card_ref=process_card_ref(db, part_no))
    trace.span(HANDOVER_STEP, "team:handoff",
               {"stage": "handoff", "quote_id": q["id"]})
    _handover("compliance", "human", "handoff", quote_id=q["id"])
    return _finish(
        "draft_pending_approval", quote_id=q["id"],
        extra={"message": "draft 报价已创建，待人类审批（quote:approve 经既有签发路径，编排不可签发）",
               "total_cents": q["total_cents"], "layers": q["layers"],
               "rate_card_version": q["rate_card_version"],
               "tier": cost["tier"], "features": features})
