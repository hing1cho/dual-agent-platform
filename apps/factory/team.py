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
import sqlite3

from apps.factory.costing import HARD_TIERS, compute_layers, quick_tier
from apps.factory.deps import AUDIT_PATH, PLATFORM_PATH, TRACE_PATH, _now_ts
from apps.factory.quotes import create_quote
from base.audit.log import log_step
from base.audit.trace import Trace
from base.gateway.gateway import load_tenant_config, model_generate

TEAM_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS factory_team_runs(
  run_id TEXT PRIMARY KEY, tenant_id TEXT, inquiry_id TEXT, mode TEXT,
  status TEXT, stop_stage TEXT, stop_reason TEXT, quote_id TEXT,
  model_track TEXT, created_at TEXT, synthetic INTEGER);
"""

# 共享黑板（collaborative 模式 opt-in）：各角色把结构化中间产物写入同一处，
# 后续角色读黑板而非依赖函数调用参数透传。默认模式不建/不写/不读（零侵入）。
BLACKBOARD_DDL = """
CREATE TABLE IF NOT EXISTS factory_team_blackboard(
  run_id TEXT, stage TEXT, payload TEXT, created_at TEXT, synthetic INTEGER,
  PRIMARY KEY(run_id, stage));
"""

HANDOVER_STEP = "team_handover"  # 契约 §6 第 12 例（demo 副本 T08 登记）
REVIEW_STEP = "team_review"  # collaborative 模式独立审计事件（不并入 handover 恰3行）
COLLAB_STAGES = ("analyzer", "costing", "compliance", "review")

FEATURE_KEYS = ("part_no", "name", "material_grade", "qty", "blank_l_mm",
                "blank_w_mm", "blank_h_mm", "route_processes")
AMOUNT_HINT_KEYS = ("price", "amount", "cost", "cents", "fee", "rate", "价",
                    "费", "金额")


def ensure_team_schema(db) -> None:
    """幂等建台账表（apps/factory 自持）。"""
    db.executescript(TEAM_RUNS_DDL)
    db.executescript(BLACKBOARD_DDL)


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


def validate_features_json(answer: str) -> dict:
    """解析员 model 输出的规则校验器（枚举/必填/格式——0010 课二口径内嵌）：
    JSON 可解析+键集白名单+qty 正整数+尺寸正数+**金额位数字反题**（F-05：任何
    金额暗示键在场=整稿作废）。失败抛 ValueError（gateway 侧视同该档输出不可用
    →下一档→两档全败=降级 rule）。"""
    try:
        draft = json.loads(answer)
    except ValueError as e:
        raise ValueError(f"model 草稿非 JSON（规则校验器拒收）: {e}") from None
    if not isinstance(draft, dict):
        raise ValueError("model 草稿须为 JSON 对象")
    missing = [k for k in FEATURE_KEYS if k not in draft]
    if missing:
        raise ValueError(f"model 草稿缺必填键（不猜值）: {missing}")
    if not isinstance(draft["qty"], int) or isinstance(draft["qty"], bool)             or draft["qty"] <= 0:
        raise ValueError("数量须为正整数（不猜值）")
    for k in ("blank_l_mm", "blank_w_mm", "blank_h_mm"):
        try:
            if float(draft[k]) <= 0:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError(f"尺寸字段非法（须正数）: {k}") from None
    for k in draft:
        if any(h in k.lower() for h in AMOUNT_HINT_KEYS):
            raise ValueError(f"金额暗示键在场（F-05 红线，整稿作废）: {k}")
    return draft


def validate_review_json(answer: str) -> dict:
    """复核员 model 输出的规则校验器：JSON 可解析 + concern 布尔 + reasons
    字符串数组 + 金额位数字反题（F-05 红线同款，防模型越权给价）。失败抛
    ValueError（gateway 视同该档不可用→降级 rule 复核意见）。"""
    try:
        draft = json.loads(answer)
    except ValueError as e:
        raise ValueError(f"复核草稿非 JSON（规则校验器拒收）: {e}") from None
    if not isinstance(draft, dict):
        raise ValueError("复核草稿须为 JSON 对象")
    if set(draft) != {"concern", "reasons"}:
        raise ValueError(f"复核草稿键集非恰集: {sorted(draft)}")
    if not isinstance(draft["concern"], bool):
        raise ValueError("concern 须为布尔")
    if not isinstance(draft["reasons"], list) or \
            not all(isinstance(x, str) for x in draft["reasons"]):
        raise ValueError("reasons 须为字符串数组")
    for k, v in draft.items():
        if any(h in k.lower() for h in AMOUNT_HINT_KEYS):
            raise ValueError(f"金额暗示键在场（F-05 红线）: {k}")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            raise ValueError(f"数值型字段在场（F-05 红线）: {k}")
    return draft


def blackboard_write(db, run_id: str, stage: str, payload: dict, now) -> None:
    """共享黑板写入（collaborative 模式）：结构化产物按 (run_id, stage) 幂等
    落库；payload 经 json.dumps(sort_keys) 归一，可回放。"""
    db.execute(
        "INSERT OR REPLACE INTO factory_team_blackboard"
        "(run_id, stage, payload, created_at, synthetic) VALUES(?,?,?,?,1)",
        (run_id, stage,
         json.dumps(payload, ensure_ascii=False, sort_keys=True),
         now.isoformat(timespec="seconds") if hasattr(now, "isoformat")
         else str(now)))
    db.commit()


def blackboard_read(db, run_id: str, stage: str) -> dict:
    """共享黑板读取：缺省空 dict（读未写=空，不报错）。"""
    row = db.execute(
        "SELECT payload FROM factory_team_blackboard"
        " WHERE run_id=? AND stage=?", (run_id, stage)).fetchone()
    return json.loads(row[0]) if row else {}


def role_executor(tenant_id: str, request_id: str, role: str, user_prompt: str,
                  validator, mode: str = "rule") -> dict:
    """角色执行器（design §3 双轨接线）：rule 缺省=model 经 base.gateway.
    model_generate（F-02 全套复用：两档降级/留痕/成本归因/key 环境变量；role
    prompt 版本库加载，temperature 0 由 gateway 固定）。失败/校验拒收=降级 rule
    轨+degraded 留痕不静默（铁律 9 双口径分列）。**核算员不经本执行器**（恒
    rule——station_costing 结构断言承载）。"""
    if mode != "model":
        return {"track": "rule", "parsed": None, "answer": None,
                "degraded": False, "degrade_reason": None}
    conn = sqlite3.connect(PLATFORM_PATH)
    try:
        config = load_tenant_config(conn, tenant_id)
    finally:
        conn.close()
    result = model_generate(request_id, tenant_id, config,
                            system=_load_role_prompt(role),
                            user_prompt=user_prompt, function="team_role",
                            validator=validator)
    if not result["ok"]:
        return {"track": "rule", "parsed": None, "answer": None,
                "degraded": True,
                "degrade_reason": result["degrade_reason"] or "E_UPSTREAM_MODEL"}
    return {"track": "model", "parsed": result["parsed"],
            "answer": result["answer"], "degraded": bool(result["degraded"]),
            "degrade_reason": result["degrade_reason"]}


def run_team(db, tenant_id: str, inquiry_id: str, principal_id: str, now,
             request_id: str, mode: str = "rule",
             collaborative: bool = False) -> dict:
    """四站编排主入口（design §3）：返回 {run_id, status, ...}；交接留痕与
    trace 全在编排骨架内（可回放）。拒绝为如实返回值（非异常）。

    collaborative=False（缺省）：逐字既有四站路径，测试契约零改动。
    collaborative=True：opt-in 增强——各站结构化产物写共享黑板；站③.5
    独立复核员审价（rule 权威、model 只出意见）；复核关注点与合规结论
    冲突时升级 escalated+独立审计留痕，不静默取其一。铁律不变：核算员
    恒 rule、编排不签发、金额永不经过模型。"""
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
        (run_id, tenant_id, inquiry_id, mode,
         iso(now) if hasattr(now, "isoformat") else str(now)))
    db.commit()
    # model 轨执行器输出（双口径并记载体；rule 轨结果恒权威——铁律 9 分列）
    model_out = None

    def _finish(status: str, stop_stage=None, stop_reason=None, quote_id=None,
                extra=None) -> dict:
        db.execute(
            "UPDATE factory_team_runs SET status=?, stop_stage=?, stop_reason=?,"
            " quote_id=?, model_track=? WHERE run_id=?",
            (status, stop_stage, stop_reason, quote_id,
             json.dumps(model_out, ensure_ascii=False, sort_keys=True)
             if model_out else None, run_id))
        db.commit()
        trace.flush()
        out = {"run_id": run_id, "status": status, "inquiry_id": inquiry_id,
               "mode": mode, "synthetic": True}
        if model_out:
            out["model"] = model_out  # 双口径并记（口径标注=track 字段，铁律 9）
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
    if mode == "model":
        ex_analyzer = role_executor(
            tenant_id, request_id, "analyzer",
            json.dumps({"inquiry": {"part_no": part_no, "qty": qty},
                        "ontology_part_hint": part_no}, ensure_ascii=False),
            validate_features_json, mode=mode)
        model_out = {"analyzer": ex_analyzer}
    _handover("analyzer", "costing", "costing", station_span="analyzer",
              span_detail={"features_keys": sorted(features)})
    if collaborative:
        blackboard_write(db, run_id, "analyzer", features, now)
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
    if collaborative:
        # 金额不入黑板（F-05：金额永不经过模型/共享态只存结构摘要）
        blackboard_write(db, run_id, "costing",
                         {"tier": cost["tier"],
                          "rate_card_version": cost["rate_card_version"],
                          "layers": [l["layer"] for l in cost["layers"]],
                          "route": [s["name"] if isinstance(s, dict) else s
                                    for s in cost["route"]],
                          "source_track": "rule"}, now)
    # ---- 站③ 合规审查员（规则权威） ----
    if mode == "model":
        ex_compliance = role_executor(
            tenant_id, request_id, "compliance",
            json.dumps({"checkpoints": ["价格承诺字段非空", "快估不进签发",
                                        "费率卡版本在位", "工艺路线非空"],
                        "tier": cost["tier"]}, ensure_ascii=False),
            None, mode=mode)
        model_out = {**(model_out or {}), "compliance": ex_compliance}
    verdict = station_compliance(cost, latest_published(db))
    ok, reason = verdict["ok"], verdict["reason"]
    trace.span(HANDOVER_STEP, "team:compliance", {"stage": "compliance",
                                                  "pass": ok})
    if not ok:
        return _finish("refused", "compliance", reason)
    if collaborative:
        blackboard_write(db, run_id, "compliance",
                         {"ok": ok, "reason": reason,
                          "rate_card_version": cost["rate_card_version"]}, now)
        # ---- 站③.5 独立复核员（rule 权威；model 只出意见） ----
        board = {s: blackboard_read(db, run_id, s) for s in COLLAB_STAGES}
        review_prompt = json.dumps(
            {"blackboard": board,
             "checkpoints": ["成本结构异常", "档位边界", "工序路线完整性"]},
            ensure_ascii=False)
        if mode == "model":
            ex_review = role_executor(
                tenant_id, request_id, "reviewer", review_prompt,
                validate_review_json, mode=mode)
            if ex_review["track"] == "model" and ex_review["parsed"]:
                review_opinion = ex_review["parsed"]
                review_track = "model"
            else:
                review_opinion = {"concern": False, "reasons": []}
                review_track = "rule_fallback"
        else:
            review_opinion = {"concern": False, "reasons": []}
            review_track = "rule"
        blackboard_write(db, run_id, "review",
                         {**review_opinion, "track": review_track}, now)
        # 独立审计事件（不并入 team_handover 恰3行）+ trace 子 span
        review_detail = {"run_id": run_id, "role": "reviewer",
                         "concern": review_opinion["concern"],
                         "reasons": review_opinion["reasons"],
                         "track": review_track}
        log_step(request_id, tenant_id, None, REVIEW_STEP, review_detail,
                 path=AUDIT_PATH)
        trace.span(REVIEW_STEP, "team:review", review_detail)
        # 冲突仲裁：复核关注 + 合规通过 = 分歧升级，不静默签发
        if review_opinion["concern"]:
            conflict_detail = {"run_id": run_id,
                               "compliance_ok": ok,
                               "reviewer_concern": True,
                               "resolution": "escalated_to_human"}
            trace.span(REVIEW_STEP, "team:arbitration", conflict_detail)
            return _finish("escalated", "review", "review_conflict",
                           extra={"review": review_opinion,
                                  "blackboard_stages": list(COLLAB_STAGES)})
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
