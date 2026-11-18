"""FastAPI 装配层：无业务逻辑，控制流为确定性代码（design §6）。

切片 2（B M2 租户隔离）：Bearer 鉴权中间件 + 统一错误包络（契约 §2）+ denied 审计
（CHANGE-PLAN-S2-ADJ-v1 C02）。租户身份唯一来源=token，请求体不携带 tenant_id。
审计不变式（specs.md S7）：成功完成判定=恰好 3 行（received→judged→metered/responded）；
401/403/E_CROSS_TENANT 恰好 1 行 denied；422/404(E_TENANT_UNKNOWN) 不写审计。

切片 3（B-S3 可观测真实化，design §3）：trace 埋点（base/audit/trace.py，契约 §6 +
CHANGE-PLAN-B3B4-ADJ-v1 C02 形状）——chat 成功路径 span 串联（received → judge 子 spans
→ gateway 子 span → judged 主 span → metered/responded 主 span）；denied 路径在
_log_denied 旁并列写单主 span trace 行（两侧 request_id 集合相等）。审计语义零改动。
"""
import hashlib
import json
import os
import re
import sqlite3
import sys
import uuid

import csv as _csv
import io as _io

from fastapi import Depends, FastAPI, Request
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    Response,
)

from base import clock
from base.audit.log import log_step
from base.packs.loader import LoadError, load_pack, resolve_pack_path
from base.audit.trace import Trace
from base.billing.meter import record_event
from apps.service.judge import judge, safety_check  # T04: judge 装配层注入（消 base→apps 环）
from base.dialogue.router import (
    ORDER_ID_RE,
    PRODUCT_ID_RE,
    escalation_reason,
    faq_direct_answer,
    rag_model_prompt,
    rag_rule_answer,
    route,
)
from base.gateway.gateway import (
    RateLimitError,
    check_rate_limit,
    load_tenant_config,
    model_generate,
    reply as gateway_reply,
)
from base.orders.refund_executor import REFUND_AUTO_LIMIT_CENTS, execute_refund
from base.orders.service import (
    collect_verification_sources,
    verify_order,
    verify_product,
)
from base.security.mask import mask_pii
from base.security.validate import collect_sources, validate_numbers
from base.tenants.auth import (
    AuthError,
    SeatError,
    login_service,
    login_user,
    logout,
    resolve_token,
)
from base.knowledge.chunk import chunk_content
from base.knowledge.search import MAX_QUERY_LEN, search as knowledge_search
from base.knowledge.store import (
    IllegalTransition,
    create_document,
    deprecate as kb_deprecate,
    ensure_schema as kb_ensure_schema,
    get_document,
    publish as kb_publish,
    update_version,
)
from base.tenants.db import ScopeError, open_tenant_db
from base.tenants.rbac import authorize
from base.workflow.approval import ApprovalError, approve_refund
from base.workflow.closure import (
    IllegalTransition as ClosureIllegalTransition,  # 别名：knowledge.store 同名异常并存
    ensure_schema as closure_ensure_schema,
    get_after_sales as closure_get_after_sales,
    reopen_after_sales as closure_reopen_after_sales,
)
from base.workflow.labels import (
    LABEL_SOURCES,
    REOPEN_PLACEHOLDER,
    write_label,
)
from base.workflow.shadow import SHADOW_ANSWER_PREFIX, shadow_config

app = FastAPI(title="ServiceAgent 行走骨架（合成演示数据）")

REPO_ROOT = os.getcwd()  # 服务/脚本/测试必须从仓库根启动（design §1）
AUDIT_PATH = os.path.join("logs", "audit.jsonl")
TRACE_PATH = os.path.join("logs", "trace.jsonl")
PLATFORM_PATH = os.path.join("data", "tenants", "platform.db")
DEFAULT_PACK_ID = "retail_aftersales"  # 无 tenant_config 行/空值时的代码默认（契约 §5 最低层）


def _now_ts() -> str:
    """ISO8601 本地时间字符串（与审计/trace 同口径，契约 §3）。

    T11 装配层收拢：取钟唯一入口=base.clock.now()（D2=A 端到端可替换时钟；
    design §10 调用点清单）。
    """
    return clock.now().astimezone().isoformat(timespec="milliseconds")


def _tenant_pack(tenant_id: str):
    """按租户 pack_id 加载场景包（B-S7 specs.md S3，design §3）。

    pack_id 来源：platform.db tenant_config（演示口径=直改库切换）；无行/空值=代码默认。
    加载经 base.packs.loader（schema v1 + E6）；pack_version 公式不变：
    scenario@pack 文件 hash 前 8 位。判定逻辑零改动——本函数只决定"用哪个包"。
    """
    conn = _platform_conn()
    try:
        row = conn.execute(
            "SELECT pack_id FROM tenant_config WHERE tenant_id=?", (tenant_id,)).fetchone()
    finally:
        conn.close()
    pack_id = row[0] if row and row[0] else DEFAULT_PACK_ID
    pack_path = resolve_pack_path(pack_id)
    pack = load_pack(pack_path, expect_platform="service")
    with open(pack_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:8]
    return pack, f"{pack['scenario']}@{digest}"

# 统一错误包络（契约 §2，本切片全端点生效）：code → HTTP
HTTP_STATUS = {
    "E_TENANT_UNKNOWN": 404,
    "E_CROSS_TENANT": 404,
    "E_AUTH": 401,
    "E_FORBIDDEN": 403,
    "E_VALIDATION": 422,
    "E_RATE_LIMIT": 429,
    "E_INTERNAL": 500,
}

# message 不含堆栈/SQL/密钥；席位耗尽 message 注明 seat_limit（specs.md S6/S8）
MESSAGES = {
    "E_TENANT_UNKNOWN": "租户不存在",
    "E_CROSS_TENANT": "租户资源不可达",
    "E_AUTH": "认证失败",
    "E_FORBIDDEN": "权限不足",
    "E_VALIDATION": "入参校验失败",
    "E_RATE_LIMIT": "请求过于频繁",
    "E_INTERNAL": "内部错误",
}


