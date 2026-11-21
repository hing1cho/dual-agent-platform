"""chat 域路由（REF1 T10，specs/refactor1-batch design §3 ⑥）：chat+segments+
finalize+wiring。chat 纯函数段化：解析段/判定段（安全层+三段式路由）/超限预判/
judged 落盘段/退款执行段/计量段各自成函数，chat() 为 ≤60 行编排层。

判定语义/审计形状/trace 投影/错误包络/存在性不泄漏逐位不变（S3 形状守恒=
拆分正确性的机器证明：全量 pytest+gate 25+run_eval+十验收零回归）；代码原文
自 main.py 逐字搬移（段化=行块搬入函数体，语句逐字，注释随代码走/升为 docstring）。
"""
import sys
import uuid

from fastapi import APIRouter, Depends, Request

from apps.service.deps import (
    AUDIT_PATH,
    TRACE_PATH,
    _error_response,
    _log_denied,
    _now_ts,
    _platform_conn,
    _request_id,
    _tenant_pack,
    require_auth,
)
from apps.service.judge import judge, safety_check
from apps.service.refund_guard import parse_order_id, refund_guard
from base import clock
from base.audit.log import log_step
from base.audit.trace import Trace
from base.billing.meter import record_event
from base.dialogue.router import escalation_reason, route
from base.gateway.gateway import (
    RateLimitError,
    check_rate_limit,
    load_tenant_config,
    reply as gateway_reply,
)
from base.orders.refund_executor import REFUND_AUTO_LIMIT_CENTS, execute_refund
from base.packs.loader import LoadError
from base.orders.service import collect_verification_sources
from base.security.validate import collect_sources
from base.tenants.db import ScopeError, open_tenant_db
from base.workflow.closure import ensure_schema as closure_ensure_schema
from base.workflow.shadow import SHADOW_ANSWER_PREFIX, shadow_config

from apps.service.routers.chat_segments import (  # noqa: E402
    _faq_segment,
    _rag_segment,
    _verify_segment,
    finalize_answer,
)

router = APIRouter()


def _judged_audit_detail(status, intent, result, forced_reason=None):
    """judged 审计行/主 span detail 组装（specs/m3-supplement design §2，T2）：
    status=escalated 时增 escalation_reason（判定链既有信号映射，见
    base.dialogue.router.escalation_reason；无法归类=「客户主动」缺省+warn 日志，
    不许空值；D9 超限预判以 forced_reason="超权限" 注入——权限上限信号不走 hits）。
    resolved/unresolved 不携带该字段（契约 §6 加字段=judged 条件字段，加字段合规）。
    """
    detail = {"status": status, "intent": intent}
    if status != "escalated":
        return detail
    reason = forced_reason or escalation_reason(result)
    if reason is None:
        reason = "客户主动"
        print("warn: escalation_reason 无法归类（escalated 判定无可映射信号），"
              "按口径缺省=客户主动", file=sys.stderr)
    detail["escalation_reason"] = reason
    return detail


