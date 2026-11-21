"""auth 域路由（REF1 T05，specs/refactor1-batch design §3 ①）：login/logout/users。

端点原文自 main.py 逐字搬移（S3：行为/审计形状/错误包络/存在性不泄漏逐位不变）；
鉴权依赖/包络/审计经 apps.service.deps 共享（T05 拆分）。
"""
from fastapi import APIRouter, Depends, Request

from apps.service.deps import (
    _error_response,
    _log_denied,
    _platform_conn,
    _request_id,
    require_auth,
)
from base.tenants.auth import AuthError, SeatError, login_service, login_user, logout

router = APIRouter()


@router.post("/api/auth/login")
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
        if not username or not password \
                or not isinstance(username, str) or not isinstance(password, str):
            # SEC1 T09/S10：username/password 类型校验（非串 422——审计 Should 18）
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


@router.get("/api/tenant/users")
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
