"""服务层共享依赖（REF1 T05，specs/refactor1-batch design §3，tasks T05 授权）。

main.py 六步拆分的共享底座：常量/统一错误包络/鉴权依赖/审计 denied/trace 旁路/
平台连接/租户包加载。本模块只承载"被多个路由域消费的装配层机制"，零业务逻辑
（design §6：控制流为确定性代码）；行为逐字迁移（S3：端点行为/审计形状/trace
投影/错误包络/存在性不泄漏逐位不变——本文件代码=main.py 原文搬移零 diff）。
routers/* 与 main.py 统一从本模块取用（禁 routers↔main 互 import——拆分顺序
design §3）；uvicorn 装配点仍为 apps.service.main:app。
"""
import hashlib
import os
import sqlite3

from fastapi import Depends, Request
from fastapi.responses import JSONResponse

from base.packs.loader import LoadError

from base import clock
from base.audit.log import log_step
from base.audit.trace import Trace
from base.packs.loader import load_pack, resolve_pack_path
from base.tenants.auth import resolve_token
from base.tenants.rbac import authorize

REPO_ROOT = os.getcwd()  # 服务/脚本/测试必须从仓库根启动（design §1）
AUDIT_PATH = os.path.join("logs", "audit.jsonl")
TRACE_PATH = os.path.join("logs", "trace.jsonl")
from base.tenants.paths import platform_path as _platform_path

PLATFORM_PATH = str(_platform_path())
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


def _platform_conn() -> sqlite3.Connection:
    return sqlite3.connect(PLATFORM_PATH)


def _extract_token(request: Request) -> str:
    """Bearer token 提取（多通道兼容）——主通道=Authorization: Bearer（契约 §4
    原语义，本地/标准客户端不变）；fallback 通道=X-Token / query.token /
    cookie.app_token（平台沙箱网关可能改写或剥离 Authorization 头）。

    优先级：应用自有通道（X-Token → query → cookie）优先，Authorization 最后。
    原因：发布平台网关会注入自己的 `sit_...` Authorization 头覆盖客户端值，
    若 Authorization 优先会导致应用 token 永远被网关凭证遮蔽（线上 401）。
    本地/标准客户端不发送自有通道时，仍走 Authorization: Bearer 原语义。
    仅改变"从哪读"，token 校验/权限/审计语义不变。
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
    """鉴权依赖（design §4）：Bearer→auth_tokens→authorize。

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
    """域归属守卫（SEC1 T06/S7；D-A1 语义推广）：principal 租户 pack 平台与
    端点域不符 → 404 E_CROSS_TENANT+denied 1 行（存在性不泄漏）——同租户跨
    产品不可达（铁律 5 邻域：B 端点只服务 service 平台租户）。挂载点=knowledge/
    trace 四类端点（chat 域守卫=既有 _load_pack_or_err 语义零改动）。"""

    def dependency(request: Request, principal: dict = Depends(_resolve_principal)):
        request_id = _request_id(request)
        tenant_id = principal["tenant_id"]
        try:
            _tenant_pack(tenant_id)  # expect_platform="service"（LoadError=错域）
        except LoadError:
            _log_denied(request_id, tenant_id, "E_CROSS_TENANT",
                        "cross_platform_domain")
            raise APIError("E_CROSS_TENANT", request_id)
        return principal
    return dependency
