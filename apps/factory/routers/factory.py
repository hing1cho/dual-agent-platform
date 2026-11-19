"""factory 域路由（A M1，specs/a-m1-skeleton specs.md S1）：health/widget/auth。

鉴权/包络/审计经 apps.factory.deps 共享（同 B 侧 routers/deps 分层）；login/logout
复用 base.tenants 全套（F-01 白嫖，S1 逐字）；失败路径写 1 行 denied 审计+trace
（C02 形状）。widget=内联 HTML（合成标注齐全，铁律 1 界面全覆盖；A M1 骨架期
不入 check_labels TARGETS 清单——检查零改动，标注校验由 tests/factory pytest
承载，EXECUTION-NOTES D-T01-2 登记）。chat-lite=T03 接入，trace 查询=T04 接入。
"""
import os

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from apps.factory.deps import (
    _error_response,
    _log_denied,
    _platform_conn,
    _request_id,
    require_auth,
)
from base.tenants.auth import AuthError, SeatError, login_user, logout

router = APIRouter()

# widget 页（合成演示数据标注+非模型判定标注，铁律 1；骨架期最小可演示页）
_WIDGET_HTML = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>FactoryAgent 机加工知识助手（合成演示数据）</title>
</head>
<body>
<h1>FactoryAgent 机加工知识助手</h1>
<p>合成演示数据 · 规则替身（非模型判定）· 骨架期零计量</p>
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
