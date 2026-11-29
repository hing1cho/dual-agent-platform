"""FE1-OPT O4：双侧 app.js 公共基座逐字一致（防同构复制无声漂移）。

零共享运行时是铁律 5 + 零构建拍板结果；本测试只做逐字对拍，不抽公共模块。
对拍块清单显式登记，豁免块不得 tacit 扩大（design.md §3）。
"""
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = {
    "service": os.path.join(REPO, "apps/service/static/console/app.js"),
    "factory": os.path.join(REPO, "apps/factory/static/console/app.js"),
}

# 逐字对拍块（O4 清单，design §3）；新增须显式登记并留痕
PARITY_BLOCKS = ("ROLE_MATRIX", "hasAction", "api", "errText", "showMsg",
                 "showLogin", "clearSession", "enterApp", "applyVisibility", "route")

# 允许差异块（账号表/登录路径/ZONES/功能区渲染/头部注释）——仅作显式登记，不参与对拍
EXEMPT_BLOCKS = ("DEMO_ACCOUNTS", "doLogin", "doLogout", "ZONES", "REPO_HEADER", "ZONE_RENDER")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _extract_block(js, name):
    """提取 var NAME = {...} 或 function NAME(...) {...} 的完整块（含字符串感知的大括号配平）。"""
    m = re.search(r"(?:var\s+" + re.escape(name) + r"\s*=\s*\{|function\s+" + re.escape(name) + r"\s*\()", js)
    if not m:
        raise AssertionError(f"未找到块 {name}")
    pos = js.find("{", m.start())
    assert pos >= 0, f"块 {name} 无函数体/对象体"
    depth = 0
    i = pos
    quote = None
    while i < len(js):
        ch = js[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in ('"', "'", "`"):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return js[m.start():i + 1]
        i += 1
    raise AssertionError(f"块 {name} 大括号未配平")


def test_parity_block_list_explicit():
    """清单须逐块可提取（防空转：某块被改名后测试静默跳过）。"""
    for side, path in APP.items():
        js = _read(path)
        for name in PARITY_BLOCKS:
            block = _extract_block(js, name)
            assert len(block) > 20, f"{side}.{name}: 块过短，疑似提取错误"


def test_common_blocks_identical():
    """O4 核心：10 个公共块双侧逐字相等。"""
    blobs = {side: _read(path) for side, path in APP.items()}
    diffs = []
    for name in PARITY_BLOCKS:
        a = _extract_block(blobs["service"], name)
        b = _extract_block(blobs["factory"], name)
        if a != b:
            diffs.append(name)
    assert not diffs, f"公共块漂移（双侧不逐字相等）: {diffs}"


def test_pure_binding_block_identical():
    """T03 新增的 FE1_PURE 绑定块也必须双侧逐字一致。"""
    blobs = {side: _read(path) for side, path in APP.items()}
    pat = re.compile(r"var esc = window\.FE1_PURE\.esc;.*?var statusClass = window\.FE1_PURE\.statusClass;", re.S)
    a = pat.search(blobs["service"])
    b = pat.search(blobs["factory"])
    assert a and b, "FE1_PURE 绑定块缺失"
    assert a.group(0) == b.group(0), "FE1_PURE 绑定块双侧不一致"
