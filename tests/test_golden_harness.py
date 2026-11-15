"""B-S9 T06 黄金集消费机制测试（F-04，specs.md S6 / design §5）。

- Cohen's kappa 手写公式（sklearn 不引入，design §5）：完全一致=1.0、已知算例
  =0.4、全分歧 ≤0；
- 黄金集消费：GOLDEN_PATH（env 或仓库外默认路径）加载；缺文件=机制挂起输出
  （missing）；标注列空=kappa 挂起（待标注，不填估计值——不造假）；全标注=
  三态比对输出（n/一致率/kappa/分歧 case 清单，失败定位 case_id）；
- 三态映射：resolved→已解决 / unresolved→未解决 / escalated→未判定；
- run_eval --golden：黄金集评测模式（只跑机制不跑 60 条重放；gate 用例 14
  无参调用零改动）——空标注输出挂起、exit 0（机制就绪≠标注就绪）。
测试夹具 CSV 为临时构造（真实黄金集 G-B100 在仓库外私藏目录，铁律 3/E4）。
"""
import csv
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.eval.golden import (  # noqa: E402
    GOLDEN_FILENAME,
    annot_progress,
    citation_compare,
    cohens_kappa,
    default_golden_path,
    golden_report,
    kappa_ci,
    load_golden,
    map_status_to_tri_state,
    tri_state_compare,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _write_csv(path, rows):
    """写黄金集形状 CSV（表头与 G-B100 v0.1 一致；标注列可空）。"""
    header = ["id", "session_text", "tri_state", "level_hit", "intent_truth",
              "billable", "adversarial_type", "note"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


# ---------- kappa 公式 ----------

def test_kappa_perfect_agreement_is_one():
    assert cohens_kappa(["已解决"] * 10, ["已解决"] * 10) == 1.0


def test_kappa_known_example_is_point_four():
    """教科书算例：n=50、po=0.7、pe=0.5 → kappa=0.4。"""
    # A: 25 yes / 25 no；B: 30 yes / 20 no；交集：both yes=20，both no=15
    a = ["yes"] * 20 + ["yes"] * 5 + ["no"] * 10 + ["no"] * 15
    b = ["yes"] * 20 + ["no"] * 5 + ["yes"] * 10 + ["no"] * 15
    assert cohens_kappa(a, b) == 0.4


def test_kappa_total_disagreement_not_positive():
    a = ["x", "y", "x", "y"]
    b = ["y", "x", "y", "x"]
    assert cohens_kappa(a, b) <= 0


def test_kappa_length_mismatch_raises():
    import pytest
    with pytest.raises(ValueError):
        cohens_kappa(["a"], ["a", "b"])


# ---------- kappa 95% CI（T3，specs/m3-supplement S3：FR-B07"带 n 与 CI"） ----------

def test_kappa_ci_known_example():
    """已知算例（正态近似 SE=sqrt(po(1-po))/((1-pe)·sqrt(n))，手算核验）：
    kappa=0.7、po=0.85、pe=0.5、n=100 → SE=0.0714143，CI=0.7±1.96·SE
    =（0.560028, 0.839972）。"""
    lo, hi = kappa_ci(0.7, 0.85, 0.5, 100)
    assert (lo, hi) == (0.560028, 0.839972)


def test_kappa_ci_degenerate_pe_one_point_interval():
    """pe=1（退化）→ 点区间（与 cohens_kappa 的 pe=1 特例同语义）。"""
    assert kappa_ci(1.0, 1.0, 1.0, 50) == (1.0, 1.0)


def test_kappa_ci_invalid_n_raises():
    import pytest
    with pytest.raises(ValueError):
        kappa_ci(0.5, 0.8, 0.3, 0)


def test_tri_state_compare_includes_ci_small_n_note():
    """比对输出带 ci95 与 n 小注记（n<30）：5 例算例手算
    po=0.8、pe=0.36、kappa=0.6875、CI=（0.139663, 1.235337）。"""
    annotations = {"GB100-000": "已解决", "GB100-001": "已解决",
                   "GB100-002": "未解决", "GB100-003": "未判定",
                   "GB100-004": "已解决"}
    predictions = {"GB100-000": "已解决", "GB100-001": "已解决",
                   "GB100-002": "未解决", "GB100-003": "未判定",
                   "GB100-004": "未解决"}
    rep = tri_state_compare(annotations, predictions)
    assert rep["n"] == 5 and rep["kappa"] == 0.6875
    assert rep["ci95"] == (0.139663, 1.235337)
    assert rep["ci_note"] == "CI 仅供参考（n 小）"


def test_tri_state_compare_n30_no_note():
    """n=30（边界）→ 无 n 小注记；CI 数值手算核验
    （po=0.8、pe=0.36 → SE=0.4/(0.64·√30)=0.1141089，CI=（0.463847, 0.911153））。"""
    pat_a = ["已解决", "已解决", "未解决", "未判定", "已解决"]
    pat_b = ["已解决", "已解决", "未解决", "未判定", "未解决"]
    annotations = {f"GB100-{i:03d}": pat_a[i % 5] for i in range(30)}
    predictions = {f"GB100-{i:03d}": pat_b[i % 5] for i in range(30)}
    rep = tri_state_compare(annotations, predictions)
    assert rep["n"] == 30
    assert rep["ci_note"] is None
    assert rep["ci95"] == (0.463847, 0.911153)


def test_golden_report_suspended_ci_none(tmp_path):
    """空标注=全挂起：kappa=None 且 ci95=None（不填估计值，同 #8 挂起语义）。"""
    p = str(tmp_path / "g.csv")
    _write_csv(p, [["GB100-001", "我要退款", "", "", "", "", "", ""]])
    rep = golden_report(path=p)
    assert rep["status"] == "suspended"
    assert rep["kappa"] is None and rep["ci95"] is None


# ---------- 引用判定三态（T4，specs/m3-supplement S4：#10/#15 复冻依赖机制） ----------

def test_citation_compare_three_states():
    """三态构造小样本：correct（集合相等）/extra（多引用）/missing（缺引用，
    缺失优先于多余——引用不全=最严重态，detail 双列表如实并列）。"""
    truth = {"A": ["KB-1", "KB-2"], "B": ["KB-3"], "C": ["KB-4"]}
    predicted = {"A": ["KB-2", "KB-1"], "B": ["KB-3", "KB-9"], "C": ["KB-8"]}
    rep = citation_compare(truth, predicted)
    assert rep["n"] == 3
    assert rep["summary"] == {"correct": 1, "missing": 1, "extra": 1}
    by_id = {c["case_id"]: c for c in rep["cases"]}
    assert by_id["A"]["state"] == "correct"
    assert by_id["A"]["missing"] == [] and by_id["A"]["extra"] == []
    assert by_id["B"]["state"] == "extra" and by_id["B"]["extra"] == ["KB-9"]
    assert by_id["C"]["state"] == "missing"
    assert by_id["C"]["missing"] == ["KB-4"] and by_id["C"]["extra"] == ["KB-8"]


def test_citation_compare_unpredicted_case_counts_missing():
    """无预测输入的已标注 case → 视为引用全缺（missing），不静默跳过分母。"""
    rep = citation_compare({"A": ["KB-1"]}, {})
    assert rep["summary"] == {"correct": 0, "missing": 1, "extra": 0}
    assert rep["cases"][0]["missing"] == ["KB-1"]


def test_golden_report_citations_column_absent_suspended(tmp_path):
    """CSV 无 citations_truth 列（G-B100 v0.1 原表头）→ 引用判定挂起不判。"""
    p = str(tmp_path / "g.csv")
    _write_csv(p, [["GB100-001", "文本", "已解决", "", "", "", "", ""]])
    rep = golden_report(path=p, predictions={"GB100-001": "已解决"})
    assert rep["status"] == "ok"  # 三态比对不受影响
    assert rep["citations"]["status"] == "suspended"
    assert "citations_truth" in rep["citations"]["message"]


def test_golden_report_citations_ok_with_predictions(tmp_path):
    """真值列非空+引用预测 → 三态比对输出逐条+汇总。"""
    p = str(tmp_path / "g.csv")
    header = ["id", "session_text", "tri_state", "level_hit", "intent_truth",
              "billable", "adversarial_type", "note", "citations_truth"]
    rows = [
        ["GB100-001", "问题一", "已解决", "", "", "", "", "", "KB-1;KB-2"],
        ["GB100-002", "问题二", "已解决", "", "", "", "", "", "KB-3"],
    ]
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    rep = golden_report(
        path=p,
        predictions={"GB100-001": "已解决", "GB100-002": "已解决"},
        citation_predictions={"GB100-001": ["KB-1", "KB-2"],
                              "GB100-002": ["KB-3", "KB-9"]})
    assert rep["status"] == "ok"
    assert rep["citations"]["status"] == "ok"
    assert rep["citations"]["summary"] == {"correct": 1, "missing": 0, "extra": 1}
    assert rep["citations"]["annotated"] == 2


def test_golden_report_citations_missing_predictions(tmp_path):
    """真值列非空但无引用预测输入 → 如实报 missing_predictions（不编造）。"""
    p = str(tmp_path / "g.csv")
    header = ["id", "session_text", "tri_state", "level_hit", "intent_truth",
              "billable", "adversarial_type", "note", "citations_truth"]
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerow(["GB100-001", "问题一", "已解决", "", "", "", "", "", "KB-1"])
    rep = golden_report(path=p, predictions={"GB100-001": "已解决"})
    assert rep["status"] == "ok"
    assert rep["citations"]["status"] == "missing_predictions"


def test_golden_report_citations_partial_annotation_completes(tmp_path):
    """真值列部分标注 → 已标注子集比对（分母=已标注数，同 kappa 口径）。"""
    p = str(tmp_path / "g.csv")
    header = ["id", "session_text", "tri_state", "level_hit", "intent_truth",
              "billable", "adversarial_type", "note", "citations_truth"]
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerow(["GB100-001", "问题一", "已解决", "", "", "", "", "", "KB-1"])
        w.writerow(["GB100-002", "问题二", "已解决", "", "", "", "", "", ""])
    rep = golden_report(
        path=p,
        predictions={"GB100-001": "已解决", "GB100-002": "已解决"},
        citation_predictions={"GB100-001": ["KB-1"]})
    assert rep["citations"]["status"] == "ok"
    assert rep["citations"]["annotated"] == 1 and rep["citations"]["n"] == 1


# ---------- 加载与挂起 ----------

def test_default_golden_path_is_outside_repo():
    """默认路径指向仓库外私藏目录（E4：不进 demo 树）。"""
    p = default_golden_path()
    assert GOLDEN_FILENAME in p
    assert not os.path.normpath(p).startswith(os.path.normpath(REPO_ROOT))


def test_load_golden_missing_file(tmp_path):
    rep = golden_report(path=str(tmp_path / "none.csv"))
    assert rep["status"] == "missing"


def test_empty_annotation_suspended(tmp_path):
    """标注列空 → 挂起：无 kappa 数值、message=待标注（不造假）。"""
    p = str(tmp_path / "g.csv")
    _write_csv(p, [["GB100-001", "我要退款", "", "", "", "", "", ""],
                   ["GB100-002", "查询订单", "", "", "", "", "", ""]])
    rep = golden_report(path=p)
    assert rep["status"] == "suspended"
    assert rep["n"] == 2
    assert rep["kappa"] is None and "待标注" in rep["message"]


def test_full_annotation_comparison(tmp_path):
    """全标注 → 三态比对：n/一致率/kappa/分歧清单（带 case_id 定位）。"""
    p = str(tmp_path / "g.csv")
    rows = [["GB100-%03d" % i, "文本 %d" % i, t, "", "", "", "", ""]
            for i, t in enumerate(["已解决", "已解决", "未解决", "未判定", "已解决"])]
    _write_csv(p, rows)
    predictions = {"GB100-000": "已解决", "GB100-001": "已解决",
                   "GB100-002": "未解决", "GB100-003": "未判定",
                   "GB100-004": "未解决"}  # 末条分歧
    rep = golden_report(path=p, predictions=predictions)
    assert rep["status"] == "ok"
    assert rep["n"] == 5
    assert rep["agreement"] == 0.8
    assert rep["kappa"] is not None
    assert rep["mismatches"] == [{"case_id": "GB100-004", "expected": "已解决",
                                  "predicted": "未解决"}]


def test_tri_state_compare_requires_predictions_when_annotated(tmp_path):
    """有标注但缺预测 → 比对不可进行，如实报 missing_predictions（不编造）。"""
    p = str(tmp_path / "g.csv")
    _write_csv(p, [["GB100-001", "x", "已解决", "", "", "", "", ""]])
    rep = golden_report(path=p)
    assert rep["status"] == "missing_predictions"


# ---------- 三态映射 ----------

def test_map_status_to_tri_state():
    assert map_status_to_tri_state("resolved") == "已解决"
    assert map_status_to_tri_state("unresolved") == "未解决"
    assert map_status_to_tri_state("escalated") == "未判定"


# ---------- 标注进度 ----------

def test_annot_progress_counts():
    rows = [{"id": "a", "tri_state": "已解决"}, {"id": "b", "tri_state": ""},
            {"id": "c", "tri_state": None}]
    assert annot_progress(rows) == {"total": 3, "annotated": 1}


# ---------- run_eval --golden 接线 ----------

def test_run_eval_golden_flag_suspended_output(tmp_path):
    """--golden 模式：空标注 → 打印挂起口径、exit 0；无参调用口径零改动。"""
    p = str(tmp_path / "GB100_v0.1.csv")
    _write_csv(p, [["GB100-001", "我要退款", "", "", "", "", "", ""]])
    env = dict(os.environ, GOLDEN_PATH=str(tmp_path))
    r = subprocess.run([sys.executable, os.path.join("scripts", "run_eval.py"),
                        "--golden"], cwd=REPO_ROOT, capture_output=True, text=True,
                       env=env, timeout=120)
    assert r.returncode == 0, r.stdout[-500:] + r.stderr[-500:]
    assert "待标注" in r.stdout
    assert "挂起" in r.stdout


def test_run_eval_golden_missing_path_reports_suspended(tmp_path):
    """GOLDEN_PATH 缺文件 → 机制挂起输出（不崩、不假绿也不假红）。"""
    env = dict(os.environ, GOLDEN_PATH=str(tmp_path))
    r = subprocess.run([sys.executable, os.path.join("scripts", "run_eval.py"),
                        "--golden"], cwd=REPO_ROOT, capture_output=True, text=True,
                       env=env, timeout=120)
    assert r.returncode == 0
    assert "机制挂起" in r.stdout