def _request_id(request: Request) -> str:
    return request.state.request_id  # 中间件入口生成（成功与拒绝路径共用）


def finalize_answer(answer: str, sources: set, fallback_answer: str,
                    sources_extra: set = None) -> str:
    """chat 答案统一出口（F-05，B-S5 design §4）：渲染后、返回前调用。

    1) 数值溯源校验：任一数值 token 不可溯源 → 整条答案降级为 pack fallback
       （校验不可旁路，不静默放行；判定/计量/审计语义不变——被替换答案仍按
       原判定计量，诚实矩阵标注"校验失败=答案降级"）。B-S6（design §3）：
       sources=渲染模板常量+DB 字段值+检索片段文本；sources_extra=核验服务返回
       值集合——答案数字唯一来源=检索片段/系统核验，签名加可选参数零改动。
    2) PII 脱敏：中文模式表薄层（S7），命中片段替换 ***。
    """
    check = validate_numbers(answer, sources, sources_extra=sources_extra)
    if not check["ok"]:
        answer = fallback_answer
    masked, _ = mask_pii(answer)
    return masked


def _stand_in_result(status: str, answer: str, intent, mode: str, *,
                     degraded=False, degrade_reason=None) -> dict:
    """非网关段（faq/rag 规则版/核验段）结果形状：与 gateway_reply stand_in 分支
    字段逐字对齐（mode=租户配置档位；answer_source=实际答案来源 rule_stand_in）。"""
    return {"status": status, "answer": answer, "intent": intent,
            "hits": [{"layer": "route", "hit": True, "keyword": None,
                      "intent": intent}],
            "mode": mode, "answer_source": "rule_stand_in", "model": None,
            "degraded": degraded, "degrade_reason": degrade_reason,
            "usage": {"prompt_tokens": None, "completion_tokens": None},
            "cost_cents": None}


def _faq_segment(db, route_result: dict, mode: str):
    """段1 FAQ 直答（design §2）：chunk 内容引用渲染；片段文本入溯源来源。"""
    hit = route_result["retrieval_hits"][0]
    answer = faq_direct_answer(hit, route_result["router_mode"])
    return _stand_in_result("resolved", answer, "faq", mode), (hit["text"],)


def _rag_segment(request_id, tenant_id, config, mode: str, text: str,
                 route_result: dict):
    """段2 RAG 回答（design §2）：mode=model 经模型基于片段生成（禁止新增数字），
    失败降级规则版（degraded 留痕不静默，S5）；片段文本入溯源来源。"""
    hits = route_result["retrieval_hits"]
    gen = None
    if mode == "model":
        system, user = rag_model_prompt(text, hits)
        gen = model_generate(request_id, tenant_id, config, system=system,
                             user_prompt=user, function="router_rag")
    if gen is not None and gen["ok"]:
        result = _stand_in_result("resolved", gen["answer"] + "（合成演示数据）",
                                  "rag", mode)
        result["answer_source"] = "model"
        result["model"] = gen["tier"]
        result["degraded"] = gen["degraded"]
        result["degrade_reason"] = gen["degrade_reason"]
        result["usage"] = gen["usage"]
        result["cost_cents"] = gen["cost_cents"]
        return result, tuple(h["text"] for h in hits)
    # 规则版（rule 模式；或 model 降级——degraded=true 留痕不静默，S5）
    answer = rag_rule_answer(hits[0])
    return (_stand_in_result("resolved", answer, "rag", mode,
                             degraded=gen is not None,
                             degrade_reason=gen["degrade_reason"] if gen else None),
            (hits[0]["text"],))


def _verify_segment(text: str, db, mode: str):
    """段3 订单/商品核验回答（FR-B04 S3：数值唯一来源=核验服务；不存在不编造）。"""
    m = ORDER_ID_RE.search(text)
    if m:
        v = verify_order(db, m.group())
        if v:
            answer = (f"订单 {v['order_id']} 当前状态：{v['status']}，"
                      f"金额 {v['amount_cents'] / 100:.2f} 元"
                      "（合成演示数据，核验服务返回）。")
        else:
            return (_stand_in_result(
                "unresolved",
                "未查到该订单（合成演示数据，核验服务无记录）。已记录，可转人工处理。",
                None, mode), ())
        return _stand_in_result("resolved", answer, None, mode), ()
    v = verify_product(db, PRODUCT_ID_RE.search(text).group())
    if v:
        answer = (f"商品 {v['name']}：价格 {v['price_cents'] / 100:.2f} 元，"
                  f"库存 {v['stock']}（合成演示数据，核验服务返回）。")
        return _stand_in_result("resolved", answer, None, mode), ()
    return (_stand_in_result(
        "unresolved",
        "未查到该商品（合成演示数据，核验服务无记录）。已记录，可转人工处理。",
        None, mode), ())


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


def _chat_refund_wiring(db, request_id, order_id, amount_cents, initiator,
                        answer, now, pack):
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
                            audit_path=AUDIT_PATH, initiator=initiator)
    st = result["status"]
    if st == "executed":
        # 成功=登记完成口径（judge/model 渲染答案保留；模板已去桩句，C04 ④）
        return "resolved", answer, {"order_id": order_id,
                                    "amount_cents": amount_cents,
                                    "status": "executed"}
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


def _error_response(code: str, request_id: str, message: str = None) -> JSONResponse:
    return JSONResponse(
        status_code=HTTP_STATUS[code],
        content={"error": {"code": code,
                           "message": message or MESSAGES[code],
                           "request_id": request_id}},
    )


