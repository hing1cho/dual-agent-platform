"""T07 行业黄金集 schema+消费测试（specs/a-m3-qa-eval S7/design §4；TDD 先写先红）。

- G-A60 schema 冻结 v0.1：CSV 七列 id,query_text,answerable,citations_truth,
  question_type,cost_layer,note（answerable∈{可答,应拒答}，空=未标注；
  citations_truth=分号分隔 doc_id，应拒答题留空；question_type∈{qa,inquiry}——
  A M3 只消费 qa 行；cost_layer=L1–L5 预留 A M4）；黄金集文件本体在仓库外私藏
  （E4），schema 冻结走本 spec；
- 挂起语义（#8 先例）：文件缺=missing（不假绿不假红）；标注列全空=suspended
  （kappa/引用判定挂起，不填估计值——不造假）；有标注缺预测=missing_predictions；
- 比对复用 base/eval/golden 纯函数（tri_state_compare/citation_compare/
  cohens_kappa 不重写）；A M3 只消费 qa 行（inquiry=A M4）；
- 措辞铁律（附件 D §5）：标注方式=同人隔时重标（协议随黄金集版本登记）；
- 私藏验收集 A10：仅指针登记，不进任何回归报告分母（标注指南同款私藏纪律）。
"""
import json
import os
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

from apps.factory import eval_golden  # noqa: E402  （T07a 红拍期 ImportError=自然红）

GA60_COLUMNS = ["id", "query_text", "answerable", "citations_truth",
                "question_type", "cost_layer", "note"]


def _write_csv(path, rows):
    import csv
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=GA60_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in GA60_COLUMNS})


def test_schema_columns_frozen():
    """S7：schema 七列冻结 v0.1（列名/顺序逐字）。"""
    assert eval_golden.GA60_COLUMNS == GA60_COLUMNS
    assert eval_golden.GA60_FILENAME == "GA60_v0.1.csv"


def test_missing_file_reports_missing(tmp_path):
    """S7/#8：文件缺=missing 挂起输出（不假绿不假红）。"""
    rep = eval_golden.golden_report(path=str(tmp_path / "nope.csv"))
    assert rep["status"] == "missing"
    assert "挂起" in rep["message"]


def test_default_path_env_precedence(tmp_path):
    """GA60_PATH env 优先（目录或文件），缺省=论证目录/golden/。"""
    assert eval_golden.default_golden_path(str(tmp_path)) == \
        str(tmp_path / eval_golden.GA60_FILENAME)
    assert eval_golden.DEFAULT_GOLDEN_DIR.endswith(os.path.join("golden"))


def test_empty_annotations_suspended(tmp_path):
    """S7：标注列全空=suspended（kappa/引用判定挂起，不填估计值）。"""
    p = tmp_path / "GA60_v0.1.csv"
    _write_csv(p, [{"id": "G-001", "query_text": "q1", "answerable": ""},
                   {"id": "G-002", "query_text": "q2", "answerable": ""}])
    rep = eval_golden.golden_report(path=str(p))
    assert rep["status"] == "suspended"
    assert rep["kappa"] is None and rep["ci95"] is None
    assert rep["n"] == 2 and rep["annotated"] == 0
    assert "不填估计值" in rep["message"]
    assert rep["citations"]["status"] == "suspended"