def _chat_refund_wiring(db, request_id, tenant_id, order_id, amount_cents,
                        initiator, answer, now, pack):
    """D9 退款执行器接线（specs/m3-supplement specs.md S1；授权链=CHANGE-PLAN-M3-ADJ-v1
    C04 + proposal D1 用户拍板=A）：resolved+intent=refund → execute_refund →
    话术/状态按结果分支（契约 §6 例外一：成功→metered、失败→responded，恰 4 行审计；
    超限不进执行器——零 refund 事件，100% 转人工，FR-B05 口径）。话术=场景包字段
    （行业内容不进控制面，solutions/0001）。返回 (status, answer, refund_detail)，
    refund_detail 非 None 时由调用方补写 trace 主 span（与审计 refund 行同形状同序）。
    """
    closure_ensure_schema(db)  # refunds/disputes 运行期建表（幂等，M3 D4 同口径）
    if amount_cents > REFUND_AUTO_LIMIT_CENTS:
        return "escalated", pack["refund_over_limit_answer"], None
    result = execute_refund(db, request_id, None, order_id, amount_cents, now,
                            audit_path=AUDIT_PATH, initiator=initiator,
                            tenant_id=tenant_id)
    st = result["status"]
    if st == "executed":
        # 成功=登记完成口径（judge/model 渲染答案保留；S2 点名订单的模板改写由
        # 调用方在 rule 替身模式执行——模型模式答案不重写，见 _refund_execute）；
        # refund_detail 与审计 refund 行同形状同序（契约 §6 例外一）——SEC1 S10/
        # 变更单④ 加字段 after_sales_id 双写（审计行=trace span 形状一致）
        return "resolved", answer, {"order_id": order_id,
                                    "amount_cents": amount_cents,
                                    "status": "executed",
                                    "after_sales_id": result["after_sales_id"]}
    if st == "duplicate":
        return "escalated", pack["refund_duplicate_answer"], None
    # failed：refunds=rolled_back（回滚记账）+disputes 入队 → 已转人工核对口径
    return "escalated", pack["refund_fail_answer"], {"order_id": order_id,
                                                     "amount_cents": amount_cents,
                                                     "status": "rolled_back"}


def _emit_classify_span(trace, route_result: dict) -> None:
    """路由分类模型调用留痕（gateway:classify 子 span，C02 detail 形状）。"""
    cc = route_result.get("classify_call")
    if not cc:
        return
    trace.span("judged", "gateway:classify",
               {"mode": "model", "model": cc["tier"],
                "degraded": bool(cc["degraded"]),
                "degrade_reason": cc["degrade_reason"],
                "usage": cc["usage"] or {"prompt_tokens": None,
                                         "completion_tokens": None},
                "cost_cents": cc["cost_cents"]},
               status="degraded" if cc["degraded"] else "ok")


# ============ chat 纯函数段化（REF1 T10：语句逐字搬移成段函数） ============


async def _parse_chat_body(req: Request, request_id: str):
    """段0 解析与校验：body 须 JSON 对象+text 非空（422 不写审计，C02 口径）。"""
    try:
        body = await req.json()
    except Exception:
        return None, None, _error_response("E_VALIDATION", request_id,
                                           "请求体必须为 JSON")
    if not isinstance(body, dict):
        return None, None, _error_response("E_VALIDATION", request_id,
                                           "请求体必须为 JSON 对象")
    session_id = body.get("session_id")
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return None, None, _error_response("E_VALIDATION", request_id)
    return session_id, text, None


def _load_gateway_config(tenant_id: str):
    """段0.1 网关租户配置+影子开关（B-S4 design §4；配置优先级照契约 §5）。"""
    config_conn = _platform_conn()
    try:
        config = load_tenant_config(config_conn, tenant_id)
        # 影子开关（specs/m4-batch specs.md S3/design §3，T05）：缺省 0=既有行为逐字
        shadow_on = shadow_config(config_conn, tenant_id)["mode"] == 1
    finally:
        config_conn.close()
    return config, shadow_on


def _resolve_session(db, session_id, tenant_id: str, request_id: str):
    """段0.2 会话解析：缺省生成新会话；跨租户会话与不存在同响应（S4 存在性不泄漏）。"""
    if session_id is None:
        session_id = f"sess-{uuid.uuid4().hex[:12]}"
        db.execute("INSERT INTO sessions(id, tenant_id, created_at) VALUES(?,?,?)",
                   (session_id, tenant_id,
                    clock.now().isoformat(timespec="seconds")))
        db.commit()
        return session_id, None
    owned = db.execute("SELECT 1 FROM sessions WHERE id=? AND tenant_id=?",
                       (session_id, tenant_id)).fetchone()
    if not owned:
        # 存在性不泄漏：他租户会话与不存在会话同一响应（S4）
        _log_denied(request_id, tenant_id, "E_CROSS_TENANT", "cross_tenant_session")
        return None, _error_response("E_CROSS_TENANT", request_id)
    return session_id, None


