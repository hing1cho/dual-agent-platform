"""访客聊天端点（2026-12-03 访客试用批）：免登录只读体验入口。

设计原则（与 chat.py 的差异全部是「收窄」，主流程段函数逐字复用零复制）：
  1. 固定虚拟身份：tenant_id=retail_demo_1（合成演示租户）、
     principal_id=guest-public——服务端内部构造，token 永不下发；
  2. 强制 gateway_mode=rule_stand_in：无模型调用、无决策位（_apply_decision
     不触发）、无工具编排（rule 模式无 tool_plan）、无多轮窗口——动态面收窄；
  3. 退款零写路径：intent=refund 判定如实落 judged（resolved），但执行段整体
     跳过，guard_reason="public_guest_readonly" 走既有 responded 不计量口径
     （executed=false 留痕），答案改写为只读话术——不冒充"已登记退款"；
  4. 双层限流前置（public_limit.py）：per-IP 滑窗 + 全站日配额，超限 429
     + 友好话术；429 不写审计（与既有 429/422 口径一致）；
  5. 输入长度上限 200 字符（超出 422 E_VALIDATION）；
  6. 单轮会话：session_id 每请求新建（不收外部 session_id——guest-public
     共享身份下，可回传的 session_id 会成为跨访客历史读取通道）。

审计/trace/计量形状与登录用户完全一致（synthetic=true 全覆盖）；长期记忆
抽取不接线（访客输入不进 facts 写面）。租户参数在端点签名上不存在——
租户身份来自服务端常量，请求体无法注入。
"""
import os
import re

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

from apps.service.deps import _error_response, _request_id
from apps.service.public_limit import (
    PublicLimitExceeded, check_and_record, ip_from_request)
from apps.service.routers.chat import (
    _build_chat_response, _emit_judged, _emit_received, _judge,
    _load_gateway_config, _load_pack_or_err, _meter_or_respond,
    _parse_chat_body, _refund_over_limit_precheck, _resolve_session)
from apps.service.routers.chat_segments import finalize_answer
from apps.service.refund_guard import refund_guard
from base import clock
from base.orders.service import collect_verification_sources
from base.security.validate import collect_sources
from base.tenants.db import open_tenant_db

router = APIRouter()

GUEST_TENANT = "retail_demo_1"
GUEST_PRINCIPAL = "guest-public"
GUEST_ROLE = "guest"
MAX_TEXT_LEN = 200
GUARD_REASON = "public_guest_readonly"

MSG_IP_LIMIT = ("本小时体验次数已达上限（10 次/小时），请稍后再来～")
MSG_GLOBAL_LIMIT = ("今日全站体验额度已用完（200 次/天），欢迎明天再来～ "
                    "项目交流：github.com/hing1cho/dual-agent-platform")
MSG_LEN = "输入太长啦，请控制在 200 字以内。"
MSG_REFUND_READONLY = ("演示环境为只读体验，退款操作不在此执行。真实系统里该请求"
                       "会进入退款守卫与执行链路（自动退款有额度上限、demo 记账口径），"
                       "并全程留审计可复核。")

# 静态托管（console.py 同款：白名单文件名+固定根拼接，路径穿越防护）
_FNAME_RE = re.compile(r"^[a-z0-9_.-]+$")
_MEDIA_TYPES = {".html": "text/html", ".js": "application/javascript",
                ".css": "text/css", ".svg": "image/svg+xml",
                ".png": "image/png", ".ico": "image/x-icon"}
_STATIC_ROOT = os.path.join("apps", "service", "static", "public")


def _serve_public(fname: str):
    # E_NOT_FOUND 不在 deps.HTTP_STATUS 映射表（未注册码位）——404 按 console.py
    # 先例手写 JSONResponse，不走 _error_response（KeyError→500）。
    def _404():
        return JSONResponse({"error": {"code": "E_NOT_FOUND", "message": "not found",
                                       "request_id": ""}}, status_code=404)
    if not _FNAME_RE.match(fname or "") or ".." in (fname or ""):
        return _404()
    path = os.path.join(_STATIC_ROOT, fname)
    if not os.path.isfile(path):
        return _404()
    ext = os.path.splitext(fname)[1]
    return FileResponse(path, media_type=_MEDIA_TYPES.get(ext,
                        "application/octet-stream"))


@router.get("/public")
def public_index():
    return _serve_public("index.html")


@router.get("/public/{fname}")
def public_asset(fname: str):
    return _serve_public(fname)


