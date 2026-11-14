#!/usr/bin/env python3
"""用例 5：黄金集/私藏验收集不入公开仓库（E4）。仅标准库。

双保险：
1. .gitignore 必须含 deny 行（缺失=FAIL）；
2. `git ls-files` 全量 tracked 文件 fnmatch 比对 deny 模式，0 命中 PASS，命中列出文件。
工具层 deny（agent 工具层拦截）Demo 无载体，登记为边界，不假装已做。
"""
import fnmatch
import os
import subprocess
import sys

DENY_PATTERNS = ["gold/", "golden/", "private-eval/", "eval_gold_private/", "*黄金*"]
GITIGNORE = ".gitignore"

# 1. .gitignore deny 行校验（solutions/0005：列表型交付物逐行，逐条验证在位）
text = open(GITIGNORE, encoding="utf-8").read()
lines = [ln.strip() for ln in text.splitlines()]
missing = [pat for pat in DENY_PATTERNS if pat not in lines]
if missing:
    print(f"FAIL golden_deny .gitignore 缺少 deny 行: {missing}")
    sys.exit(1)
print(f"PASS golden_deny .gitignore 含全部 {len(DENY_PATTERNS)} 条 deny 行")

# 2. tracked 文件 0 命中（目录模式对路径前缀匹配，文件模式 fnmatch）
res = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True)
tracked = [ln for ln in res.stdout.splitlines() if ln.strip()]
hits = []
for f in tracked:
    for pat in DENY_PATTERNS:
        if pat.endswith("/"):
            seg = pat[:-1]
            # 目录模式：路径中任一目录段命中即拒（含嵌套，如 data/eval_gold_private/x）
            if f == seg or f"/{f}/".find(f"/{seg}/") != -1:
                hits.append((f, pat))
        elif fnmatch.fnmatch(f, pat):
            hits.append((f, pat))
        elif fnmatch.fnmatch(os.path.basename(f), pat):
            hits.append((f, pat))
if hits:
    print("FAIL golden_deny tracked 文件命中黄金集 deny 模式:")
    for f, pat in hits:
        print(f"   {f}  (模式 {pat})")
    sys.exit(1)
print(f"PASS golden_deny tracked {len(tracked)} 文件 0 命中黄金集路径/文件名")