def _judge(request_id, tenant_id, config, mode: str, text: str, PACK: dict, db, trace):
    """判定段（B-S6 design §4 新流程）：安全层（规则，模型零参与）→ 三段式路由
    （FR-B03）→ 段1/段2/段3 → task 段与低置信兜底走既有判定链路（gateway_reply，
    语义零改动）。返回 (result, route_result, fragments)。"""
    route_result = None
    fragments = ()  # 本答案引用的检索片段文本（faq/rag 段；数字溯源来源）
    if safety_check(text, PACK) is not None:
        # S1 安全层命中：既有判定路径（四级判定语义零改动；非 resolved 恒不调
        # 模型——模型零参与，行为与 B-S4 签收态逐字一致）
        result = gateway_reply(request_id, tenant_id, config, text, PACK, db,
                               trace, judge_fn=judge)
    else:
        route_result = route(text, db, PACK, mode=mode, request_id=request_id,
                             tenant_id=tenant_id, config=config)
        _emit_classify_span(trace, route_result)
        seg = route_result["segment"]
        if seg == "faq":
            result, fragments = _faq_segment(db, route_result, mode)
        elif seg == "rag":
            result, fragments = _rag_segment(request_id, tenant_id, config, mode,
                                             text, route_result)
        elif seg == "task" and route_result["task_signal"] == "id":
            result, fragments = _verify_segment(text, db, mode)
        else:
            # task（意图关键词/模型分类）与低置信兜底：既有判定链路语义零改动
            result = gateway_reply(request_id, tenant_id, config, text, PACK, db,
                                   trace, judge_fn=judge)
    return result, route_result, fragments


def _refund_answer_for_order(db, PACK: dict, order_id: str,
                             order_status: str = None):
    """S2 点名订单答案渲染（编排层；judge.py 零 diff）：refund 模板字段=解析
    订单行。order_status 缺省查库（T02 执行后回写 refunded——渲染时序=请求时点
    状态由调用方透传，与 judge._render judged 时点语义一致）。模板缺失=None。"""
    template = next((i["answer_template"] for i in PACK["intents"]
                     if i["name"] == "refund"), None)
    if template is None:
        return None
    if order_status is None:
        row = db.execute("SELECT status FROM orders WHERE id=?",
                         (order_id,)).fetchone()
        if row is None:
            return None
        order_status = row[0]
    return (template.replace("{order_id}", order_id)
            .replace("{order_status}", order_status))


# 状态可退校验 denylist（S2"状态可退"种子态语义；"refunded"态由 S3 执行器
# 订单级守卫承载=分层：guard 管种子态、执行器管退款历史——EXECUTION-NOTES §3.2）
REFUND_BLOCKED_ORDER_STATUSES = ("退款中",)


def _refund_over_limit_precheck(db, status: str, intent, answer: str, PACK: dict,
                                text: str = ""):
    """D9 超限预判+S2 订单解析（judged 落盘前；specs/m3-supplement design §2
    "权限上限→超权限"+SEC1 specs.md S2 口径=解析订单号，用户 2026-11-21 拍板）：

    - 未点名订单（文本无 SO-\\d+-\\d+）→ guard_reason=order_not_specified
      （恒首单语义退役——不执行不编造，转人工）；
    - 点名订单不存在（per-tenant 库结构隔离=归属语义；存在性不泄漏包络）→
      guard_reason=order_unresolvable；
    - 点名订单状态不可退（refundng 种子态）→ guard_reason=order_status_not_refundable；
    - 点名订单金额>自动上限=权限上限转人工，judged 行即如实记 escalated+
      escalation_reason=超权限；超限不进执行器（契约 §6：零 refund 事件）；
    - 通过 → refund_order=(order_id, amount_cents) 进执行器。

    guard_reason 非 None 时 refund_order 恒 None（拒绝路径零执行器零计量——
    拒绝裁决在 judged 落盘后由 refund_guard 复核定稿，本预判=解析+超限）。
    返回 (status, answer, refund_order, forced_reason, guard_reason)。"""
    refund_order = None
    forced_reason = None
    guard_reason = None
    if status == "resolved" and intent == "refund":
        order_id = parse_order_id(text)
        if order_id is None:
            # S2：未点名订单=转人工（宁可转人工；不执行不编造）
            return status, answer, None, None, "order_not_specified"
        row = db.execute("SELECT amount_cents, status FROM orders WHERE id=?",
                         (order_id,)).fetchone()
        if row is None:
            # S2：不存在/跨租户（per-tenant 库结构隔离=归属语义）→ 转人工，
            # 存在性不泄漏包络（不编造不区分）
            return status, answer, None, None, "order_unresolvable"
        if row[0] > REFUND_AUTO_LIMIT_CENTS:
            status = "escalated"
            forced_reason = "超权限"
            answer = PACK["refund_over_limit_answer"]
        elif row[1] in REFUND_BLOCKED_ORDER_STATUSES:
            guard_reason = "order_status_not_refundable"
        else:
            # (order_id, amount_cents, order_status@请求时点)——答案渲染与超限
            # 预判同源同时点（judge._render judged 时点语义保持）
            refund_order = (order_id, row[0], row[1])
    return status, answer, refund_order, forced_reason, guard_reason


