"""FE1 断网口径/外链/静态扫描测试族（specs/frontend-fe1 specs.md S2/S9，T05）。

- 全前端资产零 http(s) 外链（字体=系统字体栈、零 CDN、零外链图片）——断网环境
  全功能可用（S2）；
- token 只存 JS 内存：禁 localStorage.setItem("token"…)/localStorage.token 赋值
  （tour.js 勾选进度=纯 UI 进度豁免，S9）；
- 标注条动态切换逻辑在场（S2：answer_source/mode 驱动，不前端硬编）。
纯静态扫描（不起服务）；API 调用一律经 tests.helpers（本文件零出站调用点字面量）。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSETS = [
    os.path.join("apps", "service", "static", "console", "index.html"),
    os.path.join("apps", "service", "static", "console", "app.js"),
    os.path.join("apps", "service", "static", "console", "style.css"),
    os.path.join("apps", "service", "static", "tour", "index.html"),
    os.path.join("apps", "service", "static", "tour", "tour.js"),
    os.path.join("apps", "factory", "static", "console", "index.html"),
    os.path.join("apps", "factory", "static", "console", "app.js"),
    os.path.join("apps", "factory", "static", "console", "style.css"),
]


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def test_no_external_refs():
    """零 http:// / https:// 外链（S2；data: URI 亦不允许——防绕过编码外链口径）。"""
    for rel in ASSETS:
        text = _read(rel)
        assert "http://" not in text, rel
        assert "https://" not in text, rel
        assert "data:" not in text, rel


def test_no_token_in_localstorage():
    """token 只存 JS 内存（widget 先例；S9④）。tour.js 进度豁免=纯 UI 进度非凭据。"""
    for rel in ASSETS:
        text = _read(rel)
        if rel.endswith("tour.js"):
            continue  # 勾选进度豁免（S9 明示）
        # setItem("token…") / localStorage.token= / localStorage["token"]
        assert not re.search(r'setItem\s*\(\s*["\']token', text), rel
        assert not re.search(r'localStorage\s*\.\s*token\s*=', text), rel
        assert not re.search(r'localStorage\s*\[\s*["\']token', text), rel


def test_notice_dynamic_switch_present():
    """标注条动态切换在场（S2）：mode 驱动切换「真模型判定」↔「规则替身（非模型判定）」。"""
    for rel in ("apps/service/static/console/app.js",
                "apps/factory/static/console/app.js"):
        js = _read(rel)
        assert "notice-mode" in js, rel
        assert "真模型判定" in js and "规则替身（非模型判定）" in js, rel
        # 依据端点返回 mode 驱动（不前端硬编：切换表达式读响应字段）
        assert re.search(r'\w+\.mode\s*===\s*"model"', js), rel


def test_notice_static_text_in_pages():
    for rel in ("apps/service/static/console/index.html",
                "apps/factory/static/console/index.html",
                "apps/service/static/tour/index.html"):
        html = _read(rel)
        assert "合成演示数据 · 规则替身（非模型判定）· 只计量不收费" in html, rel


def test_no_new_dependencies_frontend():
    """零构建零 CDN：无 <script src 外部>/无 @import url(http。"""
    for rel in ASSETS:
        if not rel.endswith("index.html"):
            continue
        html = _read(rel)
        for m in re.findall(r'<script[^>]*src="([^"]+)"', html):
            assert m.startswith("/"), (rel, m)  # 本地绝对路径托管（同源）
