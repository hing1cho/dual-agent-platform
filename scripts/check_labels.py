#!/usr/bin/env python3
"""用例 3：合成标注覆盖扫描（E2/F-09）。仅标准库。

扫描范围（CHANGE-PLAN-S2-ADJ-v1 C01，2026-11-15 用户批准）：
1. 承载合成数据/演示口径的载体：widget/dashboard/导出模板（现有口径）；
2. .md 交付物：README.md、IMPLEMENTATION_STATUS.md 必查（铁律 1 新口径扩展到全部 .md 交付物）；
   后续新增"承载合成数据或演示口径"的 .md 交付物须加入 MD_TARGETS。
纯流程文档不进扫描清单（PLAYBOOK/CONSTRAINTS/AGENTS/specs/handoffs/docs/plan|process|product 等），
防"全文档无差别 grep"误伤流程文件（design.md §2）；如流程文档需纳入，走变更单。
目标文件不存在 → PASS 并注明"尚未生成"（切片 1 T00 口径延续）。

总装扩展（specs/final-assembly specs.md S2/design §2，tasks T02；授权=CHANGE-PLAN-FINAL-v1 ④
只增不减）：NEW_TARGETS=界面/报告/导出物 7 文件（S2 清单 9 项=2 既有+7 新增，
落位表=specs/final-assembly/EXECUTION-NOTES §2）；新增目标断言="合成演示数据"
子串在场（design §2 明文）；既有 TARGETS/MD_TARGETS 双短语口径不变（零放宽）。
--root 供 hermetic 反向红测试注入（默认仓库根=既有 CLI 语义零变化）。
"""
import os
import sys

TARGETS = [
    "apps/service/static/widget.html",
    "apps/service/templates/dashboard.html",
]
NEW_TARGETS = [
    "apps/factory/routers/factory.py",     # A widget（A M1 内联 HTML 先例）
    "apps/factory/cpq_views.py",           # 报价解释页（JSON/HTML 双形态）
    "apps/factory/roi.py",                 # ROI 页（HTML string.Template）
    "apps/factory/poc.py",                 # POC view 页（A M5）
    "scripts/export_factory_manifest.py",  # 出厂审计报表（A M5）
    "scripts/learning_curve.py",           # 学习曲线报告（M4F1）
    "scripts/export_weekly_report.py",     # badcase→知识缺口周报导出（M4）
    "scripts/cost_report.py",              # 成本归因报告（总装建议区：承载合成演示口径）
    "scripts/shadow_report.py",            # 影子报告（总装建议区：承载合成演示口径）
]
MD_TARGETS = [
    "README.md",
    "IMPLEMENTATION_STATUS.md",
    "data/eval/README.md",  # G2 仿真回归库说明（T-G2-4；承载合成口径的 .md 交付物）
    "docs/retention-policy.md",  # G3 留存策略（T-G3-3；承载演示口径的 .md 交付物）
    "reports/rehearsal.md",  # 总装彩排记录（T04；承载演示口径的 .md 交付物=头部标注；本 checker docstring 规则"新增承载演示口径的 .md 须加入"，变更单④ 扫描面扩展同批）
]
REQUIRED = ["合成演示数据", "非模型判定"]
NEW_REQUIRED = ["合成演示数据"]


def scan(root):
    """逐目标扫描（返回是否全过；输出 PASS/FAIL 行=既有 CLI 形状）。"""
    fail = False
    for rel, required in ([(t, REQUIRED) for t in TARGETS + MD_TARGETS]
                          + [(t, NEW_REQUIRED) for t in NEW_TARGETS]):
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            print(f"PASS check_labels {rel}（尚未生成）")
            continue
        text = open(path, encoding="utf-8").read()
        missing = [k for k in required if k not in text]
        if missing:
            print(f"FAIL check_labels {rel} 缺少标注: {missing}")
            fail = True
        else:
            print(f"PASS check_labels {rel}")
    return not fail


def main():
    root = "."
    args = sys.argv[1:]
    if "--root" in args:
        root = args[args.index("--root") + 1]
    sys.exit(0 if scan(root) else 1)


if __name__ == "__main__":
    main()