def _emit_judged(trace, request_id, tenant_id, session_id, status, intent, result,
                 forced_reason, pack_version, route_result):
    """judged 落盘段：审计行（specs/m3-supplement design §2：escalated 增
    escalation_reason，组装点唯一）+judge 子 spans（判定依据回溯，design §3：
    由 result["hits"] 逐条映射；route 层附路由元数据——安全层/网关路径形状零
    改动）+gateway 子 span（C02 detail 形状）+judged 主 span（detail 镜像审计
    judged 行；含 pack_version/segment 判定依据）。返回 segment_value（响应用）。"""
    segment_value = route_result["segment"] if route_result is not None else None
    judged_detail = _judged_audit_detail(status, intent, result,
                                         forced_reason=forced_reason)
    log_step(request_id, tenant_id, session_id, "judged", judged_detail,
             path=AUDIT_PATH)
    for h in result["hits"]:
        detail = {"hit": h["hit"], "keyword": h["keyword"], "intent": h["intent"]}
        if h["layer"] == "route":
            detail.update({"segment": segment_value,
                           "router_mode": route_result["router_mode"],
                           "task_signal": route_result["task_signal"],
                           "router_degraded": route_result["degraded"]})
        trace.span("judged", f"judge:{h['layer']}", detail)
    trace.span("judged",
               f"gateway:{'model' if result['mode'] == 'model' else 'stand_in'}",
               {"mode": result["mode"], "model": result.get("model"),
                "degraded": result.get("degraded", False),
                "degrade_reason": result.get("degrade_reason"),
                "usage": result.get("usage") or {"prompt_tokens": None,
                                                 "completion_tokens": None},
                "cost_cents": result.get("cost_cents")},
               status="degraded" if result.get("degraded") else "ok")
    trace.set_answer_source(result.get("answer_source", "rule_stand_in"))
    trace.span("judged", "judged",
               {**judged_detail, "pack_version": pack_version,
                "segment": segment_value})
    return segment_value


def _refund_execute(db, trace, request_id, principal, status, answer, refund_order,
                    guard_reason, shadow_on: bool, PACK: dict,
                    answer_from_rule: bool = True):
    """D9 执行段（judged 落盘后——契约 §6 judged→refund 顺序）：影子模式跳过
    执行器（dry-run 只建议不执行=零副作用，specs.md S3 零对外发送口径；判定
    超限预判仍执行——judged 行忠实反映判定链）。判定链路（judge/安全层/路由）
    零改动——本段只消费判定结果。S1 守卫拒绝（guard_reason 非 None）→不调执行器
    +话术改写 refund_guard_answer（诚实：判定认了意图，执行被守卫拦下，账面零
    计费零退款——design §1 定稿）。refund 主 span 与审计 refund 行同形状同序
    （契约 §6 例外一，verify_traces 投影对账）；幂等无 refund 事件（执行器零写）；
    超限已在预判拦截，不会进本段。返回 (status, answer, refund_detail)。"""
    refund_detail = None
    if refund_order is not None:
        if not shadow_on:
            status, answer, refund_detail = _chat_refund_wiring(
                db, request_id, principal.get("tenant_id"), refund_order[0],
                refund_order[1],
                initiator=principal.get("principal_id"), answer=answer,
                now=clock.now(), pack=PACK)
            if refund_detail is not None:
                trace.span("refund", "refund", refund_detail)
        # S2 点名订单答案（仅 rule 替身模式改写——judge._render 的 {order_id}
        # 恒首行，编排层以解析订单重渲染；模型模式答案不重写=模型轨语义不变；
        # 影子 dry-run 同罩——影子答案与正式目标一致；状态=请求时点透传）
        if answer_from_rule and status == "resolved":
            answer = (_refund_answer_for_order(db, PACK, refund_order[0],
                                               refund_order[2]) or answer)
    elif guard_reason is not None and status == "resolved":
        answer = PACK["refund_guard_answer"]
    return status, answer, refund_detail