def test_annotated_tri_state_and_citation_compare(tmp_path):
    """S7：有标注=三态比对+引用判定（复用 base 纯函数同语义）+措辞在场。"""
    p = tmp_path / "GA60_v0.1.csv"
    _write_csv(p, [
        {"id": "G-001", "query_text": "q1", "answerable": "可答",
         "citations_truth": "KB-0-004", "question_type": "qa"},
        {"id": "G-002", "query_text": "q2", "answerable": "应拒答",
         "citations_truth": "", "question_type": "qa"},
    ])
    predictions = {"G-001": "resolved", "G-002": "unresolved"}
    cit_pred = {"G-001": ["KB-0-004"], "G-002": []}
    rep = eval_golden.golden_report(path=str(p), predictions=predictions,
                                    citation_predictions=cit_pred)
    assert rep["status"] == "ok"
    assert rep["annotated"] == 2 and rep["total"] == 2
    from base.eval.golden import cohens_kappa, tri_state_compare, STATUS_MAP
    tri = {k: STATUS_MAP[v] for k, v in predictions.items()}
    assert rep["kappa"] == cohens_kappa(["已解决", "未解决"],
                                        [tri["G-001"], tri["G-002"]])
    assert rep["agreement"] == 1.0
    assert rep["citations"]["status"] == "ok"
    # 引用判定分母=有真值 case（base citation_compare 口径——应拒答题
    # citations_truth 留空不入引用分母，复用不重写）
    assert rep["citations"]["annotated"] == 1
    assert rep["citations"]["summary"]["correct"] == 1
    text = eval_golden.format_report(rep)
    assert "同人隔时重标" in text  # 附件 D §5 措辞铁律
    assert "G-A60" in text  # 分母命名纪律


def test_inquiry_rows_skipped_for_am3(tmp_path):
    """S7：A M3 只消费 qa 行——inquiry 行跳过（A M4 CPQ），skipped 计数如实。"""
    p = tmp_path / "GA60_v0.1.csv"
    _write_csv(p, [
        {"id": "G-001", "query_text": "q1", "answerable": "可答",
         "citations_truth": "KB-0-004", "question_type": "qa"},
        {"id": "G-101", "query_text": "q2", "answerable": "可答",
         "citations_truth": "", "question_type": "inquiry", "cost_layer": "L2"},
    ])
    rep = eval_golden.golden_report(path=str(p),
                                    predictions={"G-001": "resolved"},
                                    citation_predictions={"G-001": ["KB-0-004"]})
    assert rep["status"] == "ok"
    assert rep["total"] == 2 and rep["skipped_inquiry"] == 1
    assert rep["n"] == 1  # 比对分母=qa 已标注行


def test_unknown_answerable_label_rejected(tmp_path):
    """标注列值域保护：非{可答,应拒答}的已标注行=ValueError（不静默归类）。"""
    p = tmp_path / "GA60_v0.1.csv"
    _write_csv(p, [{"id": "G-001", "query_text": "q1", "answerable": "随便"}])
    with pytest.raises(ValueError):
        eval_golden.golden_report(path=str(p),
                                  predictions={"G-001": "resolved"})


def test_missing_predictions_honest(tmp_path):
    """有标注缺预测=missing_predictions（如实挂起，不编造预测）。"""
    p = tmp_path / "GA60_v0.1.csv"
    _write_csv(p, [{"id": "G-001", "query_text": "q1", "answerable": "可答",
                    "citations_truth": "KB-0-004", "question_type": "qa"}])
    rep = eval_golden.golden_report(path=str(p))
    assert rep["status"] == "missing_predictions"
    assert rep["annotated"] == 1


def test_a10_pointer_registered():
    """S7：私藏验收集 A10 仅指针登记（不进任何回归报告分母）。"""
    assert "A10" in eval_golden.A10_POINTER
    assert "不进" in eval_golden.A10_POINTER and "分母" in eval_golden.A10_POINTER


def test_runner_golden_mode_missing_path(tmp_path, monkeypatch):
    """runner --golden：缺文件=missing 输出 rc=0（挂起不是失败，B run_eval 同款）。"""
    monkeypatch.setenv("GA60_PATH", str(tmp_path / "absent"))
    r = subprocess.run([sys.executable, "scripts/run_eval_factory.py", "--golden"],
                       cwd=REPO_ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "missing" in r.stdout or "挂起" in r.stdout


def test_runner_golden_mode_suspended(tmp_path, monkeypatch):
    """runner --golden：空标注=suspended 输出（不填估计值）。"""
    monkeypatch.setenv("GA60_PATH", str(tmp_path))
    _write_csv(tmp_path / "GA60_v0.1.csv",
               [{"id": "G-001", "query_text": "q1", "answerable": ""}])
    r = subprocess.run([sys.executable, "scripts/run_eval_factory.py", "--golden"],
                       cwd=REPO_ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "suspended" in r.stdout
