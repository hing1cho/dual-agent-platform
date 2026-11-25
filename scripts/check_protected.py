#!/usr/bin/env python3
"""用例 12：检查文件防削弱基线（E8）。仅标准库。

对 scripts/protected_baseline.txt（每行 `<sha256>  <相对路径>`）重算比对：
- 已登记文件哈希不一致/缺失 → FAIL（不许静默跳过）；
- 覆盖校验：磁盘上存在且匹配受保护模式（tests/**/*.py、scripts/gate.sh、scripts/check_*.py、
  scripts/negative_checks.sh、scripts/control_plane_manifest.txt、scripts/secrets_scan_allowlist.txt、
  docs/process/G1-gate用例清单.md）却**未登记**的文件 → FAIL（防基线被悄悄漏登）。
- 基线文件自身不登记哈希（自指悖论）：其完整性由 git + 更新授权规则维护，此处仅校验其存在。

更新规则（E8）：受保护文件=检查本体；任何修改=口径变更，须用户批准走变更单后方可更新基线，
更新 commit 信息必须含任务号/变更单号。
"""
import hashlib
import glob
import os
import sys

BASELINE = "scripts/protected_baseline.txt"
SELF = os.path.normpath(BASELINE)
PATTERNS = [
    "tests/**/*.py",
    "scripts/gate.sh",
    "scripts/check_*.py",
    "scripts/accept_*.py",
    "scripts/negative_checks.sh",
    "scripts/control_plane_manifest.txt",
    "scripts/secrets_scan_allowlist.txt",
    "docs/process/G1-gate用例清单.md",
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


fail = False
if not os.path.exists(BASELINE):
    print("FAIL protected 基线文件缺失: " + BASELINE)
    sys.exit(1)
registered = {}
for ln in open(BASELINE, encoding="utf-8"):
    ln = ln.strip()
    if not ln:
        continue
    parts = ln.split(None, 1)
    if len(parts) != 2:
        print(f"FAIL protected 基线行格式错误: {ln}")
        fail = True
        continue
    registered[parts[1].strip()] = parts[0]

# 1. 已登记文件逐一重算
n_ok = 0
for path, expected in registered.items():
    if not os.path.exists(path):
        print(f"FAIL protected 受保护文件缺失: {path}")
        fail = True
        continue
    actual = sha256(path)
    if actual != expected:
        print(f"FAIL protected 受保护文件被改动: {path} 基线={expected[:12]} 实际={actual[:12]}（改检查=口径变更，须用户批准）")
        fail = True
    else:
        n_ok += 1

# 2. 覆盖校验：受保护模式命中但未登记 → FAIL
expected_files = set()
for pat in PATTERNS:
    expected_files.update(glob.glob(pat, recursive=True))
expected_files = {p for p in expected_files if "__pycache__" not in p and os.path.isfile(p)}
unregistered = sorted(f for f in expected_files if os.path.normpath(f) not in registered and os.path.normpath(f) != SELF)
for f in unregistered:
    print(f"FAIL protected 受保护文件未登记基线: {f}")
    fail = True

if fail:
    sys.exit(1)
print(f"PASS protected 基线 {n_ok} 个文件哈希一致；覆盖校验无漏登（基线自身经 git+授权维护）")
