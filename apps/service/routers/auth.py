"""auth 域路由（REF1 T05，specs/refactor1-batch design §3 ①）：login/logout/users。

端点原文自 main.py 逐字搬移（S3：行为/审计形状/错误包络/存在性不泄漏逐位不变）；
鉴权依赖/包络/审计经 apps.service.deps 共享（T05 拆分）。
"""
import os

from fastapi import APIRouter, Depends, Request

from apps.service.deps import (
    _error_response,
    _extract_token,
    _log_denied,
    _platform_conn,
    _request_id,
    require_auth,
)
from base.tenants.auth import AuthError, SeatError, login_service, login_user, logout
from base.tenants.paths import platform_path as _platform_path

router = APIRouter()


@router.get("/api/_diag")
def diag(request: Request):
    """部署诊断（仅 ?debug=1 开启；不泄露 token 原文）——回显各通道头是否到达、
    库文件 token 行数与进程 cwd，用于定位"登录成功但随后 401"的根因层级。"""
    if request.query_params.get("debug") != "1":
        return _error_response("E_NOT_FOUND", _request_id(request))
    from base.tenants.auth import resolve_token as _resolve

    probe_token = _extract_token(request)
    conn = _platform_conn()
    try:
        n_tokens = conn.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()[0]
        n_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        probe_hit = _resolve(conn, probe_token) is not None if probe_token else None
        first_tokens = [r[0][:4] for r in conn.execute(
            "SELECT token FROM auth_tokens ORDER BY rowid DESC LIMIT 5").fetchall()]
        # 模型链路只读诊断：只回显存在性/模式，绝不回显 key 值。
        key_file_exists = any(os.path.exists(p) for p in (
            "data/tenants/deepseek_key.cred", "data/tenants/deepseek_key.txt",
            "data/tenants/model_api_key.env"))
        try:
            import litellm  # noqa: F401
            litellm_ok = True
        except Exception:
            litellm_ok = False
        cols = {r[1] for r in conn.execute("PRAGMA table_info(tenant_config)")}
        model_cols = "fast_model" in cols and "quality_model" in cols
        tenant_modes = dict(conn.execute(
            "SELECT tenant_id, gateway_mode FROM tenant_config").fetchall())
        # 真实探测默认关闭：该调用会计费，仅 ?probe_model=1 显式开启。
        # 捕获异常类型/文本（不含 key 值），用于定位 E_UPSTREAM_MODEL。
        if request.query_params.get("probe_model") == "1":
            try:
                from base.gateway.gateway import _model_call, _MODEL_NAME
                _tok = _MODEL_NAME.set("deepseek-flash")
                try:
                    _answer, _usage, _cost = _model_call(
                        "fast", "https://api.deepseek.com/v1", "只回复 OK", "diag",
                        "diag-model-probe", api_key=os.environ.get("MODEL_API_KEY") or "",
                        function="diag")
                finally:
                    _MODEL_NAME.reset(_tok)
                model_probe = {"ok": True, "answer": (_answer or "")[:40],
                               "usage": _usage}
            except Exception as exc:
                model_probe = {"ok": False,
                               "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        else:
            model_probe = {"skipped": "需显式 ?probe_model=1（该探测会产生模型调用费用）"}
    finally:
        conn.close()
    return {
        "cwd": os.getcwd(),
        "db_path": str(_platform_path()),
        "db_exists": _platform_path().exists(),
        "auth_tokens_rows": n_tokens,
        "users_rows": n_users,
        "token_prefixes_in_db": first_tokens,
        "probe_token_len": len(probe_token),
        "probe_token_prefix": probe_token[:4],
        "probe_hit_in_db": probe_hit,
        "header_authorization": bool(request.headers.get("authorization")),
        "header_x_token": bool(request.headers.get("x-token")),
        "query_token": bool(request.query_params.get("token")),
        "cookie_app_token": bool(request.cookies.get("app_token")),
        "model_key_file_exists": key_file_exists,
        "model_key_env_present": bool(os.environ.get("MODEL_API_KEY")),
        "litellm_importable": litellm_ok,
        "tenant_config_has_model_cols": model_cols,
        "tenant_gateway_modes": tenant_modes,
        "model_probe": model_probe,
    }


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
