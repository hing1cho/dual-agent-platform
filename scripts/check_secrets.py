#!/usr/bin/env python3
"""扫描仓库内是否落盘 API key/私钥（E3 最小机器检查）。仅标准库。"""
import os, re, sys
PATTERNS = [re.compile(r"sk-[A-Za-z0-9]{8,}"), re.compile(r"api_key\s*=\s*['\"][^'\"]+['\"]"),
            re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")]
SKIP_DIRS = {".venv", ".git", "__pycache__", ".pytest_cache", "node_modules"}
hits = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in files:
        if not f.endswith((".py", ".md", ".json", ".html", ".js", ".txt", ".sh", ".yml", ".yaml", ".toml")):
            continue
        p = os.path.join(root, f)
        try:
            text = open(p, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for pat in PATTERNS:
            if pat.search(text):
                hits.append(p)
if hits:
    print("FAIL check_secrets 疑似 key 落盘:")
    for h in hits:
        print("  ", h)
    sys.exit(1)
print("PASS check_secrets（未发现 key 落盘）")
