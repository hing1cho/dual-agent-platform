"""chat 域路由（REF1 T10，specs/refactor1-batch design §3 ⑥）：chat+segments+
finalize+wiring。chat 纯函数段化：解析段/判定段（安全层+三段式路由）/超限预判/
judged 落盘段/退款执行段/计量段各自成函数，chat() 为 ≤60 行编排层。

判定语义/审计形状/trace 投影/错误包络/存在性不泄漏逐位不变（S3 形状守恒=
拆分正确性的机器证明：全量 pytest+gate 25+run_eval+十验收零回归）；代码原文
自 main.py 逐字搬移（段化=行块搬入函数体，语句逐字，注释随代码走/升为 docstring）。

SEC1 I1-EXT（CHANGE-PLAN-SEC1-I1-EXT-v1）：refund 超限预判/订单解析包装/执行器
接线/执行段 5 符号下沉 apps/service/refund_guard.py（纯移动剪切粘贴逐字零逻辑
改动；调用点与 S1 守卫复核留在本文件 chat() 编排层）。
"""
import os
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
# I1-EXT 纯移动：_chat_refund_wiring 下沉 refund_guard.py，此处回 import 供
# tests/test_chat_refund_wiring.py chat_mod._chat_refund_wiring 直调兼容
from apps.service.refund_guard import (  # noqa: F401
    _chat_refund_wiring, _refund_execute, _refund_over_limit_precheck,
    refund_guard)
from base import clock
from base.audit.log import log_step
from base.audit.trace import Trace
from base.billing.meter import record_event
from base.dialogue.reference import resolve_reference  # MT15 REF-ARCH T04：实体引用解析（纯函数）
from base.dialogue.router import escalation_reason, route
from base.dialogue.window import assemble_window  # B-S14 T03：窗口装配器（纯函数）
from base.gateway.gateway import (
    RateLimitError,
    check_rate_limit,
    load_tenant_config,
    reply as gateway_reply,
)
# 长期记忆（opt-in）：ENABLE_LONG_TERM_MEMORY=1 时才注入/抽取；默认零行为改动。
from base.memory import (  # noqa: E402
    ensure_facts_schema as _ensure_facts_schema,
    extract_facts as _extract_facts,
    format_facts_for_window as _format_facts_for_window,
    load_facts as _load_facts,
    upsert_facts as _upsert_facts,
)
from base.packs.loader import LoadError
from base.orders.service import collect_verification_sources
from base.security.validate import collect_sources
from base.tenants.db import ScopeError, open_tenant_db
from base.workflow.shadow import SHADOW_ANSWER_PREFIX, shadow_config

from apps.service.kb_facts import (  # R-UCIR200 结构化事实 KB 直路
    fact_answer_line, kb_fact_route)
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


def _judge(request_id, tenant_id, config, mode: str, text: str, PACK: dict, db, trace,
           window=None):
    """判定段（B-S6 design §4 新流程）：安全层（规则，模型零参与）→ 三段式路由
    （FR-B03）→ 段1/段2/段3 → task 段与低置信兜底走既有判定链路（gateway_reply，
    语义零改动）。返回 (result, route_result, fragments)。
    B-S14 T03（specs/b-s14-multiturn design §3）：window=窗口装配器输出（可 None）
    ——注入面=RAG 段（_rag_segment model 分支）+task/兜底段（gateway_reply
    history 加参，D-T03-1）；判定只看当前 text（护栏 3），记忆只参与已 resolved
    后的答复生成。"""
    route_result = None
    fragments = ()  # 本答案引用的检索片段文本（faq/rag 段；数字溯源来源）
    if safety_check(text, PACK) is not None:
        # S1 安全层命中：既有判定路径（四级判定语义零改动；非 resolved 恒不调
        # 模型——模型零参与，行为与 B-S4 签收态逐字一致）
        result = gateway_reply(request_id, tenant_id, config, text, PACK, db,
                               trace, judge_fn=judge)
    else:
        # MT15 REF-ARCH T04：历史只参与实体引用解析（护栏 3 有界例外）；
        # 安全层上方已用原始 text 判定完毕，此处 resolved 仅进非安全路径。
        resolved = resolve_reference(text, window, db)
        # 结构化交易事实窄路：仅在业务键+交易底表提示+UCI Retail 知识卡同时在场
        # 时接管；其余文本走既有三段式路由（冻结强信号序零改动）。
        kb_route = kb_fact_route(db, resolved)
        if kb_route is not None:
            route_result = kb_route
            result, fragments = _rag_segment(request_id, tenant_id, config, mode,
                                             resolved, route_result, window=window)
            if result.get("answer_source") != "model":
                # 规则轨/模型降级：只取 A: 真值行；模型成功时保留模型答案。
                result["answer"] = fact_answer_line(kb_route["retrieval_hits"][0])
        else:
            route_result = route(resolved, db, PACK, mode=mode, request_id=request_id,
                                 tenant_id=tenant_id, config=config)
            _emit_classify_span(trace, route_result)
            seg = route_result["segment"]
            if seg == "faq":
                result, fragments = _faq_segment(db, route_result, mode)
            elif seg == "rag":
                result, fragments = _rag_segment(request_id, tenant_id, config, mode,
                                                 resolved, route_result, window=window)
            elif seg == "task" and route_result["task_signal"] == "id":
                result, fragments = _verify_segment(resolved, db, mode)
            else:
                # task（意图关键词/模型分类）与低置信兜底：既有判定链路语义零改动
                result = gateway_reply(request_id, tenant_id, config, resolved, PACK, db,
                                       trace, judge_fn=judge, history=window)
    return result, route_result, fragments


