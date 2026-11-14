#!/usr/bin/env python3
"""用例 11（结构性检查）：CI workflow 必须调用与本地同一 scripts/gate.sh（E8，无第二套检查口径）。

grep .github/workflows/ci.yml 含 `bash scripts/gate.sh` → PASS；workflow 缺失或未调用 → FAIL。
"""
import sys

WF = ".github/workflows/ci.yml"
try:
    text = open(WF, encoding="utf-8").read()
except OSError:
    print(f"FAIL ci_same_gate workflow 缺失: {WF}")
    sys.exit(1)
if "scripts/gate.sh" in text:
    print(f"PASS ci_same_gate {WF} 调用同一 scripts/gate.sh")
    sys.exit(0)
print(f"FAIL ci_same_gate {WF} 未调用 scripts/gate.sh（CI 不得有第二套检查口径，E8）")
sys.exit(1)