def _log_denied(request_id: str, tenant_id, error_code: str, reason: str) -> None:
    """1 行 denied 审计（契约 §6 C02：session_id=null；reason 不含堆栈/密钥）。

    B-S3（design §3）：旁并列写 1 行 denied trace（单主 span，detail 同审计形状）——
    与审计同路径规则，保证两侧 request_id 集合相等（C02 对账不变式）。
    """
    log_step(request_id, tenant_id, None, "denied",
             {"error_code": error_code, "reason": reason}, path=AUDIT_PATH)
    detail = {"error_code": error_code, "reason": reason}
    trace = Trace(TRACE_PATH, _now_ts(), request_id, tenant_id, None)
    trace.span("denied", "denied", detail, status="denied")
    trace.flush()


class APIError(Exception):
    """业务拒绝（已写完 denied 行后抛出，由 handler 转统一包络）。"""

    def __init__(self, code: str, request_id: str, message: str = None):
        super().__init__(code)
        self.code, self.request_id, self.message = code, request_id, message


@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    return _error_response(exc.code, exc.request_id, exc.message)


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    # 未分类=E_INTERNAL（S6）；必须带 request_id 可回溯（契约 §2）
    rid = getattr(request.state, "request_id", None) or f"req-{uuid.uuid4().hex[:12]}"
    return _error_response("E_INTERNAL", rid)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = f"req-{uuid.uuid4().hex[:12]}"
    return await call_next(request)


def _platform_conn() -> sqlite3.Connection:
    return sqlite3.connect(PLATFORM_PATH)


def require_auth(action: str):
    """鉴权依赖（design §4）：Bearer→auth_tokens→authorize。

    失败路径：写 1 行 denied → 抛 APIError → 统一包络。返回 principal
    （含 tenant_id/role/actions），端点不得从 body 读租户。
    """
    def dependency(request: Request):
        request_id = _request_id(request)
        header = request.headers.get("authorization") or ""
        token = header[len("Bearer "):] if header.startswith("Bearer ") else ""
        principal = None
        if token:
            conn = _platform_conn()
            try:
                principal = resolve_token(conn, token)
            finally:
                conn.close()
        if principal is None:
            _log_denied(request_id, None, "E_AUTH", "missing_or_invalid_token")
            raise APIError("E_AUTH", request_id)
        if not authorize(principal, action):
            _log_denied(request_id, principal["tenant_id"], "E_FORBIDDEN",
                        f"action_not_allowed:{action}")
            raise APIError("E_FORBIDDEN", request_id)
        return principal
    return dependency


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/auth/login")
async def auth_login(req: Request):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")

    conn = _platform_conn()
    try:
        if body.get("type") == "service":
            client_id = body.get("client_id")
            client_secret = body.get("client_secret")
            if not client_id or not client_secret:
                return _error_response("E_VALIDATION", request_id)
            try:
                principal = login_service(conn, client_id, client_secret)
            except AuthError:
                _log_denied(request_id, None, "E_AUTH", "invalid_credentials")
                return _error_response("E_AUTH", request_id)
            return {"token": principal["token"],
                    "principal_type": "service",
                    "tenant_id": principal["tenant_id"],
                    "actions": principal["actions"],
                    "request_id": request_id}

        username = body.get("username")
        password = body.get("password")
        if not username or not password:
            return _error_response("E_VALIDATION", request_id)
        try:
            principal = login_user(conn, username, password)
        except AuthError:
            # 同 message 不区分"用户不存在"与"密码错误"（S1 存在性不泄漏）
            _log_denied(request_id, None, "E_AUTH", "invalid_credentials")
            return _error_response("E_AUTH", request_id)
        except SeatError:
            tenant = conn.execute("SELECT tenant_id FROM users WHERE username=?",
                                  (username,)).fetchone()
            _log_denied(request_id, tenant[0] if tenant else None,
                        "E_FORBIDDEN", "seat_limit_exceeded")
            return _error_response("E_FORBIDDEN", request_id, "seat_limit_exceeded")
        return {"token": principal["token"],
                "principal_type": "user",
                "tenant_id": principal["tenant_id"],
                "role": principal["role"],
                "request_id": request_id}
    finally:
        conn.close()


@app.post("/api/auth/logout")
def auth_logout(request: Request):
    request_id = _request_id(request)
    header = request.headers.get("authorization") or ""
    token = header[len("Bearer "):] if header.startswith("Bearer ") else ""
    conn = _platform_conn()
    try:
        try:
            logout(conn, token)
        except AuthError:
            _log_denied(request_id, None, "E_AUTH", "missing_or_invalid_token")
            return _error_response("E_AUTH", request_id)
    finally:
        conn.close()
    return {"ok": True}


@app.get("/api/tenant/users")
def tenant_users(principal: dict = Depends(require_auth("admin:users"))):
    """本租户 users 最小查询（RBAC 矩阵证明用；不含 hash，specs.md S3）。"""
    conn = _platform_conn()
    try:
        rows = conn.execute(
            "SELECT id, username, role FROM users WHERE tenant_id=? ORDER BY id",
            (principal["tenant_id"],)).fetchall()
    finally:
        conn.close()
    return {"tenant_id": principal["tenant_id"],
            "users": [{"id": r[0], "username": r[1], "role": r[2]} for r in rows]}


