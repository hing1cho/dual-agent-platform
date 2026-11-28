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


def _asset(path):
    """读取仓库内静态资产源码（静态扫描断言用，不起服务）。"""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(root, "apps", "service", "static", "console", path),
              encoding="utf-8") as f:
        return f.read()


# ============ B 侧五功能区+控制面页（T02）：静态扫描 ============
# 纪律（specs S5/design §3）：功能区 DOM 容器与操作按钮 data-action 存在；
# 端点字段以 routers 源码为准逐端点抄录（T02 第一步，偏差登记 EXECUTION-NOTES）。

B_ZONE_ACTIONS = {
    "chat": ["send-message", "trace-view"],
    "knowledge": ["kb-create", "kb-update", "kb-publish", "kb-deprecate",
                  "kb-import-csv", "kb-search"],
    "aftersales": ["reopen", "refund-approve", "labels-write"],
    "shadow": ["shadow-promote"],
    "dashboard": ["load-metrics", "load-statement", "trace-view"],
    "controlplane": ["controlplane-load"],
}


def test_b_zone_containers_exist():
    html = _asset("index.html")
    for zone in B_ZONE_ACTIONS:
        assert f'data-zone="{zone}"' in html, zone


def test_b_zone_action_buttons_exist():
    html = _asset("index.html")
    for zone, actions in B_ZONE_ACTIONS.items():
        block = html.split(f'data-zone="{zone}"', 1)[1].split("</section>", 1)[0]
        for act in actions:
            assert f'data-action="{act}"' in block, f"{zone}.{act}"


def test_b_rbac_visibility_guards():
    """可见性 data-need 与矩阵真值语义一致（S4）：签发/审批/切正式/控制面按钮
    必须带对应 data-need（值=rbac.py 动作名）。"""
    html = _asset("index.html")
    assert 'data-need="admin:approve"' in html   # 退款审批仅 admin:approve
    assert 'data-need="shadow:promote"' in html  # 影子 promote
    assert 'data-need="admin:users"' in html     # 控制面页入口
    assert 'data-need="knowledge:manage"' in html  # 知识管理区
    assert 'data-need="labels:write"' in html    # labels 直录


def test_b_app_js_api_endpoints_present():
    """app.js 消费端点与 design §3 B 侧映射逐项在场（纯消费既有端点）。"""
    js = _asset("app.js")
    for ep in ("/api/chat", "/api/knowledge/documents", "/api/knowledge/search",
               "/api/knowledge/import-csv", "/api/after_sales/", "/api/refunds/",
               "/api/labels", "/api/shadow/promote", "/api/dashboard/metrics",
               "/api/billing/statement", "/api/trace/", "/api/tenant/users"):
        assert ep in js, ep


# ============ A 侧（T03/T04）：同构断言 ============

def _a_asset(path):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(root, "apps", "factory", "static", "console", path),
              encoding="utf-8") as f:
        return f.read()


def test_a_console_page_200_with_notice(server):
    st, raw = get(BASE, "/factory/console")
    assert st == 200
    html = raw.decode("utf-8")
    assert NOTICE in html and NOTICE_STANDIN in html


def test_a_console_assets_reachable(server):
    for fname in ("app.js", "style.css"):
        st, raw = get(BASE, f"/factory/console/{fname}")
        assert st == 200, fname
        assert len(raw) > 0


def test_a_console_unknown_404_and_traversal(server):
    st, _ = get(BASE, "/factory/console/no_such_file.js")
    assert st == 404
    for evil in ("/factory/console/..%2F..%2Fmain.py", "/factory/console/%2e%2e/main.py"):
        st, _ = get(BASE, evil)
        assert st == 404, evil


