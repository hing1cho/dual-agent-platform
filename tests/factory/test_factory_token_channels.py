"""工厂域 token 多通道提取回归（平台网关会改写 Authorization，X-Token 必须可用）。

与 apps/service/deps.py 的 _extract_token 同款语义：应用自有通道优先，
Authorization: Bearer 仅作为本地/标准客户端的兜底。只改“从哪读”，
token 校验与权限语义不变。
"""
from starlette.requests import Request

from apps.factory.deps import _extract_token


def _request(headers=None, query_string=b""):
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/factory/api/knowledge/search",
        "headers": headers or [],
        "query_string": query_string,
        "scheme": "http",
        "server": ("testserver", 80),
    })


def test_x_token_wins_over_gateway_authorization():
    req = _request([
        (b"authorization", b"Bearer sit_gateway_injected"),
        (b"x-token", b"app_token_123"),
    ])
    assert _extract_token(req) == "app_token_123"


def test_query_token_fallback():
    req = _request(
        [(b"authorization", b"Bearer sit_gateway_injected")],
        query_string=b"sharecode=X&token=app_token_456",
    )
    assert _extract_token(req) == "app_token_456"


def test_cookie_fallback():
    req = _request([(b"cookie", b"app_token=app_token_789")])
    assert _extract_token(req) == "app_token_789"


def test_bearer_when_no_own_channel():
    req = _request([(b"authorization", b"Bearer app_token_local")])
    assert _extract_token(req) == "app_token_local"
