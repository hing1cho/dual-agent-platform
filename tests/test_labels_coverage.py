"""T02 标注扫描扩展测试（TDD 先红；specs/final-assembly specs.md S2/design §2/tasks T02；
授权链=CHANGE-PLAN-FINAL-v1 ④：check_labels TARGETS 扩展只增不减+反向红亲测）。

判据（S2）：
- 清单=全部界面/报告/导出物（11 项=2 既有+9 新增，EXECUTION-NOTES §2 落位表；新增两脚本=CHANGE-PLAN-PROTECT-TAIL-v1 C04/C05）；
- 新增目标逐文件"合成演示数据"在场断言（design §2）；既有 TARGETS/MD_TARGETS
  双短语口径不变（只增不减零放宽）；
- 漏标注=红：反向红=tmp 树副本剥一处标注→checker FAIL→还原（repo 全绿即还原态）；
- 目标文件不存在→PASS 并注明"尚未生成"（切片 1 T00 口径延续）。

subprocess 调真 checker（--root 注入 hermetic 树，test_doc_numbers 先例；
不走 import=check_deps 清单外 import 判定）。
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(REPO, "scripts", "check_labels.py")

NEW_TARGETS = [
    "apps/factory/routers/factory.py",     # A widget
    "apps/factory/cpq_views.py",           # 解释页
    "apps/factory/roi.py",                 # ROI 页
    "apps/factory/poc.py",                 # POC 页
    "scripts/export_factory_manifest.py",  # 出厂报表
    "scripts/learning_curve.py",           # 学习曲线报告
    "scripts/export_weekly_report.py",     # 周报导出
    "scripts/cost_report.py",              # 成本归因报告（PROTECT-TAIL C04）
    "scripts/shadow_report.py",            # 影子报告（PROTECT-TAIL C04）
]
LEGACY_TARGETS = [
    "apps/service/static/widget.html",
    "apps/service/templates/dashboard.html",
]


def run_checker(*args):
    return subprocess.run([sys.executable, CHECKER, *args], cwd=REPO,
                          capture_output=True, text=True, timeout=60)


def test_repo_all_targets_pass():
    """真仓库：全部目标（2 既有+9 新增+4 MD）逐文件 PASS=rc 0。"""
    r = run_checker()
    assert r.returncode == 0, r.stdout
    for rel in NEW_TARGETS:
        assert f"PASS check_labels {rel}" in r.stdout, f"{rel} 未在扫描清单: {r.stdout}"
    for rel in LEGACY_TARGETS:
        assert f"PASS check_labels {rel}" in r.stdout
    assert "PASS check_labels IMPLEMENTATION_STATUS.md" in r.stdout


def test_reverse_red_label_stripped_then_restored():
    """反向红：真目标文件副本剥"合成演示数据"→红；还原（原样含标注）→绿。"""
    src = os.path.join(REPO, "apps/factory/roi.py")
    text = open(src, encoding="utf-8").read()
    assert "合成演示数据" in text  # 前置：标注在场
    root = tempfile.mkdtemp(prefix="labels_rr_")
    try:
        stripped = text.replace("合成演示数据", "")
        assert stripped != text
        dst = os.path.join(root, "apps/factory/roi.py")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(stripped)
        r_red = run_checker("--root", root)
        assert r_red.returncode == 1, r_red.stdout
        assert "FAIL check_labels apps/factory/roi.py" in r_red.stdout
        assert "缺少标注" in r_red.stdout
        # 还原（原样含标注）→ 绿
        with open(dst, "w", encoding="utf-8") as f:
            f.write(text)
        r_green = run_checker("--root", root)
        assert r_green.returncode == 0, r_green.stdout
        assert "PASS check_labels apps/factory/roi.py" in r_green.stdout
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_missing_target_reports_not_generated():
    """目标文件不存在→PASS 注明"尚未生成"（切片 1 口径延续，非红）。"""
    root = tempfile.mkdtemp(prefix="labels_absent_")
    os.makedirs(os.path.join(root, "apps/factory"), exist_ok=True)
    try:
        r = run_checker("--root", root)
        assert r.returncode == 0, r.stdout
        assert "尚未生成" in r.stdout
        assert "PASS check_labels apps/factory/roi.py（尚未生成）" in r.stdout
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_legacy_required_pair_unchanged():
    """既有目标双短语口径零放宽：widget/dashboard 缺"非模型判定"仍红（tmp 树）。"""
    root = tempfile.mkdtemp(prefix="labels_legacy_")
    try:
        dst = os.path.join(root, "apps/service/static/widget.html")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as f:
            f.write("<html>合成演示数据</html>")  # 缺"非模型判定"→既有双短语口径应红
        r = run_checker("--root", root)
        assert r.returncode == 1
        assert "非模型判定" in r.stdout
    finally:
        shutil.rmtree(root, ignore_errors=True)
