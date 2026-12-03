"""T03 学习曲线测试（TDD：先写先红；specs/m4f1-batch specs.md S3/design §2，
tasks T03；授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1 D6/AUD-13/S-3 + AUD-15 分母冻结条款）。

口径（S3/design §2，双落=specs 顶部条款+脚本头注释）：
- 6 周合成时间轴：seed 派生每周切片库（当周用例子集），回放=离线 judge 复跑
  （不走 HTTP——曲线是统计产物非行为重放）；同参两跑逐字节一致（可复现）；
- 三列（自动办结率/引用正确率/每单成本）每点带 n 与口径版本号 CURVE_VERSION；
- 修复点注入（词表变更 --fix-week）：指标可复现地变化，变好变坏都如实显示
  （不许挑样本）；分母冻结条款（AUD-15）：分母=当周会话数，四态各带 n，
  口径版本=CURVE_VERSION，变更走变更单；
- 时钟注入：脚本零 datetime.now（时间轴切片用注入钟/seed）；
- 周报消费 learning_curve.md（只增节）。
"""
import glob
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CURVE = os.path.join(REPO, "scripts", "learning_curve.py")
OUT_DIR = os.path.join(REPO, "reports")
NOW = "2026-11-18T09:00:00"


def run_curve(*extra, out_dir=None):
    cmd = [sys.executable, CURVE, "--weeks", "6", "--seed", "20261118",
           "--now", NOW]
    if out_dir:
        cmd += ["--out-dir", out_dir]
    cmd += list(extra)
    return subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)


def _md_path(d):
    hits = sorted(glob.glob(os.path.join(d, "learning_curve.md")))
    return hits[-1] if hits else None


def test_two_runs_identical_same_params():
    """同参两跑逐字节一致（可复现，含注入钟）。"""
    r1 = run_curve()
    assert r1.returncode == 0, r1.stderr[-400:]
    md1 = open(_md_path(OUT_DIR), "rb").read()
    r2 = run_curve()
    md2 = open(_md_path(OUT_DIR), "rb").read()
    assert md1 == md2, "同参两跑不一致（可复现性破坏）"


def test_six_week_points_with_n_and_version():
    """6 周时间轴：每周点带 n 与 CURVE_VERSION；三列齐备；合成标注首行。"""
    run_curve()
    data = json.load(open(os.path.join(OUT_DIR, "learning_curve.json"),
                          encoding="utf-8"))
    assert data["curve_version"].startswith("curve-"), "口径版本缺失"
    assert len(data["weeks"]) == 6
    md = open(_md_path(OUT_DIR), encoding="utf-8").read()
    assert md.splitlines()[0].startswith("# ") \
        and "合成演示数据" in md.splitlines()[0], "合成标注必须首行"
    for w in data["weeks"]:
        assert w["n"] > 0, "每点必须带分母 n（AUD-15）"
        assert w["curve_version"] == data["curve_version"]
        for col in ("resolve_rate", "citation_rate", "cost_per_order_cents"):
            assert "n" in w[col] and w[col]["n"] == w["n"], \
                f"列 {col} 缺分母 n"
            assert w[col]["value"] is not None
        assert "自动办结率" in md and "引用正确率" in md \
            and "每单成本" in md


def test_fix_injection_changes_metrics_as_is():
    """注入词表变更（--fix-week 4）：≥1 周指标可复现地变化；变好变坏都如实渲染。"""
    run_curve("--fix-week", "0")  # 基线：无注入
    base = json.load(open(os.path.join(OUT_DIR, "learning_curve.json"),
                          encoding="utf-8"))
    r = run_curve("--fix-week", "4")
    assert r.returncode == 0, r.stderr[-400:]
    fixed = json.load(open(os.path.join(OUT_DIR, "learning_curve.json"),
                           encoding="utf-8"))
    changed = [(w1["week"], w1["resolve_rate"]["value"],
                w2["resolve_rate"]["value"])
               for w1, w2 in zip(base["weeks"], fixed["weeks"])
               if w1["resolve_rate"]["value"] != w2["resolve_rate"]["value"]
               or w1["citation_rate"]["value"] != w2["citation_rate"]["value"]
               or w1["cost_per_order_cents"]["value"]
               != w2["cost_per_order_cents"]["value"]]
    assert changed, "注入修复后指标无变化（不可复现地变化=口径失效）"
    assert all(wk >= 4 for wk, _a, _b in changed), \
        "修复周之前的周次不得变化（注入点语义）"
    md = open(_md_path(OUT_DIR), encoding="utf-8").read()
    for wk, v1, v2 in changed:
        assert str(v2) in md, f"修复后第 {wk} 周值 {v2} 未如实渲染"
    assert "修复事件" in md, "修复标注点缺失"


def test_denominator_freeze_clause_dual_registration():
    """AUD-15 分母冻结条款双落：specs 顶部条款+脚本头注释同在。"""
    import pytest
    spec_path = os.path.join(REPO, "..", "specs", "m4f1-batch", "specs.md")
    if not os.path.exists(spec_path):
        pytest.skip("过程证据区（../specs）未旁挂——CI 独立 clone 场景，本地证据链环境正常执行")
    spec = open(spec_path, encoding="utf-8").read()
    assert "分母冻结条款" in spec and "分母=当周会话数" in spec
    script = open(CURVE, encoding="utf-8").read()
    assert "分母冻结条款（AUD-15）" in script and "分母=当周会话数" in script


def test_no_datetime_now_in_new_script():
    """时钟注入 grep：新脚本零 datetime.now（时间轴切片用注入钟/seed）。"""
    script = open(CURVE, encoding="utf-8").read()
    assert "datetime.now" not in script and "date.today" not in script


def test_weekly_report_consumes_curve():
    """周报消费 learning_curve.md（只增节；缺曲线文件时周报不崩）。"""
    run_curve()
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(
            [sys.executable, os.path.join(REPO, "scripts",
                                          "export_weekly_report.py"),
             "--db", os.path.join(REPO, "data", "badcases.db"),
             "--out-dir", d, "--now", NOW],
            cwd=REPO, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-400:]
        out = sorted(glob.glob(os.path.join(d, "weekly_report_*.md")))[-1]
        text = open(out, encoding="utf-8").read()
        assert "学习曲线" in text and "curve-" in text, \
            "周报缺学习曲线消费节"
        assert "合成演示数据" in text.splitlines()[0]