def test_asset_self_references_match_routes():
    """页面内资产引用必须与路由路径一致（手测抓出 A 侧 404 引用缺陷后加防回归断言）：
    src/href 指到的路径必须被 console 路由器真实托管。"""
    b_html = _asset("index.html")
    assert 'href="/console/style.css"' in b_html and 'src="/console/app.js"' in b_html
    a_html = _a_asset("index.html")
    assert 'href="/factory/console/style.css"' in a_html
    assert 'src="/factory/console/app.js"' in a_html
    assert "factory-console-static" not in a_html  # 历史缺陷路径零残留


def test_a_no_cross_side_controlplane_endpoint():
    """A 侧无 tenant/users 端点（铁律 5：控制面仅 B 侧）——A app.js 零该端点引用。"""
    js = _a_asset("app.js")
    assert "/api/tenant/users" not in js


def test_a_console_page_no_service_account_branch():
    """A login 无 service 分支（specs S3）——A index.html 下拉无服务账号。"""
    html = _a_asset("index.html")
    assert "data-service" not in html
    assert "svc_" not in html


# ============ A 侧五功能区（T04）静态扫描 ============

A_ZONE_ACTIONS = {
    "chat": ["send-message", "trace-view", "replenish-open"],
    "knowledge": ["kb-search", "kb-create", "kb-upload", "kb-publish",
                  "kb-deprecate", "kb-import-batch", "replenish-refresh",
                  "retest", "ratecards-load", "ratecard-publish"],
    "cpq": ["inquiry-create", "quick-estimate", "quote-run", "quote-create",
            "quote-detail", "quote-verify", "quote-explain", "quote-issue",
            "quote-outcome"],
    "workorder": ["wo-refresh", "wo-create", "wo-suggest", "wo-confirm-fix",
                  "wo-close", "wo-backfill"],
    "roi": ["roi-load"],
}


def test_a_zone_containers_and_actions():
    html = _a_asset("index.html")
    for zone, actions in A_ZONE_ACTIONS.items():
        assert f'data-zone="{zone}"' in html, zone
        block = html.split(f'data-zone="{zone}"', 1)[1].split("</section>", 1)[0]
        for act in actions:
            assert f'data-action="{act}"' in block, f"{zone}.{act}"


def test_a_rbac_visibility_guards():
    """CPQ 签发仅 quote:approve；team/quote-run 与询盘/创建区 quote:write；
    admin 不持两者=只读（S4 真值 2026-11-28）。"""
    html = _a_asset("index.html")
    assert 'data-need="quote:approve"' in html
    assert 'data-need="quote:write"' in html
    assert 'data-need="knowledge:manage"' in html
    assert 'data-need="workorder:manage"' in html


def test_a_app_js_api_endpoints_present():
    js = _a_asset("app.js")
    for ep in ("/factory/api/chat", "/factory/api/knowledge/documents",
               "/factory/api/knowledge/search", "/factory/api/knowledge/import-batch",
               "/factory/api/replenish", "/factory/api/rate-cards",
               "/factory/api/inquiries", "/factory/api/quotes",
               "/factory/api/team/quote-run", "/factory/api/workorders",
               "/factory/api/roi", "/factory/api/trace/"):
        assert ep in js, ep


# ============ 动线页（T04，S8）============

def _tour_asset(path):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(root, "apps", "service", "static", "tour", path),
              encoding="utf-8") as f:
        return f.read()


def test_tour_page_200_with_notice(server):
    st, raw = get(BASE, "/tour")
    assert st == 200
    html = raw.decode("utf-8")
    assert NOTICE in html and NOTICE_STANDIN in html


def test_tour_assets_reachable(server):
    st, raw = get(BASE, "/tour/tour.js")
    assert st == 200 and len(raw) > 0


def test_tour_honest_scenes():
    """诚实纪律（S8）：UI 可演幕实链+非 UI 幕口播；幕 3 明确标注 FR-B11/12/13 未做。"""
    js = _tour_asset("tour.js")
    for marker in ("FR-B11/12/13", "口播", "深链"):
        assert marker in js, marker


def test_tour_path_traversal_404(server):
    st, _ = get(BASE, "/tour/..%2F..%2Fmain.py")
    assert st == 404
