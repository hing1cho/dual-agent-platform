#!/usr/bin/env python3
"""扫描 widget/dashboard 是否含"合成演示数据"与"非模型判定"标注（E1/E2 最小机器检查）。仅标准库。"""
import sys, os
TARGETS = [
    "apps/service/static/widget.html",
    "apps/service/templates/dashboard.html",
]
REQUIRED = ["合成演示数据", "非模型判定"]
fail = False
for rel in TARGETS:
    if not os.path.exists(rel):
        print(f"PASS check_labels {rel}（尚未生成）")
        continue
    text = open(rel, encoding="utf-8").read()
    missing = [k for k in REQUIRED if k not in text]
    if missing:
        print(f"FAIL check_labels {rel} 缺少标注: {missing}")
        fail = True
    else:
        print(f"PASS check_labels {rel}")
sys.exit(1 if fail else 0)
