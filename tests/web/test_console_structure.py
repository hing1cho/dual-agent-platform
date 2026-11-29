"""FE1-OPT O1/O2：控制台结构断言（可见性单源 + 完整性覆盖）。

纪律：读静态资产文本，不启动浏览器（FE1 tests/web 既有风格）；双侧同构各自断言。
O1=route() 不得有 zneed 硬编码表，改从导航 data-need 读取；
O2=导航项 data-need 全覆盖、ZONES↔data-nav 全等、data-zone/data-action 关键集合只增不减。
"""
import os
import re

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIDES = {
    "service": ("apps/service/static/console/app.js", "apps/service/static/console/index.html"),
    "factory": ("apps/factory/static/console/app.js", "apps/factory/static/console/index.html"),
}


def _read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
        return fh.read()


def test_no_hardcoded_zneed():
    """O1：双侧 route() 无 zneed 硬编码，改为从导航 data-need 构建映射。"""
    for side, (js_rel, _html_rel) in SIDES.items():
        js = _read(js_rel)
        assert "var zneed" not in js, f"{side}: zneed 硬编码表未消除"
        assert re.search(r'querySelectorAll\("#main-nav a\[data-nav\]\[data-need\]"\)', js), \
            f"{side}: route() 未从导航 data-need 读取"


def test_nav_data_need_full_coverage():
    """O2：所有 #main-nav a 均带 data-need。"""
    for side, (_js_rel, html_rel) in SIDES.items():
        html = _read(html_rel)
        nav = html.split('<nav id="main-nav">', 1)[1].split("</nav>", 1)[0]
        anchors = re.findall(r"<a\b[^>]*>", nav)
        assert anchors, f"{side}: 未找到导航锚点"
        for a in anchors:
            assert re.search(r'\bdata-need="[^"]+"', a), f"{side}: 导航项缺 data-need → {a}"


def test_zones_match_nav():
    """O2：ZONES 集合与导航 data-nav 集合全等。"""
    for side, (js_rel, html_rel) in SIDES.items():
        js = _read(js_rel)
        html = _read(html_rel)
        m = re.search(r"var ZONES\s*=\s*\[([^\]]*)\]", js)
        assert m, f"{side}: 未找到 ZONES 数组"
        zones = set(re.findall(r'"([a-z]+)"', m.group(1)))
        nav = html.split('<nav id="main-nav">', 1)[1].split("</nav>", 1)[0]
        navs = set(re.findall(r'data-nav="([a-z]+)"', nav))
        assert zones == navs, f"{side}: ZONES({sorted(zones)}) != data-nav({sorted(navs)})"


# 基期关键集合（来自 FE1 手测清单，只增不减；新增须显式更新本表并留痕）
BASELINE_ACTIONS = {
    "service": {
        "chat": {"send-message"},
        "knowledge": {"kb-refresh", "kb-create", "kb-update", "kb-publish",
                      "kb-deprecate", "kb-search", "kb-import-csv"},
        "aftersales": {"reopen", "refund-approve", "labels-write"},
        "shadow": {"shadow-promote"},
        "dashboard": {"load-metrics", "load-statement"},
    },
    "factory": {
        "chat": {"send-message", "replenish-open", "replenish-refresh", "retest"},
        "knowledge": {"kb-create", "kb-publish", "kb-import-batch", "kb-upload",
                      "ratecards-load", "ratecard-publish", "replenish-refresh", "retest"},
        "cpq": {"inquiry-create", "quick-estimate", "quote-create", "quote-run",
                "quote-issue", "quote-verify", "quote-detail", "quote-explain", "quote-outcome"},
        "workorder": {"wo-suggest", "wo-confirm-fix", "wo-close", "wo-backfill",
                      "wo-create", "wo-refresh"},
        "roi": {"roi-load"},
    },
}


@pytest.mark.parametrize("side", sorted(SIDES))
def test_zone_and_action_baseline(side):
    """O2：data-zone 容器齐全 + data-action 关键集合只增不减。"""
    _js_rel, html_rel = SIDES[side]
    html = _read(html_rel)
    for zone, acts in BASELINE_ACTIONS[side].items():
        m = re.search(r'data-zone="' + zone + r'"[^>]*>(.*?)</section>', html, re.S)
        assert m, f"{side}: 缺 data-zone={zone} 容器"
        found = set(re.findall(r'data-action="([a-z0-9-]+)"', m.group(1)))
        missing = acts - found
        assert not missing, f"{side}.{zone}: 缺关键 data-action {sorted(missing)}"
