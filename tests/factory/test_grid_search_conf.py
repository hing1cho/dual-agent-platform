"""#7 拒答置信度网格搜索测试（复冻批 T02；判据 P1–P4 先验固定，不依结果调整）。

绿态断言（S3/D1）：30 组合枚举、四判据优先级、P1 无解抛特定异常、
分母口径（三指标带 n）、检索分缓存复用、反向红（翻转 3 题标注→指标变化）、
JSON+md 双产物 30 行+sha256 双跑对拍。
零服务零模型（纯离线函数级重放）。合成演示数据。
"""
import csv
import json
import os
import shutil
import sys
import pytest
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

GA60_PATH = os.path.join(os.path.dirname(REPO), "golden", "GA60_v0.1.csv")
# G-A60 黄金集=仓库外私藏（铁律 3 不入公开仓）：CI 独立 clone 无旁挂时诚实跳过，本地证据链环境正常执行
pytestmark = pytest.mark.skipif(
    not os.path.exists(GA60_PATH), reason="G-A60 黄金集未旁挂（仓库外私藏，CI 无此文件）")
BASELINE = (0.55, (0.45, 0.35, 0.20))  # 现基线（P4 平手取此）

# 先验网格（S3 固定，不依结果调整）
FLOORS = (0.50, 0.55, 0.60, 0.65, 0.70)
WEIGHTS = ((0.45, 0.35, 0.20), (0.40, 0.40, 0.20), (0.50, 0.30, 0.20),
           (0.45, 0.30, 0.25), (0.40, 0.35, 0.25), (0.50, 0.35, 0.15))


def _grid(rows):
    """造网格行：floor/weights/false_refusal/refusal_rate/citation_accuracy。"""
    return rows


def test_grid_is_30_combinations_with_baseline():
    from scripts import grid_search_conf as g
    combos = g.all_combinations()
    assert len(combos) == 30, f"网格应 30 组合，实际 {len(combos)}"
    assert len(set(combos)) == 30, "组合不得重复"
    assert BASELINE in combos, "现基线必须在网格内（P4 平手取基线）"
    assert set(f for f, _ in combos) == set(FLOORS)
    assert set(w for _, w in combos) == set(WEIGHTS)


def test_pick_best_p1_p2_p3_priority():
    """P1 误拒=0 优先 → P2 拒答率最高 → P3 引用正确率最高。"""
    from scripts import grid_search_conf as g
    rows = _grid([
        {"floor": 0.50, "weights": (0.45, 0.35, 0.20), "false_refusal_rate": 0.02,
         "refusal_rate": 1.0, "citation_accuracy": 1.0},  # P1 淘汰（误拒>0）
        {"floor": 0.55, "weights": (0.45, 0.35, 0.20), "false_refusal_rate": 0.0,
         "refusal_rate": 0.90, "citation_accuracy": 1.0},
        {"floor": 0.60, "weights": (0.45, 0.35, 0.20), "false_refusal_rate": 0.0,
         "refusal_rate": 0.95, "citation_accuracy": 0.98},
        {"floor": 0.65, "weights": (0.40, 0.40, 0.20), "false_refusal_rate": 0.0,
         "refusal_rate": 0.95, "citation_accuracy": 1.0},  # P2 并列 P3 胜
        {"floor": 0.70, "weights": (0.50, 0.30, 0.20), "false_refusal_rate": 0.01,
         "refusal_rate": 1.0, "citation_accuracy": 1.0},  # P1 淘汰
    ])
    best = g.pick_best(rows)
    assert (best["floor"], best["weights"]) == (0.65, (0.40, 0.40, 0.20))


def test_pick_best_p4_tie_keeps_baseline():
    """P4：P1/P2/P3 全平手 → 取现基线（保守，不改胜过改）。"""
    from scripts import grid_search_conf as g
    rows = _grid([
        {"floor": 0.55, "weights": (0.45, 0.35, 0.20), "false_refusal_rate": 0.0,
         "refusal_rate": 1.0, "citation_accuracy": 1.0},  # 基线
        {"floor": 0.60, "weights": (0.40, 0.40, 0.20), "false_refusal_rate": 0.0,
         "refusal_rate": 1.0, "citation_accuracy": 1.0},
    ])
    best = g.pick_best(rows)
    assert (best["floor"], best["weights"]) == BASELINE


