#!/usr/bin/env python3
"""体检脚本（REF1 T12，specs/refactor1-batch specs.md S3/tasks T12 授权）。仅标准库。

判据（S3：全仓 files_over_400=0、单函数复杂度 ≤15）：
1. files_over_400=0：全仓 .py（apps/base/scripts/tests，排除 .venv/__pycache__）
   行数 ≤400——硬判据，FAIL 列出超限文件（AUD-07 main.py 1199 行教训的机器化）；
2. 单函数复杂度 ≤15：圈复杂度近似=1+判定点（if/for/while/except/with/ifexp/
   and-or/推导式+条件/assert/match-case）——REF1 拆分产出面（apps/service/routers/
   chat.py+chat_segments.py、apps/service/main.py、apps/service/deps.py）为硬判据
   （段化目标：chat() 编排层 ≤60 行且复杂度远低于 15）；其余存量函数复杂度
   报告制（D-T12-1：全仓 45 处既有热点拆解=清单外范围，如实列出不冒充达标）。

运行：.venv/bin/python scripts/check_health.py（独立体检，不入 gate——gate 保持
25 项口径不变=本批次完成定义）。
"""
import ast
import glob
import sys

HARD_COMPLEXITY_PATHS = (
    "apps/service/routers/chat.py",
    "apps/service/routers/chat_segments.py",
    "apps/service/main.py",
    "apps/service/deps.py",
)


def complexity(fn):
    c = 1
    for node in ast.walk(fn):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.AsyncFor, ast.IfExp,
                             ast.ExceptHandler, ast.With, ast.AsyncWith)):
            c += 1
        elif isinstance(node, ast.BoolOp):
            c += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            c += 1 + len(node.ifs)
        elif isinstance(node, ast.Assert):
            c += 1
        elif isinstance(node, ast.Match):
            c += len(node.cases)
    return c


fail = False
paths = sorted(
    p for p in glob.glob("**/*.py", recursive=True)
    if ".venv" not in p and "__pycache__" not in p
)

# 判据 1：files_over_400=0（硬）
over = []
for p in paths:
    n = sum(1 for _ in open(p, encoding="utf-8", errors="replace"))
    if n > 400:
        over.append((n, p))
if over:
    for n, p in sorted(over, reverse=True):
        print(f"FAIL health files_over_400: {n} 行 {p}")
    fail = True
else:
    print(f"PASS health files_over_400=0（扫描 {len(paths)} 个 .py）")

# 判据 2：复杂度（拆分产出面=硬；存量=报告制）
hot, info = [], []
for p in paths:
    try:
        tree = ast.parse(open(p, encoding="utf-8", errors="replace").read())
    except SyntaxError:
        continue
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            c = complexity(node)
            if c > 15:
                item = (c, f"{p}:{node.lineno} {node.name}")
                (hot if p in HARD_COMPLEXITY_PATHS else info).append(item)
if hot:
    for c, loc in sorted(hot, reverse=True):
        print(f"FAIL health complexity>15（拆分产出面）: {c} {loc}")
    fail = True
else:
    print("PASS health complexity≤15（REF1 拆分产出面 chat.py/chat_segments.py/"
          "main.py/deps.py 全函数）")
if info:
    print(f"NOTE health 存量函数复杂度>15 共 {len(info)} 处（报告制不 FAIL——"
          "D-T12-1：拆解=清单外范围， hottest:")
    for c, loc in sorted(info, reverse=True)[:5]:
        print(f"       {c} {loc}")

sys.exit(1 if fail else 0)