@app.post("/api/chat")
async def chat(req: Request, principal: dict = Depends(require_auth("chat:send"))):
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")
    session_id = body.get("session_id")
    text = body.get("text")
    tenant_id = principal["tenant_id"]  # 租户身份唯一来源=token（design §6）

    # 422 不写审计（C02 口径）
    if not isinstance(text, str) or not text.strip():
        return _error_response("E_VALIDATION", request_id)

    # 网关租户配置（B-S4 design §4；配置优先级照契约 §5，本切片=租户配置层+env key）
    config_conn = _platform_conn()
    try:
        config = load_tenant_config(config_conn, tenant_id)
        # 影子开关（specs/m4-batch specs.md S3/design §3，T05）：缺省 0=既有行为逐字
        shadow_on = shadow_config(config_conn, tenant_id)["mode"] == 1
    finally:
        config_conn.close()

    # 限流计数在判定之前（design §2）；429 不写审计/trace（specs.md S6，与 422 同口径）
    try:
        check_rate_limit(tenant_id, config["rate_limit_rps"])
    except RateLimitError:
        return _error_response("E_RATE_LIMIT", request_id)

    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        # 理论不可达（token 租户必注册）；保留 E_TENANT_UNKNOWN 码位（design §5）
        return _error_response("E_TENANT_UNKNOWN", request_id)

    try:
        if session_id is None:
            session_id = f"sess-{uuid.uuid4().hex[:12]}"
            db.execute("INSERT INTO sessions(id, tenant_id, created_at) VALUES(?,?,?)",
                       (session_id, tenant_id,
                        clock.now().isoformat(timespec="seconds")))
            db.commit()
        else:
            owned = db.execute("SELECT 1 FROM sessions WHERE id=? AND tenant_id=?",
                               (session_id, tenant_id)).fetchone()
            if not owned:
                # 存在性不泄漏：他租户会话与不存在会话同一响应（S4）
                _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                            "cross_tenant_session")
                return _error_response("E_CROSS_TENANT", request_id)

        # 0.5) 租户场景包（B-S7 S3：按 principal 租户 pack_id 加载；判定逻辑零改动）
        try:
            PACK, PACK_VERSION = _tenant_pack(tenant_id)
        except LoadError:
            # pack_id 配置错误=服务端配置问题（非客户端输入）；带 request_id 可回溯
            return _error_response("E_INTERNAL", request_id, "场景包加载失败")

        # 1) received（审计与 trace 并列埋点；trace 形状=契约 §6 C02）
        log_step(request_id, tenant_id, session_id, "received", {"text_len": len(text)},
                 path=AUDIT_PATH)
        trace = Trace(TRACE_PATH, _now_ts(), request_id, tenant_id, session_id)
        trace.span("received", "received", {"text_len": len(text)})

        # 2) 判定+答案生成（B-S6 design §4 新流程）：
        #    安全层（规则，模型零参与）→ 三段式路由（FR-B03）→ 段1/段2/段3 →
        #    finalize_answer（validate+mask，B-S5 机制不变）。
        #    task 段与低置信兜底仍走既有判定链路（gateway_reply，语义零改动）。
        mode = config.get("gateway_mode") or "rule_stand_in"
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
        status, answer, intent = result["status"], result["answer"], result["intent"]
        segment_value = route_result["segment"] if route_result is not None else None

        # D9 退款超限预判（judged 落盘前；specs/m3-supplement design §2"权限上限→
        # 超权限"）：金额>自动上限=权限上限转人工，judged 行即如实记 escalated+
        # escalation_reason=超权限；超限不进执行器（契约 §6：零 refund 事件）。
        # 退款对象=judge 渲染所指首行订单（话术与执行对象一致；首行必存在——judge
        # 渲染 refund 模板已查同一行，理论不可达 None）。
        refund_order = None
        forced_reason = None
        if status == "resolved" and intent == "refund":
            refund_order = db.execute(
                "SELECT id, amount_cents FROM orders ORDER BY id LIMIT 1").fetchone()
            if refund_order[1] > REFUND_AUTO_LIMIT_CENTS:
                status = "escalated"
                forced_reason = "超权限"
                answer = PACK["refund_over_limit_answer"]
                refund_order = None  # 不进执行器（零 refund 事件）

        # judged 审计行（specs/m3-supplement design §2：escalated 增 escalation_reason，
        # 组装点唯一；resolved/unresolved 形状零改动）
        judged_detail = _judged_audit_detail(status, intent, result,
                                             forced_reason=forced_reason)
        log_step(request_id, tenant_id, session_id, "judged", judged_detail,
                 path=AUDIT_PATH)
        # judge 子 spans（判定依据回溯，design §3：由 result["hits"] 逐条映射；
        # route 层附路由元数据——安全层/网关路径形状零改动）
        for h in result["hits"]:
            detail = {"hit": h["hit"], "keyword": h["keyword"], "intent": h["intent"]}
            if h["layer"] == "route":
                detail.update({"segment": segment_value,
                               "router_mode": route_result["router_mode"],
                               "task_signal": route_result["task_signal"],
                               "router_degraded": route_result["degraded"]})
            trace.span("judged", f"judge:{h['layer']}", detail)
        # gateway 子 span（C02 detail 形状；usage/cost 由网关填实或保持 null）
        trace.span("judged", f"gateway:{'model' if result['mode'] == 'model' else 'stand_in'}",
                   {"mode": result["mode"], "model": result.get("model"),
                    "degraded": result.get("degraded", False),
                    "degrade_reason": result.get("degrade_reason"),
                    "usage": result.get("usage") or {"prompt_tokens": None,
                                                     "completion_tokens": None},
                    "cost_cents": result.get("cost_cents")},
                   status="degraded" if result.get("degraded") else "ok")
        trace.set_answer_source(result.get("answer_source", "rule_stand_in"))
        # judged 主 span（detail 镜像审计 judged 行；含 pack_version/segment 判定依据）
        trace.span("judged", "judged",
                   {**judged_detail, "pack_version": PACK_VERSION,
                    "segment": segment_value})

        # D9 执行（judged 落盘后——契约 §6 judged→refund 顺序）：resolved+intent=
        # refund → 执行器 → 话术/状态按结果分支。判定链路（judge/安全层/路由）零
        # 改动——本段只消费判定结果。refund 主 span 与审计 refund 行同形状同序
        # （契约 §6 例外一，verify_traces 投影对账）；幂等无 refund 事件（执行器
        # 零写）；超限已在上方预判拦截，不会进本段。
        refund_detail = None
        if refund_order is not None and not shadow_on:
            # 影子模式跳过执行器（dry-run 只建议不执行=零副作用，specs.md S3
            # 零对外发送口径；判定超限预判仍执行——judged 行忠实反映判定链）
            status, answer, refund_detail = _chat_refund_wiring(
                db, request_id, refund_order[0], refund_order[1],
                initiator=principal.get("principal_id"), answer=answer,
                now=clock.now(), pack=PACK)
            if refund_detail is not None:
                trace.span("refund", "refund", refund_detail)

        # F-05 输出校验+脱敏（渲染后、返回前；design §4 接入点；
        # B-S6：检索片段文本并入溯源来源，答案数字必须来自片段/系统核验）
        answer = finalize_answer(answer,
                                 collect_sources(db, PACK) | set(fragments),
                                 PACK["fallback_answer"],
                                 sources_extra=collect_verification_sources(db))
        if shadow_on:
            # 影子标注（specs.md S3：answer 明示"影子建议（不对外发送）"；前缀无
            # 数字，validate 在 finalize_answer 内已对原答案执行）
            answer = SHADOW_ANSWER_PREFIX + answer

        # 3) metered（仅 resolved 且非影子）/ responded（escalated/unresolved/影子，
        # 不计量——影子期免费=零计量，specs.md S3；responded detail={"status":...}
        # 既有形状零改动，契约 §6 不新增 step）
        if status == "resolved" and not shadow_on:
            record_event(db, request_id, session_id, "resolution",
                         now=clock.now())  # 装配层注入（T11 收拢）
            log_step(request_id, tenant_id, session_id, "metered",
                     {"event_type": "resolution"}, path=AUDIT_PATH)
            trace.span("metered", "metered", {"event_type": "resolution"})
            billable = True
        else:
            log_step(request_id, tenant_id, session_id, "responded",
                     {"status": status}, path=AUDIT_PATH)
            trace.span("responded", "responded", {"status": status})
            billable = False
        trace.flush()  # 成功路径 flush 点：恰 1 行（design §1）

        db.execute("INSERT INTO messages(session_id, role, text, request_id, created_at) "
                   "VALUES(?,?,?,?,?)",
                   (session_id, "user", text, request_id,
                    clock.now().isoformat(timespec="seconds")))
        db.commit()
    finally:
        db.close()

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


