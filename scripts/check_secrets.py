#!/usr/bin/env python3
"""扫描仓库内是否落盘 API key/私钥（E3 最小机器检查）。仅标准库。

豁免机制（2026-11-15 用户批准，方案 A）：scripts/secrets_scan_allowlist.txt 逐行登记
`<相对路径>: <豁免的匹配文本>`，仅限文档示例字面量/门禁自注入的已知假阳性；
代码/配置/数据文件全量照扫，新增豁免须用户批准走变更单。
"""
import os
import re
import sys

PATTERNS = [re.compile(r"sk-[A-Za-z0-9]{8,}"), re.compile(r"api_key\s*=\s*['\"][^'\"]+['\"]"),
            re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")]
SKIP_DIRS = {".venv", ".git", "__pycache__", ".pytest_cache", "node_modules"}
ALLOWLIST_FILE = "scripts/secrets_scan_allowlist.txt"


def load_allowlist():
    """返回 {(normpath, 匹配文本)}；豁免清单自身不进扫描（含示例字面量，自指）。"""
    exempt = set()
    if os.path.exists(ALLOWLIST_FILE):
        for line in open(ALLOWLIST_FILE, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            path, sep, text = line.partition(":")
            if sep:
                exempt.add((os.path.normpath(path.strip()), text.strip()))
    return exempt


exempt = load_allowlist()
hits = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in files:
        if not f.endswith((".py", ".md", ".json", ".html", ".js", ".txt", ".sh", ".yml", ".yaml", ".toml")):
            continue
        p = os.path.join(root, f)
        rel = os.path.normpath(p)
        if rel == ALLOWLIST_FILE:
            continue
        try:
            text = open(p, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for pat in PATTERNS:
            for m in pat.finditer(text):
                if (rel, m.group(0)) in exempt:
                    continue
                hits.append(f"{p}: {m.group(0)[:60]}")
if hits:
    print("FAIL check_secrets 疑似 key 落盘:")
    for h in hits:
        print("  ", h)
    sys.exit(1)
print("PASS check_secrets（未发现 key 落盘；豁免清单 secrets_scan_allowlist.txt 已登记除外）")