def _meter_or_respond(db, trace, request_id, tenant_id, session_id, status: str,
                      shadow_on: bool, guard_reason=None) -> bool:
    """计量段（specs.md S3；契约 §6 不新增 step）：仅 resolved 且非影子且非守卫
    拒绝=metered（登记+审计+span）；escalated/unresolved/影子/守卫拒绝=responded
    不计量——影子期免费=零计量；守卫拒绝=执行未发生不构成办结（S1 零计费口径，
    design §1 定稿）。守卫拒绝 responded detail 增 executed=false+
    refund_guard_reason（加字段合规，诚实=执行未发生+拒绝可归因）。返回 billable。"""
    if status == "resolved" and not shadow_on and guard_reason is None:
        record_event(db, request_id, session_id, "resolution",
                     now=clock.now())  # 装配层注入（T11 收拢）
        log_step(request_id, tenant_id, session_id, "metered",
                 {"event_type": "resolution"}, path=AUDIT_PATH)
        trace.span("metered", "metered", {"event_type": "resolution"})
        return True
    detail = {"status": status}
    if guard_reason is not None:
        detail["executed"] = False
        detail["refund_guard_reason"] = guard_reason
    log_step(request_id, tenant_id, session_id, "responded",
             detail, path=AUDIT_PATH)
    trace.span("responded", "responded", detail)
    return False


def _check_rate_limit_or_err(tenant_id: str, config: dict, request_id: str):
    """限流段：计数在判定之前（design §2）；429 不写审计/trace（specs.md S6，与 422 同口径）。"""
    try:
        check_rate_limit(tenant_id, config["rate_limit_rps"])
    except RateLimitError:
        return _error_response("E_RATE_LIMIT", request_id)
    return None


def _load_pack_or_err(tenant_id: str, request_id: str):
    """租户场景包加载段（B-S7 S3：按 principal 租户 pack_id 加载；判定逻辑零改动）；
    pack_id 配置错误=服务端配置问题（非客户端输入）→ E_INTERNAL 带 request_id 可回溯。"""
    try:
        return _tenant_pack(tenant_id), None
    except LoadError:
        return None, _error_response("E_INTERNAL", request_id, "场景包加载失败")


def _emit_received(request_id, tenant_id, session_id, text: str):
    """received 段（审计与 trace 并列埋点；trace 形状=契约 §6 C02）。返回 Trace。"""
    log_step(request_id, tenant_id, session_id, "received",
             {"text_len": len(text)}, path=AUDIT_PATH)
    trace = Trace(TRACE_PATH, _now_ts(), request_id, tenant_id, session_id)
    trace.span("received", "received", {"text_len": len(text)})
    return trace


def _build_chat_response(request_id, session_id, status, answer, result,
                         route_result, segment_value, billable, shadow_on: bool):
    """响应组装（形状逐字：mode=网关实际模式/segment/citations/billable/synthetic；
    影子标注缺省 0=响应形状零改动，无 shadow 键）。"""
    resp = {
        "request_id": request_id,
        "session_id": session_id,
        "status": status,
        "answer": answer,
        "mode": result["mode"],  # 响应 mode 取网关实际模式（B-S4 design §4）
        "segment": segment_value,  # B-S6 FR-B03：三段式路由结果（safety 路径=null）
        "citations": route_result["citations"] if route_result is not None else [],
        "billable": billable,
        "synthetic": True,
    }
    if shadow_on:
        resp["shadow"] = True  # 影子标注（缺省 0=响应形状零改动，无此键）
    return resp