# ============ 售后工单端点（B-S8 design §6；chat 判定路径零改动） ============


@app.post("/api/after_sales/{after_sales_id}/reopen")
async def after_sales_reopen(after_sales_id: str, request: Request,
                             principal: dict = Depends(require_auth("chat:send"))):
    """办结后 24h 内重开（FR-B05，specs.md S2，design §6）。

    now 由装配层注入（契约 §3 时钟注入：reducer 纯函数，本端点=注入边界）；
    窗内 → 200 迁移结果+回滚 request 列表（供 recompute 排除对账，误差 0）；
    超窗/非法迁移 → 422（重开超窗走人工通道）；工单不存在/他租户 → 404
    存在性不泄漏（与知识端点同口径）。422/404 不写审计（C02 口径）。
    REF1 T01（specs/refactor1-batch specs.md S1）：body 增可选 reopen_reason
    （回滚语义零改动）→ 迁移成功后 labels 自动写一行(source=reopen,
    label=reopen_reason，缺省=占位「（未提供原因）」——真值不允许蒸发；
    labeler=principal；人工事件回写 synthetic=0）。
    """
    request_id = _request_id(request)
    reopen_reason = None
    try:
        body = await request.json()
        if isinstance(body, dict):
            v = body.get("reopen_reason")
            if isinstance(v, str) and v.strip():
                reopen_reason = v.strip()
    except Exception:
        reopen_reason = None  # 无/非法 body=缺省占位路径（S1）
    db = open_tenant_db(principal["tenant_id"])
    try:
        closure_ensure_schema(db)
        if closure_get_after_sales(db, after_sales_id) is None:
            return _error_response("E_CROSS_TENANT", request_id)  # 存在性不泄漏
        info = closure_reopen_after_sales(db, after_sales_id, clock.now())
        write_label(db, source="reopen",
                    label=reopen_reason or REOPEN_PLACEHOLDER,
                    labeler=principal["principal_id"], now=clock.now(),
                    request_id=request_id, synthetic=0)
    except ClosureIllegalTransition:
        return _error_response("E_VALIDATION", request_id,
                               "非法状态迁移（重开超窗走人工通道）")
    finally:
        db.close()
    return {"after_sales_id": info["after_sales_id"], "state": info["state"],
            "session_id": info["session_id"],
            "rolled_back": info["rolled_back"], "synthetic": True,
            "request_id": request_id}


@app.post("/api/refunds/{request_id}/approve")
async def refund_approve(request_id: str, request: Request,
                         principal: dict = Depends(require_auth("admin:approve"))):
    """退款审批（F-07 审批分离，specs.md S4，design §3/§6）。

    鉴权=admin:approve（仅 admin；svc 白名单不含→403）；自批自签/发起不可证 →
    403 E_FORBIDDEN + denied 审计（自批路径 reason=self_approval_or_unproven）；
    退款不存在/他租户 → 404 存在性不泄漏。422/404 不写审计（C02 口径）。
    REF1 T01（specs/refactor1-batch specs.md S1）：body 增可选 resolution
    （审批语义零改动）→ 审批成功后 labels(source=approve, label=resolution)；
    不带 resolution 零 labels 行；审批被拒不写。
    """
    request_id_of_call = _request_id(request)
    resolution = None
    try:
        body = await request.json()
        if isinstance(body, dict):
            v = body.get("resolution")
            if isinstance(v, str) and v.strip():
                resolution = v.strip()
    except Exception:
        resolution = None
    db = open_tenant_db(principal["tenant_id"])
    try:
        closure_ensure_schema(db)
        exists = db.execute("SELECT 1 FROM refunds WHERE request_id=?",
                            (request_id,)).fetchone()
        if exists is None:
            return _error_response("E_CROSS_TENANT", request_id_of_call)
        result = approve_refund(db, request_id, principal, clock.now())
        if resolution is not None:
            write_label(db, source="approve", label=resolution,
                        labeler=principal["principal_id"], now=clock.now(),
                        request_id=request_id, synthetic=0)
    except ApprovalError as e:
        _log_denied(request_id_of_call, principal["tenant_id"], "E_FORBIDDEN",
                    "self_approval_or_unproven_initiator")
        return _error_response("E_FORBIDDEN", request_id_of_call, str(e))
    finally:
        db.close()
    return {**result, "synthetic": True, "request_id": request_id_of_call}


