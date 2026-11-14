#!/usr/bin/env python3
"""用例 3：合成标注覆盖扫描（E2/F-09）。仅标准库。

扫描范围（CHANGE-PLAN-S2-ADJ-v1 C01，2026-11-15 用户批准）：
1. 承载合成数据/演示口径的载体：widget/dashboard/导出模板（现有口径）；
2. .md 交付物：README.md、IMPLEMENTATION_STATUS.md 必查（铁律 1 新口径扩展到全部 .md 交付物）；
   后续新增"承载合成数据或演示口径"的 .md 交付物须加入 MD_TARGETS。
纯流程文档不进扫描清单（PLAYBOOK/CONSTRAINTS/AGENTS/specs/handoffs/docs/plan|process|product 等），
防"全文档无差别 grep"误伤流程文件（design.md §2）；如流程文档需纳入，走变更单。
目标文件不存在 → PASS 并注明"尚未生成"（切片 1 T00 口径延续）。
"""
import os
import sys

TARGETS = [
    "apps/service/static/widget.html",
    "apps/service/templates/dashboard.html",
]
MD_TARGETS = [
    "README.md",
    "IMPLEMENTATION_STATUS.md",
    "data/eval/README.md",  # G2 仿真回归库说明（T-G2-4；承载合成口径的 .md 交付物）
    "docs/retention-policy.md",  # G3 留存策略（T-G3-3；承载演示口径的 .md 交付物）
]
REQUIRED = ["合成演示数据", "非模型判定"]
fail = False
for rel in TARGETS + MD_TARGETS:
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
