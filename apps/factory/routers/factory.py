"""factory 域路由（A M1，specs/a-m1-skeleton specs.md S1/S4）：health/widget/auth/
chat-lite。

鉴权/包络/审计经 apps.factory.deps 共享（同 B 侧 routers/deps 分层）；login/logout
复用 base.tenants 全套（F-01 白嫖，S1 逐字）；失败路径写 1 行 denied 审计+trace
（C02 形状）。widget=内联 HTML（合成标注齐全，铁律 1 界面全覆盖；A M1 骨架期
不入 check_labels TARGETS 清单——检查零改动，标注校验由 tests/factory pytest
承载，EXECUTION-NOTES D-T01-2 登记）。trace 查询=T04 接入。

chat-lite（T03，S1/D-A1/D-A2/D-A3）：规则替身四级判定（apps.factory.judge_lite，
pack 驱动）→config 回答；**包加载前置=域归属守卫**（D-A1：错平台租户在写入任何
数据前拒载→404 E_CROSS_TENANT+denied）；会话解析存在性不泄漏；**A chat 计量接线
（A M4-1 T08，D-A2 零计量裁定解除=方案 B 双事件，CHANGE-PLAN-A4-CPQ-v1 ②
2026-11-20 用户拍板）**：resolved（pack 命中/RAG 答出）→metered(resolution)
（record_event+审计行，B 同款形状；主 span 收尾 metered）——escalated/unresolved
恒 responded 恒无 metered（F-08 判定联动逐位不变）；报价签发→metered(quote_issued)
（routers/cpq.py，方案 B 第二事件）。
"""
import os
import re
import sys
import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from apps.factory.deps import (
    AUDIT_PATH,
    TRACE_PATH,
    _error_response,
    _extract_token,
    _factory_pack,
    _log_denied,
    _now_ts,
    _platform_conn,
    _request_id,
    require_auth,
    require_platform,
)
from apps.factory.judge_lite import judge as lite_judge
from apps.factory.rag import rag_answer  # A M3 T04：RAG 答案段（fallback 态后）
from apps.factory.rag_model import rewrite_from_citations  # opt-in 真模型改写
from apps.factory.replenish import open_ticket  # A M3 T04：拒答建单（S3 幂等）
from base import clock
from base.audit.log import log_step
from base.audit.trace import Trace
from base.billing.meter import record_event
from base.dialogue.router import escalation_reason
from base.gateway.gateway import load_tenant_config
from base.packs.loader import LoadError
from base.tenants.auth import AuthError, SeatError, login_user, logout
from base.tenants.db import (
    ScopeError, ensure_session_principal_column, open_tenant_db)

router = APIRouter()

# GA60 引用回路修复（CHANGE-PLAN-GA60-CITATION-v1）：带具体零件号（TK-nnnn-nnnn）
# 的工艺卡查询属"查某张具体卡"——pack 的通用关键词（工艺/工序/参数）会先命中
# process_query 返回固定模板，导致 RAG 段（仅在 unresolved 进入）被跳过、citations
# 恒空。此处让"零件号查询"在安全层未命中时也进 RAG，返回真实引用；安全层
# （escalation/block=escalated）恒不进、泛化问题仍走 pack，逐字保持既有语义。
_PART_NO_RE = re.compile(r"TK-\d{4}-\d{4}")


def _needs_rag_citations(status: str, text: str) -> bool:
    """是否进入 RAG 段：原 unresolved 语义 + 带零件号的 resolved 定向回路。"""
    return status == "unresolved" or (
        status == "resolved" and _PART_NO_RE.search(text) is not None)


# widget 页（合成演示数据标注+非模型判定标注，铁律 1；骨架期最小可演示页）
_WIDGET_HTML = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>FactoryAgent 机加工知识助手（合成演示数据）</title>
</head>
<body>
<h1>FactoryAgent 机加工知识助手</h1>
<p>合成演示数据 · 规则替身（非模型判定）· 计量接线（A M4-1：chat 办结与报价签发计费，方案 B 双事件）</p>
<p>本页为 A M1 行走骨架演示入口：机加工图纸/工艺/成本查询经
<code>POST /factory/api/chat</code>（规则替身判定，非模型判定）。</p>
<ul>
  <li>图纸查询：发送「图纸」类问题</li>
  <li>工艺查询：发送「工艺」类问题</li>
  <li>成本口径：发送「成本」类问题</li>
  <li>转人工：命中人工专属词即转人工（铁律四级顺序）</li>