@app.post("/api/labels")
async def labels_direct(req: Request,
                        principal: dict = Depends(require_auth("labels:write"))):
    """labels 直录端点（REF1 T01，specs/refactor1-batch specs.md S1 第 3 条）。

    RBAC=labels:write（admin+agent；viewer/svc 403+denied 审计由 require_auth
    机制写）；source 四枚举越界/label 空 → 422（不写审计，C02 口径）；
    request_id 可空（case-only 抽检先例）；非空时须属本租户 messages——
    他租户/不存在 → 404 E_CROSS_TENANT 两响应逐字段一致（存在性不泄漏，
    trace 端点同款）+1 行 denied。人工直录 synthetic=0（人工真值，D5 列语义）。
    """
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")
    source = body.get("source")
    label = body.get("label")
    rid = body.get("request_id")
    if source not in LABEL_SOURCES:
        return _error_response("E_VALIDATION", request_id,
                               "source 非法（reopen/approve/escalation_closed/抽检）")
    if not isinstance(label, str) or not label.strip():
        return _error_response("E_VALIDATION", request_id, "label 必备（非空）")
    if rid is not None and not isinstance(rid, str):
        return _error_response("E_VALIDATION", request_id, "request_id 类型非法")
    db = open_tenant_db(principal["tenant_id"])
    try:
        if rid is not None:
            owned = db.execute("SELECT 1 FROM messages WHERE request_id=?",
                               (rid,)).fetchone()
            if not owned:
                # 存在性不泄漏：他租户与不存在同响应（trace 端点同款）
                _log_denied(request_id, principal["tenant_id"], "E_CROSS_TENANT",
                            "cross_tenant_or_missing_request")
                return _error_response("E_CROSS_TENANT", request_id)
        info = write_label(db, source=source, label=label.strip(),
                           labeler=principal["principal_id"], now=clock.now(),
                           request_id=rid, synthetic=0)
    finally:
        db.close()
    return {"ok": True, "label_id": info["id"], "source": source,
            "synthetic": False, "request_id": request_id}