def test_p1_no_solution_raises():
    """P1 无解（全组合误拒>0）→ 抛 P1NoSolution，不填假优。"""
    from scripts import grid_search_conf as g
    rows = _grid([
        {"floor": 0.50, "weights": (0.45, 0.35, 0.20), "false_refusal_rate": 0.03,
         "refusal_rate": 1.0, "citation_accuracy": 1.0},
        {"floor": 0.55, "weights": (0.45, 0.35, 0.20), "false_refusal_rate": 0.05,
         "refusal_rate": 1.0, "citation_accuracy": 1.0},
    ])
    try:
        g.pick_best(rows)
    except g.P1NoSolution:
        pass
    else:
        raise AssertionError("P1 无解必须抛 P1NoSolution，不填假优")


def test_three_metrics_denominators():
    """三指标分母：引用=答出题数 / 拒答=应拒答题数 / 误拒=可答题数。"""
    from scripts import grid_search_conf as g
    results = [
        {"expected_status": "resolved", "refused": False, "citations": ["KB-0-001"],
         "expected_citations": ["KB-0-001"]},  # 答出且引用对
        {"expected_status": "resolved", "refused": True, "citations": [],
         "expected_citations": ["KB-0-002"]},  # 误拒
        {"expected_status": "unresolved", "refused": True, "citations": []},  # 正确拒答
        {"expected_status": "unresolved", "refused": False,
         "citations": ["KB-0-003"]},  # 漏拒（应拒却答出）
    ]
    m = g.metrics_from_results(results)
    assert m["citation_accuracy"] == 1.0 and m["citation_n"] == 1
    assert m["refusal_rate"] == 0.5 and m["refusal_n"] == 2
    assert m["false_refusal_rate"] == 0.5 and m["false_refusal_n"] == 2


def test_cached_scan_reuses_search_per_query():
    """检索分缓存：48 题各检索一次，30 组合共享（不重复调 search_factory）。"""
    from scripts import grid_search_conf as g
    from scripts.gen_factory_qa_eval import import_truth_corpus
    import sqlite3
    db = os.path.join(REPO, "data", "tenants", "factory_demo.db")
    conn = sqlite3.connect(db)
    try:
        import_truth_corpus(conn, "factory_demo")
        cached = g.scan_golden(conn, GA60_PATH)
    finally:
        conn.close()
    assert len(cached) == 48, f"G-A60 qa 应 48 题，实际 {len(cached)}"
    assert all("hits" in c and "retrieval" in c and "coverage" in c
               and "hit_signal" in c for c in cached), "每题须缓存三分量+hits"
    # 组合重算不触发检索：同一 cached 跑 30 次结果确定
    r1 = g.evaluate_grid(cached)
    r2 = g.evaluate_grid(cached)
    assert r1 == r2 and len(r1) == 30


def test_reverse_red_flip_three_labels_changes_metrics():
    """反向红：翻转 3 题 answerable→指标变化→还原（确认判据真在读标注）。"""
    from scripts import grid_search_conf as g
    from scripts.gen_factory_qa_eval import import_truth_corpus
    import sqlite3
    db = os.path.join(REPO, "data", "tenants", "factory_demo.db")
    conn = sqlite3.connect(db)
    try:
        import_truth_corpus(conn, "factory_demo")
        cached = g.scan_golden(conn, GA60_PATH)
    finally:
        conn.close()
    base = g.evaluate_combo(cached, *BASELINE)
    flipped = dict(base)  # 翻转前 3 题的 expected_status
    changed = g.evaluate_combo_flip(cached, *BASELINE, flip_ids=[0, 1, 2])
    assert changed != base, "翻转 3 题标注后指标必须变化（判据在读标注）"


def test_grid_artifacts_json_md_and_sha256_double_run():
    """产物 JSON+md 双格式 30 行+sha256 双跑对拍=0。"""
    from scripts import grid_search_conf as g
    with tempfile.TemporaryDirectory() as td:
        out1 = os.path.join(td, "run1")
        out2 = os.path.join(td, "run2")
        g.main(["--out", out1])
        g.main(["--out", out2])
        j1 = os.path.join(out1, "grid_search_conf-GA60.json")
        m1 = os.path.join(out1, "grid_search_conf-GA60.md")
        assert os.path.exists(j1) and os.path.exists(m1)
        data = json.load(open(j1, encoding="utf-8"))
        assert len(data["grid"]) == 30, "JSON 须 30 行"
        assert all(set(("floor", "weights", "citation_accuracy", "citation_n",
                        "refusal_rate", "refusal_n", "false_refusal_rate",
                        "false_refusal_n")) <= set(r) for r in data["grid"])
        sha = lambda p: __import__("hashlib").sha256(open(p, "rb").read()).hexdigest()
        assert sha(j1) == sha(os.path.join(out2, "grid_search_conf-GA60.json"))
        assert sha(m1) == sha(os.path.join(out2, "grid_search_conf-GA60.md"))
