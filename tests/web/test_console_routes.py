"""FE1 控制台路由测试（specs/frontend-fe1 specs.md S1/S2，TDD 先写先红）。

B 侧 /console（T01）与 A 侧 /factory/console（T03）双侧静态托管：
- 页面 200+强制标注条文本恒在（铁律 1，dashboard 先例文案）；
- 静态资产可达（app.js/style.css）；未知文件 404；路径穿越 404（单层白名单
  `[a-z0-9_.-]`+固定根目录拼接，design §1）；
- 接线后既有域零回归冒烟（/api/health）。

API 调用一律经 tests.helpers（check_network 白名单承载，本文件零出站调用点字面量）。
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, get, reset_state, start_server, stop_server,
)

NOTICE = "合成演示数据"
NOTICE_STANDIN = "规则替身（非模型判定）"


@pytest.fixture(scope="module")
def server():
    reset_state()
    proc = start_server()
    yield proc
    stop_server(proc)


# ============ B 侧（T01） ============

def test_b_console_page_200_with_notice(server):
    st, raw = get(BASE, "/console")
    assert st == 200
    html = raw.decode("utf-8")
    assert NOTICE in html and NOTICE_STANDIN in html  # 标注条恒在（S2）


def test_b_console_assets_reachable(server):
    for fname, marker in (("app.js", b""), ("style.css", b"")):
        st, raw = get(BASE, f"/console/{fname}")
        assert st == 200, fname
        assert len(raw) > 0


def test_b_console_unknown_file_404(server):
    st, _ = get(BASE, "/console/no_such_file.js")
    assert st == 404


def test_b_console_path_traversal_404(server):
    for evil in ("/console/..%2F..%2Fmain.py", "/console/%2e%2e%2fmain.py",
                 "/console/sub/../../apps/service/main.py", "/console/....py"):
        st, _ = get(BASE, evil)
        assert st == 404, evil


def test_b_health_zero_regression(server):
    st, raw = get(BASE, "/api/health")
    assert st == 200
    assert b"ok" in raw