@app.get("/api/trace/{request_id}")
def trace_detail(request_id: str, request: Request,
                 principal: dict = Depends(require_auth("dashboard:view"))):
    """trace 查询端点（B-S3 design §4）：dashboard:view 鉴权、本租户限定。

    logs/trace.jsonl 线性查找该 request_id（Demo 尺度可接受，文件索引不做）；
    属本租户→200 返回该行 JSON（原样，含 spans）；不存在或属他租户→404
    E_CROSS_TENANT，两响应体逐字节一致（存在性不泄漏）+ 1 行 denied 审计/trace。
    """
    tenant_id = principal["tenant_id"]
    row = None
    if os.path.exists(TRACE_PATH):
        with open(TRACE_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    candidate = json.loads(line)
                except ValueError:
                    continue
                if candidate.get("request_id") == request_id:
                    row = candidate
                    break
    if row is None or row.get("tenant_id") != tenant_id:
        rid = _request_id(request)
        _log_denied(rid, tenant_id, "E_CROSS_TENANT", "cross_tenant_or_missing_trace")
        return _error_response("E_CROSS_TENANT", rid)
    return row


# ============ 计费对账单端点（B-S10/M4 design §1；tasks T03 授权） ============

_MONTH_RE = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


@app.get("/api/billing/statement")
def billing_statement(request: Request, month: str = "", tenant_id: str = "",
                      principal: dict = Depends(require_auth("dashboard:view"))):
    """月度对账单（CSV 导出，specs/m4-batch specs.md S1/design §1，tasks T03）。

    dashboard:view 鉴权；租户身份=token（query tenant_id 仅允许显式指名本租户）；
    他租户/不存在租户 → 404 E_CROSS_TENANT 响应体逐字节一致（存在性不泄漏，
    与 trace 端点同口径）+1 行 denied；month 非 YYYY-MM → 422（不写审计）。
    逐条四态（billable/pending_24h/rolled_back/disputed——disputed=disputes 表
    关联，PRD-B §10② 暂不计入结算）+汇总阶梯计价（pricing_tiers 租户级 JSON，
    缺省=合成演示默认单档；demo 只计价不收费）+影子期免费说明行。
    """
    request_id = _request_id(request)
    if tenant_id and tenant_id != principal["tenant_id"]:
        _log_denied(request_id, principal["tenant_id"], "E_CROSS_TENANT",
                    "cross_tenant_statement")
        return _error_response("E_CROSS_TENANT", request_id)
    if not _MONTH_RE.fullmatch(month or ""):
        return _error_response("E_VALIDATION", request_id, "month 必须为 YYYY-MM")
    target = tenant_id or principal["tenant_id"]

    from base.billing.meter import (
        DEFAULT_TIERS,
        ensure_pricing_column,
        ensure_schema as meter_ensure_schema,
        tier_cost_cents,
    )
    from apps.service.recompute import STATEMENT_STATUSES, statement_rows

    db = open_tenant_db(target)
    try:
        meter_ensure_schema(db)  # BE- 列迁移幂等（T01）
        rows = db.execute(
            "SELECT billing_id, request_id, session_id, created_at"
            " FROM billable_events").fetchall()
        closure_ensure_schema(db)  # disputes 表运行期建表（幂等）
        disputes = db.execute(
            "SELECT request_id, reason, created_at FROM disputes").fetchall()
    finally:
        db.close()
    table_rows = [{"billing_id": r[0], "request_id": r[1], "session_id": r[2],
                   "created_at": r[3]} for r in rows]
    # disputed 关联=disputes 表当前状态（关联判定不限月）；段落只列本月争议行
    out = statement_rows(AUDIT_PATH, target, month, clock.now(),
                         table_rows,
                         disputed_request_ids={d[0] for d in disputes})

    counts = {s: 0 for s in STATEMENT_STATUSES}
    for r in out:
        counts[r["status"]] += 1
    conn = _platform_conn()
    try:
        ensure_pricing_column(conn)
        prow = conn.execute(
            "SELECT pricing_tiers FROM tenant_config WHERE tenant_id=?",
            (target,)).fetchone()
    finally:
        conn.close()
    tiers = json.loads(prow[0]) if prow and prow[0] else DEFAULT_TIERS
    total = tier_cost_cents(counts["billable"], tiers)

    buf = _io.StringIO()
    buf.write("# 合成演示数据 · 规则替身（非模型判定）· 只计量不收费 · "
              "月度对账单（自然月）\n")
    buf.write("section=rows\n")
    buf.write("billing_id,session_id,request_id,judged_ts,metered_created_at,"
              "ack_at_24h,status\n")
    writer = _csv.writer(buf, lineterminator="\n")
    for r in out:
        writer.writerow([r["billing_id"] or "", r["session_id"] or "",
                         r["request_id"], r["judged_ts"],
                         r["metered_created_at"], r["ack_at"], r["status"]])
    buf.write("section=summary\n")
    buf.write(f"month,{month}\n")
    buf.write(f"tenant_id,{target}\n")
    for s_name in STATEMENT_STATUSES:
        buf.write(f"{s_name},{counts[s_name]}\n")
    buf.write(f"pricing_tiers,{json.dumps(tiers, ensure_ascii=False)}\n")
    buf.write(f"total_cents,{total}\n")
    buf.write("shadow_note,影子期免费：shadow_mode=1 租户会话零计量不计费"
              "（合成演示数据）\n")
    buf.write("section=disputes\n")
    buf.write("request_id,reason,created_at\n")
    for d in disputes:
        if str(d[2] or "").startswith(month):
            writer.writerow([d[0], d[1], d[2]])
    return Response(content=buf.getvalue(), media_type="text/csv; charset=utf-8")


@app.post("/api/shadow/promote")
async def shadow_promote(req: Request,
                         principal: dict = Depends(require_auth("shadow:promote"))):
    """切正式（specs/m4-batch specs.md S3/design §3，tasks T09；FR-B10）。

    RBAC=shadow:promote（仅 admin；svc 机制级硬拒，rbac.py）；前置=影子报告存在
    且达标（recommendation=promote）且属本租户（报告 tenant_id 行核验）；确认写
    旁路审计 step=shadow_promoted detail={"tenant_id","threshold","report"}
    （契约 §6 加 step 第 8 例，design §3 形状逐字；同 sla_breach 先例
    request_id=None 不计入请求链路、不写 trace）；阈值=tenant_config.
    shadow_threshold（可配）。422/403 口径照契约 §2（422 不写审计；403 恰 1 行
    denied 由 require_auth 写）。
    """
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    report_name = body.get("report") if isinstance(body, dict) else None
    if not isinstance(report_name, str) or not re.fullmatch(
            r"shadow_report_[A-Za-z0-9_.\-]+\.md", report_name):
        return _error_response("E_VALIDATION", request_id,
                               "report 参数非法（须为 exports/ 下影子报告文件名）")
    report_path = os.path.join("exports", report_name)
    if not os.path.exists(report_path):
        return _error_response("E_VALIDATION", request_id,
                               "影子报告不存在（须先生成并达标）")
    tenant_id = principal["tenant_id"]
    with open(report_path, encoding="utf-8") as f:
        text = f.read()
    if f"tenant_id={tenant_id}" not in text:
        return _error_response("E_VALIDATION", request_id, "影子报告不属本租户")
    if "recommendation=promote" not in text:
        return _error_response("E_VALIDATION", request_id,
                               "影子报告未达标（recommendation=hold），不许切正式")
    from base.workflow.shadow import shadow_config
    conn = _platform_conn()
    try:
        threshold = shadow_config(conn, tenant_id)["threshold"]
    finally:
        conn.close()
    log_step(None, tenant_id, None, "shadow_promoted",
             {"tenant_id": tenant_id, "threshold": threshold,
              "report": report_name}, path=AUDIT_PATH)
    return {"ok": True, "tenant_id": tenant_id, "threshold": threshold,
            "report": report_name, "request_id": request_id, "synthetic": True}


# ============ 知识端点（B-S5 design §6；chat 判定路径零改动） ============
# 知识操作不写审计 jsonl 常规行（specs 范围注记）；denied 复用 require_auth 机制。


@app.post("/api/knowledge/documents")
async def kb_create(req: Request,
                    principal: dict = Depends(require_auth("knowledge:manage"))):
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


@app.put("/api/knowledge/documents/{doc_id}")
async def kb_update(doc_id: str, req: Request,
                    principal: dict = Depends(require_auth("knowledge:manage"))):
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


@app.post("/api/knowledge/documents/{doc_id}/publish")
def kb_publish_endpoint(doc_id: str, req: Request,
                        principal: dict = Depends(require_auth("knowledge:manage"))):
    return _kb_transition(doc_id, "publish", req, principal)


@app.post("/api/knowledge/documents/{doc_id}/deprecate")
def kb_deprecate_endpoint(doc_id: str, req: Request,
                          principal: dict = Depends(require_auth("knowledge:manage"))):
    return _kb_transition(doc_id, "deprecate", req, principal)


@app.get("/api/knowledge/documents")
def kb_list(principal: dict = Depends(require_auth("knowledge:search"))):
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


@app.get("/api/knowledge/search")
def kb_search(request: Request, q: str = "",
              principal: dict = Depends(require_auth("knowledge:search"))):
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


@app.post("/api/knowledge/import-csv")
async def kb_import_csv(req: Request,
                        principal: dict = Depends(require_auth("knowledge:manage"))):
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


@app.get("/widget")
def widget():
    return FileResponse(os.path.join("apps", "service", "static", "widget.html"),
                        media_type="text/html")


@app.get("/static/widget.js")
def widget_js():
    return FileResponse(os.path.join("apps", "service", "static", "widget.js"),
                        media_type="application/javascript")


@app.get("/dashboard")
def dashboard(principal: dict = Depends(require_auth("dashboard:view"))):
    # 仅渲染登录租户 1 行 6 计数；HTML 不得出现他租户名称或计数（specs.md design §6）
    conn = _platform_conn()
    try:
        row = conn.execute("SELECT username FROM users WHERE id=?",
                           (principal["principal_id"],)).fetchone()
    finally:
        conn.close()
    username = row[0] if row else principal["principal_id"]
    return HTMLResponse(render_dashboard(principal["tenant_id"], username))


def render_dashboard(tenant_id: str, username: str) -> str:
    """服务端渲染看板（string.Template，不引模板引擎——ADR-007 薄层延续）。

    计数来源：sessions/messages/billable_events 查业务库；三态计数查审计日志
    judged 行；M4 T04 新增块（四指标+原因分布+口径文档）全部由审计重算推导
    （apps.service.recompute.dashboard_metrics，看板数=重算数，specs/m4-batch
    specs.md S2/检查 5 严格化）；口径文档与 /api/dashboard/metrics 同源渲染。
    """
    import json
    from string import Template

    from apps.service.recompute import METRICS_DOC, dashboard_metrics

    status_counts = {"resolved": 0, "escalated": 0, "unresolved": 0}
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("step") == "judged" and row.get("tenant_id") == tenant_id:
                    st = row.get("detail", {}).get("status")
                    if st in status_counts:
                        status_counts[st] += 1

    db = open_tenant_db(tenant_id, readonly=True)  # 看板只读（受控入口）
    try:
        n_sessions = db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        n_messages = db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        n_events = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
    finally:
        db.close()
    sc = status_counts
    m = dashboard_metrics(AUDIT_PATH, tenant_id, n_sessions=n_sessions)
    rate = m["resolution_rate"]
    rate_s = ("n/a（0/0）" if rate["value"] is None
              else f"{rate['value']:.1f}%（{rate['num']}/{rate['den']}）")
    erate = m["escalation_rate"]
    erate_s = ("n/a（0/0）" if erate["value"] is None
               else f"{erate['value']:.1f}%（{erate['num']}/{erate['den']}）")
    rsn = m["reasons"]
    table_rows = (
        f"<tr><td>{tenant_id}</td><td>{n_sessions}</td><td>{n_messages}</td>"
        f"<td>{sc['resolved']}</td><td>{sc['escalated']}</td><td>{sc['unresolved']}</td>"
        f"<td>{n_events}</td>"
        f"<td>{rate_s}</td><td>{erate_s}</td>"
        f"<td>{rsn['拦截词']}</td><td>{rsn['超权限']}</td>"
        f"<td>{rsn['低置信']}</td><td>{rsn['客户主动']}</td></tr>")
    med = m["first_response_median"]
    med_s = "n/a" if med is None else f"{med['median_s']:.1f}s"
    first_response_line = (f"首响时长中位={med_s}（n={med['n'] if med else 0}）"
                           " · 会话量见 sessions 列")
    doc_rows = "".join(
        f"<tr><td>{d['name']}</td><td>{d['definition']}</td>"
        f"<td>{d['denominator']}</td><td>{d['window']}</td>"
        f"<td>{d['source']}</td></tr>" for d in METRICS_DOC)

    tpl_path = os.path.join("apps", "service", "templates", "dashboard.html")
    with open(tpl_path, encoding="utf-8") as f:
        return Template(f.read()).safe_substitute(
            table_rows=table_rows, logged_in=username,
            first_response_line=first_response_line, metrics_doc_rows=doc_rows)


@app.get("/api/dashboard/metrics")
def dashboard_metrics_endpoint(
        principal: dict = Depends(require_auth("dashboard:view"))):
    """指标口径文档端点（FR-B08 验收=口径文档化带分母；specs/m4-batch specs.md S2）。

    与看板页同源（apps.service.recompute.metrics_document 单一出口）；本租户
    指标现值附于 each metric 的 current 字段（跨租户数据零出现——仅本租户重算）。
    """
    from apps.service.recompute import dashboard_metrics, metrics_document
    tenant_id = principal["tenant_id"]
    db = open_tenant_db(tenant_id, readonly=True)
    try:
        n_sessions = db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    finally:
        db.close()
    m = dashboard_metrics(AUDIT_PATH, tenant_id, n_sessions=n_sessions)
    doc = metrics_document()
    current = {
        "resolution_rate": m["resolution_rate"],
        "escalation_rate": m["escalation_rate"],
        "session_volume": m["session_volume"],
        "first_response_median": m["first_response_median"],
        "escalation_reasons": m["reasons"],
        "csat": None,  # demo 无采集机制（D4=A 口径标注）
    }
    metrics = [{**d, "current": current.get(d["key"])} for d in doc["metrics"]]
    return {"tenant_id": tenant_id,
            "synthetic_notice": doc["synthetic_notice"],
            "metrics": metrics}