def _emit_judged(trace, request_id, tenant_id, session_id, status, intent, result,
                 forced_reason, pack_version, route_result, context_turns=None):
    """judged 落盘段：审计行（specs/m3-supplement design §2：escalated 增
    escalation_reason，组装点唯一）+judge 子 spans（判定依据回溯，design §3：
    由 result["hits"] 逐条映射；route 层附路由元数据——安全层/网关路径形状零
    改动）+gateway 子 span（C02 detail 形状）+judged 主 span（detail 镜像审计
    judged 行；含 pack_version/segment 判定依据）。返回 segment_value（响应用）。
    B-S14 T03（specs/b-s14-multiturn design §3）：context_turns=trace judged 主
    span detail 条件字段（仅 mode=model+resolved+窗口非空+answer_source=model
    时携带=[轮序号]；契约 §6 judged 加字段合规；审计 judged 行零改动=键集不受
    影响，base_schema JUDGED_CONDITIONAL_FIELDS 同步登记）。"""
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
    judged_main_detail = {**judged_detail, "pack_version": pack_version,
                          "segment": segment_value}
    if context_turns:  # B-S14 T03：条件字段（仅多轮生效时携带，缺省路径零改动）
        judged_main_detail["context_turns"] = context_turns
    trace.span("judged", "judged", judged_main_detail)
    return segment_value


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
        # B-S14 T03（specs/b-s14-multiturn design §3）：窗口装配（仅 mode=model；
        # rule_stand_in 路径零改动）。当前 user 行尚未落库（落库在响应组装后），
        # messages 表=此前各轮（user+assistant 交替）——装配器过滤同 session
        # （硬隔离）+轮序号可审计（F-06"引用了哪几轮"）。
        window = None
        if mode == "model":
            hist_rows = db.execute(
                "SELECT id, session_id, role, text, created_at FROM messages"
                " WHERE session_id=? ORDER BY created_at, id",
                (session_id,)).fetchall()
            window = assemble_window(
                [{"id": r[0], "session_id": r[1], "role": r[2], "text": r[3],
                  "created_at": r[4]} for r in hist_rows],
                session_id)
            # 长期记忆注入（opt-in）：只 appended 到 window 尾部供生成段读取；
            # 判定层 _judge 仍只收当前 text（护栏 3 零触碰）。
            if os.environ.get("ENABLE_LONG_TERM_MEMORY") == "1":
                _ensure_facts_schema(db)
                facts = _load_facts(db, tenant_id)
                window = list(window) + _format_facts_for_window(facts)
        result, route_result, fragments = _judge(request_id, tenant_id, config,
                                                 mode, text, PACK, db, trace,
                                                 window=window)
        # B-S14 T03：context_turns 条件值（仅 mode=model+resolved+窗口非空+
        # 答案来源=model——degraded 降级规则版不携带，诚实=上下文未实际参与生成）
        context_turns = None
        if (mode == "model" and window
                and result["status"] == "resolved"
                and result.get("answer_source") == "model"):
            context_turns = sorted({o["turn_seq"] for o in window})
        status, answer, intent = (result["status"], result["answer"],
                                  result["intent"])
        status, answer, refund_order, forced_reason, guard_reason = \
            _refund_over_limit_precheck(db, status, intent, answer, PACK, text)
        segment_value = _emit_judged(trace, request_id, tenant_id, session_id,
                                     status, intent, result, forced_reason,
                                     PACK_VERSION, route_result,
                                     context_turns=context_turns)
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
        # B-S14 T01（specs/b-s14-multiturn specs.md S1/design §1）：助手回复落库
        # ——响应组装后写 role=assistant 行（text=最终答案 finalize 后含影子前缀，
        # request_id/session 同）——四结局全落，历史自此完整；messages=业务库非
        # 审计，判定/计量/审计步序不变式零影响。
        db.execute("INSERT INTO messages(session_id, role, text, request_id, created_at) "
                   "VALUES(?,?,?,?,?)",
                   (session_id, "user", text, request_id,
                    clock.now().isoformat(timespec="seconds")))
        db.execute("INSERT INTO messages(session_id, role, text, request_id, created_at) "
                   "VALUES(?,?,?,?,?)",
                   (session_id, "assistant", answer, request_id,
                    clock.now().isoformat(timespec="seconds")))
        # 长期记忆抽取（opt-in）：只从当前 user text 抽，规则零模型、零金额。
        if os.environ.get("ENABLE_LONG_TERM_MEMORY") == "1":
            _ensure_facts_schema(db)
            _upsert_facts(db, tenant_id, session_id, _extract_facts(text),
                          clock.now())
        db.commit()
    finally:
        db.close()
    return _build_chat_response(request_id, session_id, status, answer, result,
                                route_result, segment_value, billable, shadow_on)