</ul>
<p>登录：<code>POST /factory/api/auth/login</code>（factory_demo 租户用户）。</p>
</body>
</html>
"""


@router.get("/api/health")
def health():
    return {"ok": True}


@router.get("/api/widget")
def widget():
    return HTMLResponse(_WIDGET_HTML)


@router.post("/api/auth/login")
async def auth_login(req: Request):
    """登录（与 B 侧 auth 域同构独立实现；用户主数据=platform.db 共享身份库）。"""
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")

    username = body.get("username")
    password = body.get("password")
    if not username or not password:
        return _error_response("E_VALIDATION", request_id)
    conn = _platform_conn()
    try:
        try:
            principal = login_user(conn, username, password)
        except AuthError:
            # 同 message 不区分"用户不存在"与"密码错误"（存在性不泄漏，B 侧同款）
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


@router.post("/api/auth/logout")
def auth_logout(request: Request):
    request_id = _request_id(request)
    token = _extract_token(request)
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


# ============ chat-lite（T03，S1/S4；零计量裁定 D-A2） ============


def _judged_detail(status: str, intent, result: dict):
    """judged 审计行/主 span detail 组装（契约 §6 judged 条件字段：escalated 增
    escalation_reason；映射复用底座 base.dialogue.router.escalation_reason——hits
    形状同构使其可直用；无法归类=「客户主动」缺省+warn 日志，不许空值；
    resolved/unresolved 不携带）。"""
    detail = {"status": status, "intent": intent}
    if status != "escalated":
        return detail
    reason = escalation_reason(result)
    if reason is None:
        reason = "客户主动"
        print("warn: escalation_reason 无法归类（escalated 判定无可映射信号），"
              "按口径缺省=客户主动", file=sys.stderr)
    detail["escalation_reason"] = reason
    return detail


@router.post("/api/chat")
async def chat(req: Request, principal: dict = Depends(require_auth("chat:send"))):
    """chat-lite 编排层：解析→包加载前置（域归属守卫）→会话→received→判定→
    judged 落盘→responded（零计量）→落库→响应。"""
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    if not isinstance(body, dict):
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON 对象")
    session_id = body.get("session_id")
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return _error_response("E_VALIDATION", request_id)
    tenant_id = principal["tenant_id"]  # 租户身份唯一来源=token
    # 包加载前置=域归属守卫（D-A1）：错平台租户在写入任何数据前拒载（E6 经底座
    # 加载器），按 S3 映射 404 E_CROSS_TENANT+denied（存在性不泄漏）
    try:
        pack, pack_version = _factory_pack(tenant_id)
    except LoadError:
        _log_denied(request_id, tenant_id, "E_CROSS_TENANT", "cross_platform_domain")
        return _error_response("E_CROSS_TENANT", request_id)
    try:
        db = open_tenant_db(tenant_id)
    except ScopeError:
        return _error_response("E_TENANT_UNKNOWN", request_id)
    try:
        # 短期记忆隔离：会话绑定 principal_id（跨租户/跨用户/不存在同响应）
        ensure_session_principal_column(db)
        principal_id = principal.get("principal_id")
        if not principal_id:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT", "missing_principal")
            return _error_response("E_CROSS_TENANT", request_id)
        if session_id is None:
            session_id = f"sess-{uuid.uuid4().hex[:12]}"
            db.execute(
                "INSERT INTO sessions(id, tenant_id, principal_id, created_at)"
                " VALUES(?,?,?,?)",
                (session_id, tenant_id, principal_id,
                 clock.now().isoformat(timespec="seconds")))
            db.commit()
        else:
            owned = db.execute(
                "SELECT principal_id FROM sessions WHERE id=? AND tenant_id=?",
                (session_id, tenant_id)).fetchone()
            if owned is None or owned[0] != principal_id:
                # 存在性不泄漏：他租户/他用户/不存在会话同一响应（S3）
                _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                            "cross_tenant_session")
                return _error_response("E_CROSS_TENANT", request_id)
        # received（审计+trace 并列埋点）
        log_step(request_id, tenant_id, session_id, "received",
                 {"text_len": len(text)}, path=AUDIT_PATH)
        trace = Trace(TRACE_PATH, _now_ts(), request_id, tenant_id, session_id)
        trace.span("received", "received", {"text_len": len(text)})
        # 判定（规则替身，pack 驱动四级；模型零参与——铁律 9 非模型判定）
        result = lite_judge(text, pack)
        status, answer, intent = (result["status"], result["answer"],
                                  result["intent"])
        # judged 落盘（审计+judge 子 spans+judged 主 span；判定依据回溯同 B 形状）
        judged_detail = _judged_detail(status, intent, result)
        log_step(request_id, tenant_id, session_id, "judged", judged_detail,
                 path=AUDIT_PATH)
        for h in result["hits"]:
            trace.span("judged", f"judge:{h['layer']}",
                       {"hit": h["hit"], "keyword": h["keyword"],
                        "intent": h["intent"]})
        trace.span("judged", "judged", {**judged_detail,
                                        "pack_version": pack_version})
        # RAG 答案段（A M3 T04，specs/a-m3-qa-eval S1/S4/design §1）：仅 fallback
        # 态（judge unresolved）进本段——judge_lite 判定语义零改动（非新判定层）；
        # escalated/block/intent 命中路径不进（审计 3 行逐位不变）。答出=status
        # 提升 resolved+citations 答案；拒答=话术复用+建工单（S3 幂等）。
        rag = None
        ticket = None
        runtime_mode = "rule_stand_in"
        model_meta = None
        if _needs_rag_citations(status, text):
            try:
                rag = rag_answer(db, text, tenant_id, clock.now(), pack)
            except ValueError:
                # S10（SEC1 T08）：FTS 语法字符查询 → 422 包络（三处同修之一；
                # received/judged 已落盘=如实，后续段不写；422 本身不写审计）
                return _error_response("E_VALIDATION", request_id)
            retrieved_detail = {"k": rag["k"], "refused": rag["refused"]}
            trace.span("retrieved", "retrieve:fts", retrieved_detail)  # 子 span
            log_step(request_id, tenant_id, session_id, "retrieved",
                     retrieved_detail, path=AUDIT_PATH)
            trace.span("retrieved", "retrieved", retrieved_detail)  # 主 span
            config_conn = _platform_conn()
            try:
                runtime_mode = (load_tenant_config(config_conn, tenant_id)
                                .get("gateway_mode") or "rule_stand_in")
            finally:
                config_conn.close()
            if rag["refused"]:
                ticket = open_ticket(db, tenant_id, text, request_id,
                                     clock.now())  # S3：拒答即建单（幂等复用）
            else:
                status, answer = "resolved", rag["answer"]  # 答出提升+引用答案
                if runtime_mode == "model":
                    config_conn = _platform_conn()
                    try:
                        config = load_tenant_config(config_conn, tenant_id)
                    finally:
                        config_conn.close()
                    model_meta = rewrite_from_citations(
                        db, rag, text, tenant_id, request_id, config, pack)
                    if model_meta:
                        answer = model_meta["answer"]
                        trace.span("judged", "gateway:model",
                                   {"mode": "model", "model": model_meta["model"],
                                    "degraded": model_meta["degraded"],
                                    "degrade_reason": model_meta["degrade_reason"],
                                    "usage": model_meta["usage"] or {},
                                    "cost_cents": model_meta["cost_cents"]})
        # 计量段（A M4-1 T08，S9/design §6；B _meter_or_respond 同构独立实现）：
        # resolved（pack 命中/RAG 答出）→metered(resolution)（record_event+审计行
        # +主 span 收尾，B 同款形状；D-A2 解除=变更单②）；escalated/unresolved→
        # responded（恒无 metered，F-08 判定联动逐位不变）。S4：RAG 路径 responded
        # detail 增 refused+citations/ticket_id——pack 路径 detail 零改动。
        responded_detail = {"status": status}
        body_extra = {}
        if rag is not None:
            responded_detail["refused"] = rag["refused"]
            if rag["refused"]:
                responded_detail["ticket_id"] = ticket["id"]
                body_extra = {"refused": True, "ticket_id": ticket["id"],
                              "citations": []}
            else:
                responded_detail["citations"] = rag["citations"]
                body_extra = {"refused": False, "citations": rag["citations"]}
        billable = False
        if status == "resolved":
            record_event(db, request_id, session_id, "resolution",
                         now=clock.now())
            log_step(request_id, tenant_id, session_id, "metered",
                     {"event_type": "resolution"}, path=AUDIT_PATH)
            trace.span("metered", "metered", {"event_type": "resolution"})
            billable = True
        else:
            log_step(request_id, tenant_id, session_id, "responded",
                     responded_detail, path=AUDIT_PATH)
            trace.span("responded", "responded", responded_detail)
        trace.flush()  # 成功路径 flush 点：恰 1 行
        db.execute("INSERT INTO messages(session_id, role, text, request_id, created_at) "
                   "VALUES(?,?,?,?,?)",
                   (session_id, "user", text, request_id,
                    clock.now().isoformat(timespec="seconds")))
        db.commit()
    finally:
        db.close()
    body = {"request_id": request_id,
            "session_id": session_id,
            "status": status,
            "answer": answer,
            "mode": runtime_mode,
            "billable": billable,
            "synthetic": True}
    body.update(body_extra)  # RAG 路径才携带 refused/citations/ticket_id（S4）
    if runtime_mode == "model" and rag is not None:
        # 仅 model 轨增诊断字段；rule 轨响应形状逐字保持（既有测试守恒）。
        body["answer_source"] = "model" if model_meta else "rule_stand_in"
        body["model"] = model_meta["model"] if model_meta else None
        body["degraded"] = bool(model_meta is None or model_meta.get("degraded"))
    return body


# ============ trace 查询（T04，S1 审计/trace 白嫖接线） ============


@router.get("/api/trace/{request_id}")
def trace_detail(request_id: str, request: Request,
                 principal: dict = Depends(require_auth("dashboard:view")),
                 _pg: None = Depends(require_platform("factory"))):
    """trace 查询端点（B 侧 routers/observability.py 同构独立实现）：dashboard:view
    鉴权、本租户限定；logs/trace.jsonl 线性查找（Demo 尺度）；属本租户→200 返回该行
    JSON 原样；不存在或属他租户→404 E_CROSS_TENANT 两响应体逐字节一致（存在性不
    泄漏）+1 行 denied 审计/trace。"""
    import json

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
