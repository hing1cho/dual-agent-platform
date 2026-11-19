#!/usr/bin/env python3
"""用例 8：依赖锁定 + 清单外 import 扫描。仅标准库。

1. `.venv/bin/pip freeze` 与 requirements.lock.txt diff≠0 → FAIL（列出差异）；
2. AST 扫描 apps/ base/ tests/ scripts/ 全部 .py 的顶层 import，
   白名单=标准库 + fastapi + uvicorn + pytest + litellm（B-S4 T12 授权新增，specs/b-m4-gateway design.md 依赖白名单），
   白名单外 → FAIL（列出 文件:行）。本仓库相对导入（apps/base/data 顶层包）不判白名单。
"""
import ast
import os
import subprocess
import sys

SCAN_DIRS = ["apps", "base", "tests", "scripts"]
LOCK_FILE = "requirements.lock.txt"
ALLOWED_THIRD_PARTY = {"fastapi", "uvicorn", "pytest", "litellm", "jieba",
                       "pdfplumber", "reportlab", "openpyxl"}  # B-S4 T12 授权：litellm；B-S5 T00/T02：jieba（ADR-004 冻结结论，CHANGE-PLAN-B5-ADJ-v1 C05）；A M2 T02 授权恰+3：pdfplumber/reportlab/openpyxl（specs/a-m2-knowledge design 依赖白名单，用户 2026-11-19 三项全批；只增不减）
LOCAL_TOP = {"apps", "base", "tests", "scripts", "data"}

# 1. pip freeze vs lock
freeze = subprocess.run([os.path.join(".venv", "bin", "pip"), "freeze"],
                        capture_output=True, text=True, check=True).stdout
frozen = sorted(ln.strip().lower() for ln in freeze.splitlines() if ln.strip())
locked = sorted(ln.strip().lower() for ln in open(LOCK_FILE, encoding="utf-8").read().splitlines() if ln.strip())
if frozen != locked:
    only_f = [x for x in frozen if x not in locked]
    only_l = [x for x in locked if x not in frozen]
    print(f"FAIL deps pip freeze 与 {LOCK_FILE} 不一致: 多出={only_f} 缺失={only_l}")
    sys.exit(1)
print(f"PASS deps pip freeze == {LOCK_FILE}（{len(frozen)} 项一致）")

# 2. AST 顶层 import 白名单扫描（sys.stdlib_module_names 需 Python ≥3.10）
stdlib = getattr(sys, "stdlib_module_names", set())
violations = []
for d in SCAN_DIRS:
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            if not f.endswith(".py"):
                continue
            path = os.path.join(root, f)
            try:
                tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module.split(".")[0]]
                for name in names:
                    if name in LOCAL_TOP or name in stdlib or name in ALLOWED_THIRD_PARTY:
                        continue
                    violations.append(f"{path}:{node.lineno} import {name}")
if violations:
    print("FAIL deps 清单外 import（白名单=标准库+fastapi+uvicorn+pytest）:")
    for v in violations:
        print("  ", v)
    sys.exit(1)
print("PASS deps 顶层 import 全部在白名单内")
