"""FE1-OPT O6：错误提示常驻（403/429 request_id 不因 8 秒超时消失）。

静态断言：showMsg 的 auto-hide setTimeout 仅在非 error 分支执行；双侧同构（O4 parity）。
"""
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = {
    "service": os.path.join(REPO, "apps/service/static/console/app.js"),
    "factory": os.path.join(REPO, "apps/factory/static/console/app.js"),
}


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_error_msg_not_auto_hidden():
    for side, path in APP.items():
        js = _read(path)
        m = re.search(r"function showMsg\(text, cls\) \{(.*?)\n\}", js, re.S)
        assert m, f"{side}: showMsg 块未找到"
        body = m.group(1)
        guard = re.search(r'if\s*\(cls\s*!==\s*"error"\)\s*\{[^}]*showMsg\._t\s*=\s*setTimeout', body)
        assert guard, f"{side}: showMsg 未把自动隐藏包在非 error 分支"
        # 移除 guard 块后不应残留任何 setTimeout（杜绝块外无条件自动隐藏）
        outside = re.sub(r'if\s*\(cls\s*!==\s*"error"\)\s*\{[^}]*\}', '', body)
        assert "setTimeout" not in outside, \
            f"{side}: guard 块外仍有 setTimeout 自动隐藏"