@router.post("/api/chat")
async def chat(req: Request, principal: dict = Depends(require_auth("chat:send"))):
    """chat 编排层（段化 ≤60 行）：解析→配置/限流→会话→包→received→判定→
    超限预判→judged 落盘→退款执行→finalize→计量→落库→响应。"""
    request_id = _request_id(req)
    session_id, text, err = await _parse_chat_body(req, request_id)
    if err is not None:
        return err
    tenant_id = principal["tenant_id"]  # 租户身份唯一来源=token（design §6）
    config, shadow_on = _load_gateway_config(tenant_id)
    err = _check_rate_limit_or_err(tenant_id, config, request_id)
    if err is not None:
        return err
    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        # 理论不可达（token 租户必注册）；保留 E_TENANT_UNKNOWN 码位（design §5）
        return _error_response("E_TENANT_UNKNOWN", request_id)
    try:
        session_id, err = _resolve_session(db, session_id, tenant_id, request_id)
        if err is not None:
            return err
        (PACK, PACK_VERSION), err = _load_pack_or_err(tenant_id, request_id)
        if err is not None:
            return err
        trace = _emit_received(request_id, tenant_id, session_id, text)
        mode = config.get("gateway_mode") or "rule_stand_in"
        result, route_result, fragments = _judge(request_id, tenant_id, config,
                                                 mode, text, PACK, db, trace)
        status, answer, intent = (result["status"], result["answer"],
                                  result["intent"])
        status, answer, refund_order, forced_reason, guard_reason = \
            _refund_over_limit_precheck(db, status, intent, answer, PACK, text)
        segment_value = _emit_judged(trace, request_id, tenant_id, session_id,
                                     status, intent, result, forced_reason,
                                     PACK_VERSION, route_result)
        # S1 守卫复核（judged 落盘后、执行器前——design §1 定稿）：否定/疑问词表
        # 命中=拒绝执行（判定主干零触碰：judged 行已如实记录判定结果，本段只改
        # 道执行）；未点名/不存在/不可退已在预判记 guard_reason
        if status == "resolved" and intent == "refund":
            guard = refund_guard(text, PACK)
            if not guard["ok"]:
                guard_reason = guard["reason"]  # 词表命中优先于解析类原因
            if guard_reason is not None:
                refund_order = None  # 零退款写路径（refunds/orders 零新写）
        status, answer, _rd = _refund_execute(
            db, trace, request_id, principal, status, answer, refund_order,
            guard_reason, shadow_on, PACK,
            answer_from_rule=(result["mode"] != "model"))
        # F-05 输出校验+脱敏（渲染后、返回前；B-S6：检索片段文本并入溯源来源）
        answer = finalize_answer(answer,
                                 collect_sources(db, PACK) | set(fragments),
                                 PACK["fallback_answer"],
                                 sources_extra=collect_verification_sources(db))
        if shadow_on:  # 影子标注（前缀无数字；validate 已在 finalize_answer 内执行）
            answer = SHADOW_ANSWER_PREFIX + answer
        billable = _meter_or_respond(db, trace, request_id, tenant_id,
                                     session_id, status, shadow_on,
                                     guard_reason=guard_reason)
        trace.flush()  # 成功路径 flush 点：恰 1 行（design §1）
        db.execute("INSERT INTO messages(session_id, role, text, request_id, created_at) "
                   "VALUES(?,?,?,?,?)",
                   (session_id, "user", text, request_id,
                    clock.now().isoformat(timespec="seconds")))
        db.commit()
    finally:
        db.close()
    return _build_chat_response(request_id, session_id, status, answer, result,
                                route_result, segment_value, billable, shadow_on)
