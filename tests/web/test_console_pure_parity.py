"""FE1-OPT O3：pure.js 双侧逐字一致 + app.js 不再重复定义 + node --test 桥接。"""
import hashlib
import os
import re
import subprocess

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PURE_REL = ["apps/service/static/console/pure.js", "apps/factory/static/console/pure.js"]
APP_REL = ["apps/service/static/console/app.js", "apps/factory/static/console/app.js"]
PURE_FUNCS = ("esc", "fmtCents", "parseStatementCsv", "roiMetricValue", "statusClass")


def _read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
        return fh.read()


def test_pure_sides_identical():
    blobs = [_read(rel) for rel in PURE_REL]
    digests = [hashlib.sha256(b.encode()).hexdigest() for b in blobs]
    assert digests[0] == digests[1], f"pure.js 双侧 sha256 不一致: {digests}"


def test_app_no_duplicate_pure_definitions():
    """app.js 不得再定义同名纯函数（统一从 FE1_PURE 取值）。"""
    for rel in APP_REL:
        js = _read(rel)
        for fn in PURE_FUNCS:
            assert not re.search(r"^function\s+" + fn + r"\s*\(", js, re.M), \
                f"{rel}: 仍重复定义 function {fn}"


def test_app_uses_fe1_pure():
    for rel in APP_REL:
        js = _read(rel)
        assert "FE1_PURE" in js, f"{rel}: 未从 window.FE1_PURE 取值"


def test_index_loads_pure_before_app():
    for side, prefix in (("service", "/console"), ("factory", "/factory/console")):
        html = _read(f"apps/{side}/static/console/index.html")
        pure_idx = html.find(f'{prefix}/pure.js')
        app_idx = html.find(f'{prefix}/app.js')
        assert pure_idx >= 0, f"{side}: index.html 未引用 pure.js"
        assert app_idx >= 0, f"{side}: index.html 未引用 app.js"
        assert pure_idx < app_idx, f"{side}: pure.js 必须在 app.js 之前加载"


def test_node_pure_suite_green():
    proc = subprocess.run(
        ["node", "--test", "tests/web/pure.test.js"],
        cwd=REPO, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, f"node --test 失败:\n{proc.stdout}\n{proc.stderr}"
    assert "# pass 5" in proc.stdout or "pass 5" in proc.stdout, \
        f"纯函数族未全绿（期望 5 pass）:\n{proc.stdout}"
