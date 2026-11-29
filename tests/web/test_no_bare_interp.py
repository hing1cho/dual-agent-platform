"""FE1-OPT O5：innerHTML 拼接裸插值守卫 + status class 白名单。

纪律：静态扫描两侧 app.js；白名单例外逐条登记（纯数字索引、字面量 HTML）。
反向红：注入一处裸插值 → 本测试 FAIL → 还原。
"""
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = {
    "service": os.path.join(REPO, "apps/service/static/console/app.js"),
    "factory": os.path.join(REPO, "apps/factory/static/console/app.js"),
}
# 允许的裸插值白名单（逐条登记，tacit 扩大=Important）
ALLOWED_BARE = (
    ("service", "html += \"<tr><td>\" + (i + 1) +"),  # 纯数字索引
    ("factory", "html += \"<tr><td>\" + (i + 1) +"),
)


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_csv_row_number_escaped():
    """r.row 必须经 esc() 输出。"""
    js = _read(APP["service"])
    assert re.search(r'"<tr><td>" \+ esc\(r\.row\)', js), "r.row 未走 esc()"


def test_status_uses_whitelist_class():
    """status 徽标 class 由 statusClass() 白名单产出，禁止 esc(status) 拼进 class。"""
    for side, path in APP.items():
        js = _read(path)
        assert re.search(r'class="badge \' \+ statusClass\(t\.status\)', js), \
            f"{side}: status class 未走 statusClass() 白名单"
        assert not re.search(r'class="badge "\s*\+\s*esc\(t\.status\)', js), \
            f"{side}: 仍把 esc(status) 拼进 class"


def test_no_bare_interpolation_in_innerhtml_builders():
    """html += / innerHTML = 拼接行中的动态字段插值必须包 esc() 或 statusClass()。"""
    violations = []
    for side, path in APP.items():
        for lineno, line in enumerate(_read(path).splitlines(), 1):
            if not re.search(r"(html\s*\+=|innerHTML\s*=|\.innerHTML\s*=)", line):
                continue
            # 动态字段插值：+ d.xxx / r.xxx / t.xxx / sp.xxx / u.xxx / m.xxx（后接非 esc 调用）
            for m in re.finditer(r'\+\s*([drtsum])\.([A-Za-z_]\w*)', line):
                var, field = m.group(1), m.group(2)
                # 排除数组/字符串方法调用（r.map(...)/d.join(...) 等）：其后紧跟 ( 不是属性插值
                if re.match(r'\s*\(', line[m.end():]):
                    continue
                full = f"{var}.{field}"
                # 精确判定：该具体字段必须在同行被 esc(full) 包裹；不能用同行其他字段的 esc 掩盖
                if f"esc({full})" in line or f"statusClass({full})" in line:
                    continue
                if any(side == s and snippet in line for s, snippet in ALLOWED_BARE):
                    continue
                violations.append(f"{side}:{lineno}: {line.strip()[:120]}")
    assert not violations, "裸插值未转义:\n" + "\n".join(violations)
