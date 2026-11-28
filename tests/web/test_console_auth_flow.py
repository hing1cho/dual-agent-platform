"""FE1 登录/鉴权流+矩阵一致性测试（specs/frontend-fe1 specs.md S3/S4/S9⑤，T05）。

- API 层登录流（TestClient 禁用，tests.helpers subprocess uvicorn 先例）：
  user 登录响应无 actions（仅 role）→前端按 role 查内置矩阵副本渲染；
  service 登录响应带 actions[]；
  401（坏 token）→包络 E_AUTH。
- **前端 role→矩阵表副本与 base/tenants/rbac.py ROLE_MATRIX 一致性断言**（S9⑤，
  逐 role 逐 action 集合全等——双侧 app.js 各自断言）。
"""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from base.tenants.rbac import ROLE_MATRIX  # noqa: E402  矩阵唯一真值
from tests.helpers import (  # noqa: E402
    BASE, get, jbody, login, post, reset_state, start_server, stop_server,
)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _js_matrix(rel):
    """从 app.js 源码提取 ROLE_MATRIX 副本（role→action 集合）。"""
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        js = f.read()
    block = re.search(r"var ROLE_MATRIX = \{(.*?)\n\};", js, re.S).group(1)
    matrix = {}
    for m in re.finditer(r"(\w+):\s*\[(.*?)\]", block, re.S):
        actions = set(re.findall(r'"([^"]+)"', m.group(2)))
        matrix[m.group(1)] = actions
    return matrix


def test_b_js_matrix_matches_rbac():
    assert _js_matrix("apps/service/static/console/app.js") == {
        r: set(v) for r, v in ROLE_MATRIX.items()}


def test_a_js_matrix_matches_rbac():
    assert _js_matrix("apps/factory/static/console/app.js") == {
        r: set(v) for r, v in ROLE_MATRIX.items()}


@pytest.fixture(scope="module")
def server():
    reset_state()
    proc = start_server()
    yield proc
    stop_server(proc)


def test_b_login_flow_user_has_no_actions(server):
    """user 登录响应无 actions 字段（仅 role）——S3 关键形状（2026-11-28 字段级核对）。"""
    st, raw = post(BASE, "/api/auth/login",
                   body={"username": "admin_1", "password": "Admin-Demo-2026"})
    assert st == 200
    d = jbody(raw)
    assert d["principal_type"] == "user"
    assert d["role"] == "admin"
    assert "actions" not in d


def test_b_login_flow_service_has_actions(server):
    st, raw = post(BASE, "/api/auth/login",
                   body={"type": "service", "client_id": "svc_after_sales_1",
                         "client_secret": "Svc-Demo-2026"})
    assert st == 200
    d = jbody(raw)
    assert d["principal_type"] == "service"
    assert "chat:send" in d["actions"]
    # 机制级硬拒三动作不在白名单口径（svc 结构性禁——rbac.py）
    assert "admin:approve" not in d["actions"]
    assert "shadow:promote" not in d["actions"]


def test_a_login_flow_factory(server):
    st, raw = post(BASE, "/factory/api/auth/login",
                   body={"username": "knowledge_engineer_1",
                         "password": "KE-Demo-2026"})
    assert st == 200
    d = jbody(raw)
    assert d["role"] == "knowledge_engineer"
    assert "actions" not in d  # A login 无 service 分支且 user 无 actions


def test_bad_token_401_envelope(server):
    st, raw = get(BASE, "/api/dashboard/metrics", token="bad-token")
    assert st == 401
    d = jbody(raw)
    assert d["error"]["code"] == "E_AUTH"


def test_403_in_page_not_clear_session(server):
    """403 清登录态=禁止（S3）——API 层验证 403 带包络 E_FORBIDDEN+request_id。"""
    token = login(BASE, "viewer_1", "Viewer-Demo-2026")
    st, raw = post(BASE, "/api/labels", token=token,
                   body={"source": "reopen", "label": "x"})
    assert st == 403
    d = jbody(raw)
    assert d["error"]["code"] == "E_FORBIDDEN"
    assert d["error"]["request_id"]