@router.post("/api/public/chat")
async def public_chat(req: Request):
    """访客聊天编排层：限流→解析→配置/租户限流→会话→包→received→判定→
    预判→judged→守卫复核（零写）→finalize→计量→落库→响应。段函数与
    chat() 共享，差异仅=身份固定/模式强制/退款零写/单轮会话。"""
    request_id = _request_id(req)
    ip = ip_from_request(req.client.host if req.client else "",
                         req.headers.get("x-forwarded-for"))
    # 双层限流（429 不写审计/trace——specs.md S6 与 422 同口径）
    try:
        check_and_record(ip)
    except PublicLimitExceeded as exc:
        msg = MSG_GLOBAL_LIMIT if exc.scope == "global" else MSG_IP_LIMIT
        return JSONResponse(status_code=429, content={
            "error": {"code": "E_RATE_LIMIT", "request_id": request_id,
                      "message": msg}})

    session_id, text, err = await _parse_chat_body(req, request_id)
    if err is not None:
        return err
    if len(text) > MAX_TEXT_LEN:
        return _error_response("E_VALIDATION", request_id, MSG_LEN)

    tenant_id = GUEST_TENANT
    principal = {"tenant_id": tenant_id, "principal_id": GUEST_PRINCIPAL,
                 "role": GUEST_ROLE}
    config, shadow_on = _load_gateway_config(tenant_id)
    config = {**config, "gateway_mode": "rule_stand_in"}  # 强制规则模式
    # 租户 RPS 限流照跑（第二道；_check_rate_limit_or_err 未从 chat 导入，
    # 此处内联同口径实现——语义逐字一致：429 不写审计）
    from base.gateway.gateway import RateLimitError, check_rate_limit
    try:
        check_rate_limit(tenant_id, config["rate_limit_rps"])
    except RateLimitError:
        return _error_response("E_RATE_LIMIT", request_id)

    db = open_tenant_db(tenant_id)
    try:
        session_id, err = _resolve_session(db, None, tenant_id,
                                           GUEST_PRINCIPAL, request_id)
        if err is not None:
            return err
        (PACK, PACK_VERSION), err = _load_pack_or_err(tenant_id, request_id)
        if err is not None:
            return err
        trace = _emit_received(request_id, tenant_id, session_id, text)
        mode = "rule_stand_in"  # 强制——window 恒 None，判定只看当前 text
        result, route_result, fragments = _judge(
            request_id, tenant_id, config, mode, text, PACK, db, trace,
            window=None)
        status, answer, intent = (result["status"], result["answer"],
                                  result["intent"])
        status, answer, refund_order, forced_reason, guard_reason = \
            _refund_over_limit_precheck(db, status, intent, answer, PACK, text)
        segment_value = _emit_judged(trace, request_id, tenant_id, session_id,
                                     status, intent, result, forced_reason,
                                     PACK_VERSION, route_result)
        # 访客零写路径：退款意图→守卫复核后强制不执行（refunds/orders 零新写）。
        # 判定结果已如实落 judged；响应答案改写为只读话术，不冒充"已登记退款"。
        if status == "resolved" and intent == "refund":
            guard = refund_guard(text, PACK)
            if not guard["ok"]:
                guard_reason = guard["reason"]
            if guard_reason is None:
                guard_reason = GUARD_REASON  # 演示环境只读
            refund_order = None
            answer = MSG_REFUND_READONLY
        # 工具编排不接线（rule 模式无 _decision）；长期记忆不接线（无写面）。
        answer = finalize_answer(
            answer, collect_sources(db, PACK) | set(fragments),
            PACK["fallback_answer"],
            sources_extra=collect_verification_sources(db))
        billable = _meter_or_respond(db, trace, request_id, tenant_id,
                                     session_id, status, shadow_on,
                                     guard_reason=guard_reason)
        trace.flush()
        # 对话落库（messages 形状与 chat 一致；session 每请求新建）
        now = clock.now().isoformat(timespec="seconds")
        db.execute("INSERT INTO messages(session_id, role, text, request_id, "
                   "created_at) VALUES(?,?,?,?,?)",
                   (session_id, "user", text, request_id, now))
        db.execute("INSERT INTO messages(session_id, role, text, request_id, "
                   "created_at) VALUES(?,?,?,?,?)",
                   (session_id, "assistant", answer, request_id, now))
        db.commit()
    finally:
        db.close()
    return _build_chat_response(request_id, session_id, status, answer,
                                result, route_result, segment_value,
                                billable, shadow_on)
