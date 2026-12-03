"""FactoryAgent 服务层共享依赖（A M1，specs/a-m1-skeleton design §1）。

单服务双域：本模块只承载 apps/factory 子应用的装配层机制（错误包络/鉴权依赖/
审计 denied/工厂包加载），零业务逻辑；业务路由在 routers/factory.py。
底座消费=合法方向（design §1）：base.audit（log_step/Trace）、base.tenants
（resolve_token/authorize/login 族）、base.clock；**零宿主产品域 import**
（环禁令，specs 关键边界——判定/包络在 factory 侧独立实现，同构性由测试证明）。

错误包络/审计形状与 B 侧同构（契约 §2/§6 逐字）：八码 HTTP 映射、denied 审计
1 行+denied trace 单主 span；404(E_TENANT_UNKNOWN)/422(E_VALIDATION) 不写审计。
"""
import os
import sqlite3
import uuid

from fastapi import Depends, Request
from fastapi.responses import JSONResponse

from base import clock
from base.audit.log import log_step
from base.audit.trace import Trace
from base.packs.loader import LoadError, load_pack, resolve_pack_path
from base.tenants.auth import resolve_token
from base.tenants.rbac import authorize

REPO_ROOT = os.getcwd()  # 服务/脚本/测试必须从仓库根启动（同 B 侧约定）
AUDIT_PATH = os.path.join("logs", "audit.jsonl")
TRACE_PATH = os.path.join("logs", "trace.jsonl")
from base.tenants.paths import platform_path as _platform_path

PLATFORM_PATH = str(_platform_path())
FACTORY_REGISTRY_PATH = os.path.join("apps", "factory", "packs", "registry.json")


def _now_ts() -> str:
    """ISO8601 本地时间字符串（与审计/trace 同口径，契约 §3）；取钟唯一入口=base.clock.now()。"""
    return clock.now().astimezone().isoformat(timespec="milliseconds")


def _request_id(request: Request) -> str:
    # 中间件入口生成（父 app 中间件已覆盖 /factory/*；独立直调时兜底自生成）
    return getattr(request.state, "request_id", None) or f"req-{uuid.uuid4().hex[:12]}"


# 统一错误包络（契约 §2 八码，与 B 侧同构独立实现——tests/factory 契约断言同源校验）
HTTP_STATUS = {
    "E_TENANT_UNKNOWN": 404,
    "E_CROSS_TENANT": 404,
    "E_AUTH": 401,
    "E_FORBIDDEN": 403,
    "E_VALIDATION": 422,
    "E_RATE_LIMIT": 429,
    "E_INTERNAL": 500,
}

MESSAGES = {
    "E_TENANT_UNKNOWN": "租户不存在",
    "E_CROSS_TENANT": "租户资源不可达",
    "E_AUTH": "认证失败",
    "E_FORBIDDEN": "权限不足",
    "E_VALIDATION": "入参校验失败",
    "E_RATE_LIMIT": "请求过于频繁",
    "E_INTERNAL": "内部错误",
}


def _error_response(code: str, request_id: str, message: str = None) -> JSONResponse:
    return JSONResponse(
        status_code=HTTP_STATUS[code],
        content={"error": {"code": code,
                           "message": message or MESSAGES[code],
                           "request_id": request_id}},
    )


def _log_denied(request_id: str, tenant_id, error_code: str, reason: str) -> None:
    """1 行 denied 审计（契约 §6 C02：session_id=null；reason 不含堆栈/密钥）
    +旁并列 1 行 denied trace（单主 span，detail 同审计形状，B 侧同款规则）。"""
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


def _platform_conn() -> sqlite3.Connection:
    return sqlite3.connect(PLATFORM_PATH)


def _extract_token(request: Request) -> str:
    """Bearer token 提取（多通道兼容，与 apps/service/deps.py 同款）——
    主通道=Authorization: Bearer（本地/标准客户端原语义）；fallback=X-Token /
    query.token / cookie.app_token（平台沙箱网关可能改写或剥离 Authorization）。
    应用自有通道优先，避免网关注入的 sit_... 凭证遮蔽应用 token。
    仅改变“从哪读”，token 校验/权限/审计语义不变。
    """
    for candidate in (request.headers.get("x-token"),
                      request.query_params.get("token"),
                      request.cookies.get("app_token")):
        if candidate:
            return candidate
    header = request.headers.get("authorization") or ""
    if header.startswith("Bearer ") and header[len("Bearer "):]:
        return header[len("Bearer "):]
    return ""


def _resolve_principal(request: Request) -> dict:
    """token→principal（require_auth 与域守卫共享解析；失败路径同 require_auth
    语义：invalid/missing token → denied 1 行 → 401 E_AUTH）。"""
    request_id = _request_id(request)
    token = _extract_token(request)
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
    return principal


def require_auth(action: str):
    """鉴权依赖（与 B 侧同构独立实现）：Bearer→auth_tokens→authorize。

    失败路径：写 1 行 denied → 抛 APIError → 统一包络。返回 principal
    （含 tenant_id/role/actions），端点不得从 body 读租户。
    """
    def dependency(request: Request, principal: dict = Depends(_resolve_principal)):
        request_id = _request_id(request)
        if not authorize(principal, action):
            _log_denied(request_id, principal["tenant_id"], "E_FORBIDDEN",
                        f"action_not_allowed:{action}")
            raise APIError("E_FORBIDDEN", request_id)
        return principal
    return dependency


def require_platform(platform: str):
    """域归属守卫（SEC1 T06/S7；D-A1 chat 前置守卫语义推广）：principal 租户
    pack 平台与端点域不符 → 404 E_CROSS_TENANT+denied 1 行（存在性不泄漏）——
    同租户跨产品不可达（铁律 5 邻域：A 端点只服务 factory 平台租户）。挂载点=
    knowledge/trace 端点（chat 域守卫=既有 _factory_pack 前置逐字）。"""

    def dependency(request: Request, principal: dict = Depends(_resolve_principal)):
        request_id = _request_id(request)
        tenant_id = principal["tenant_id"]
        try:
            _factory_pack(tenant_id)  # expect_platform="factory"（LoadError=错域）
        except LoadError:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                        "cross_platform_domain")
            raise APIError("E_CROSS_TENANT", request_id)
        return principal
    return dependency


def _factory_pack(tenant_id: str):
    """按租户 pack_id 从工厂注册表加载场景包（S4/design §4；底座消费=合法方向）。

    pack_id 来源=platform.db tenant_config；解析走 apps/factory/packs/registry.json
    （工厂自持注册表，base/packs/registry.json=B 侧零改动——pack 与数据按产品隔离，
    solutions/0001）；加载经 base.packs.loader（schema v1+E6，expect_platform="factory"）。
    pack_version 公式与 B 同构：scenario@pack 文件 hash 前 8 位。
    """
    conn = _platform_conn()
    try:
        row = conn.execute(
            "SELECT pack_id FROM tenant_config WHERE tenant_id=?", (tenant_id,)).fetchone()
    finally:
        conn.close()
    pack_path = resolve_pack_path(row[0] if row and row[0] else "machining_query",
                                  registry_path=FACTORY_REGISTRY_PATH)
    pack = load_pack(pack_path, expect_platform="factory")
    import hashlib
    with open(pack_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:8]
    return pack, f"{pack['scenario']}@{digest}"
