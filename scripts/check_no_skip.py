#!/usr/bin/env python3
"""用例 2：pytest 无 skip 且收集数 > 0（CONSTRAINTS E8 / specs.md S1）。

输入：stdin 或参数 1 传 `pytest tests/ -q` 的输出；两者皆无时自行运行 pytest。
判定：汇总行含 " skipped" 或出现 collected 0 items / no tests ran → FAIL。
A-2②：「no tests collected 视为 PASS」的 T00 例外自 G1 起废止。仅标准库。
"""
import re
import subprocess
import sys

if len(sys.argv) > 1:
    text = open(sys.argv[1], encoding="utf-8").read()
elif not sys.stdin.isatty():
    text = sys.stdin.read()
else:
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-q"],
        capture_output=True, text=True,
    )
    text = r.stdout + r.stderr

summary = ""
for line in text.splitlines():
    if re.search(r"\d+ (passed|failed|error)", line) or "no tests ran" in line or "collected" in line:
        summary = line  # pytest -q 的最后一行汇总
if "no tests ran" in summary or "collected 0 items" in summary or "no tests collected" in summary:
    print("FAIL no_skip 收集到 0 条测试（A-2②：空收集例外已废止）")
    sys.exit(1)
if " skipped" in summary:
    print(f"FAIL no_skip 存在 skip 测试: {summary.strip()}")
    sys.exit(1)
if not summary:
    print("FAIL no_skip 无法解析 pytest 汇总行（未找到 passed/failed 计数）")
    sys.exit(1)
print(f"PASS no_skip 无 skip 且收集数 > 0（{summary.strip()}）")
