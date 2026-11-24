#!/usr/bin/env python3
"""#7 拒答置信度权重网格搜索（复冻批 T02，specs/refreeze-golden S3/D1；FR-A04）。

确定性零 RNG 的**离线函数级重放**：对 G-A60 冻结版 qa 48 题逐题调
search_factory（检索分一次计算缓存复用），按 30 组候选 (CONF_FLOOR, weights)
线性合成 CONF→判答出/拒答→与 answerable 标注比对→逐组三指标（带 n）。
不起服务、不调模型、零网络、零新依赖（铁律 9 规则替身，非模型判定）。

判据（先验固定，防过拟合；**不依结果调整**）：
- P1 误拒率=0 优先（全可答题零误拒才入候选集）；
- P2 拒答率最高（应拒答题中正确拒答比例）；
- P3 引用正确率最高（答出题引用集合==truth 集合比例）；
- P4 平手取现基线（0.55 / 0.45-0.35-0.20，保守不改胜过改）。
P1 无解（全组合误拒>0）→ 抛 P1NoSolution（停机上报，不填假优）。

关键等价性（D1）：CONF 只由三分量线性合成，检索分不随权重变→30 组合共享
同一检索缓存；三分量计算逐字复用 rag.py（BM25_NORM/tokenize/_chunk_text），
不自造第二套口径。答出判定与 rag_answer 同构：hits 非空 ∧ conf≥floor ∧
citations 非空；citation 正确性集合口径（base/eval/golden 同款）。

反向红（D1 自验证）：翻转 3 题 answerable 标注→指标变化→还原（先验红力度，
确认判据真在读标注）。产物 docs/eval/grid_search_conf-GA60.json/.md 双格式，
30 行逐组三指标带 n，sha256 双跑对拍=0（可复算硬要求）。

合成演示数据 · 规则替身（非模型判定）· 仅标准库+本仓依赖。
"""
import argparse
import csv
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from apps.factory.rag import (  # noqa: E402 —— 逐字复用 rag 评分常量与辅助
    BM25_NORM, CONF_FLOOR as BASE_FLOOR, CONF_WEIGHTS as BASE_WEIGHTS,
    _coverage_text as _chunk_text,  # P1 治本：覆盖度证据文本单一真源（含 title+metadata）
)
from apps.factory.search import search_factory  # noqa: E402
from base.knowledge.store import tokenize  # noqa: E402
from apps.factory.eval_golden import default_golden_path  # noqa: E402

# 先验网格（S3 固定，不依结果调整）
FLOOR_GRID = (0.50, 0.55, 0.60, 0.65, 0.70)
WEIGHT_GRID = ((0.45, 0.35, 0.20), (0.40, 0.40, 0.20), (0.50, 0.30, 0.20),
               (0.45, 0.30, 0.25), (0.40, 0.35, 0.25), (0.50, 0.35, 0.15))
BASELINE = (BASE_FLOOR, (BASE_WEIGHTS["retrieval"], BASE_WEIGHTS["coverage"],
                         BASE_WEIGHTS["hit"]))
FIXED_NOW = datetime(2026, 11, 24)  # 时钟注入（契约 §3，零本地钟直调）
TENANT = "factory_demo"
K = 5

ANSWERABLE_MAP = {"可答": "resolved", "应拒答": "unresolved"}


class P1NoSolution(Exception):
    """P1 无解：全部组合误拒率>0，不填假优（停机上报）。"""


def all_combinations() -> list:
    """30 组合（FLOOR×权重三元组），顺序稳定（先验固定）。"""
    return [(f, w) for f in FLOOR_GRID for w in WEIGHT_GRID]


def _three_components(conn, query: str, hits: list) -> tuple:
    """三分量逐字复用 rag._confidence（检索分/覆盖度/命中数信号）。

    覆盖度经 _chunk_text（=rag._coverage_text 单一真源，P1 治本含 title+metadata），
    与运行时评分同源——不自造第二套口径（D1）。
    """
    if not hits:
        return 0.0, 0.0, 0.0
    retrieval = min(1.0, max(0.0, -hits[0]["score"]) / BM25_NORM)
    text = _chunk_text(conn, hits[0]["doc_id"], hits[0]["version"],
                       hits[0]["seq"]) or ""
    tokens = list(dict.fromkeys(tokenize(query).split()))
    coverage = (sum(1 for t in tokens if t in text) / len(tokens)
                if tokens else 0.0)
    hit_signal = 1.0 if len(hits) >= 2 else 0.0
    return retrieval, coverage, hit_signal


def _truth_cits(row: dict) -> set:
    raw = (row.get("citations_truth") or "").strip()
    return {d.strip() for d in raw.split(";") if d.strip()}


def scan_golden(conn, path: str = None) -> list:
    """G-A60 qa 48 题各检索一次，缓存 id/query/expected/hits/三分量/truth。"""
    p = path or default_golden_path()
    rows = [r for r in csv.DictReader(open(p, encoding="utf-8-sig"))
            if (r.get("question_type") or "").strip() == "qa"]
    assert len(rows) == 48, f"G-A60 qa 应 48 行，实际 {len(rows)}"
    cached = []
    for r in rows:
        q = r["query_text"]
        hits = search_factory(conn, q, TENANT, FIXED_NOW, k=K)
        retrieval, coverage, hit_signal = _three_components(conn, q, hits)
        cached.append({
            "id": r["id"],
            "query": q,
            "expected_status": ANSWERABLE_MAP[(r.get("answerable") or "").strip()],
            "hits": hits,
            "retrieval": retrieval,
            "coverage": coverage,
            "hit_signal": hit_signal,
            "truth_cits": _truth_cits(r),
        })
    return cached


def metrics_from_results(results: list) -> dict:
    """三指标口径（eval_factory_metrics.compute_metrics 同构，分母带 n）。"""
    answerable = [r for r in results if r["expected_status"] == "resolved"]
    refused_expected = [r for r in results if r["expected_status"] == "unresolved"]
    answered = [r for r in answerable if r["refused"] is False]
    acc = (sum(1 for r in answered
               if set(r.get("citations") or []) == set(r["expected_citations"]))
           / len(answered)) if answered else 0.0
    ref = (sum(1 for r in refused_expected if r["refused"] is True)
           / len(refused_expected)) if refused_expected else None
    false_ref = (sum(1 for r in answerable if r["refused"] is True)
                 / len(answerable)) if answerable else 0.0
    return {"citation_accuracy": acc, "citation_n": len(answered),
            "refusal_rate": ref, "refusal_n": len(refused_expected),
            "false_refusal_rate": false_ref, "false_refusal_n": len(answerable)}


def _replay(cached: list, floor: float, weights: tuple, flip_ids=None) -> list:
    """按候选参数重放：CONF 合成→答出/拒答判定→逐题比对条目。"""
    wr, wc, wh = weights
    flip = set(flip_ids or [])
    results = []
    for i, c in enumerate(cached):
        hits = c["hits"]
        conf = round(wr * c["retrieval"] + wc * c["coverage"]
                     + wh * c["hit_signal"], 6) if hits else 0.0
        answered = bool(hits) and conf >= floor and bool(hits)
        # citations 非空判据：hits 非空即非空引用（rag._citations_from_hits top3）
        citation_ids = [h["doc_id"] for h in hits[:3]] if answered else []
        expected = c["expected_status"]
        if i in flip:  # 反向红：翻转该题标注
            expected = "unresolved" if expected == "resolved" else "resolved"
        results.append({
            "id": c["id"],
            "expected_status": expected,
            "refused": not answered,
            "citations": citation_ids,
            "expected_citations": sorted(c["truth_cits"]),
            "conf": conf,
        })
    return results


def evaluate_combo(cached: list, floor: float, weights: tuple) -> dict:
    return metrics_from_results(_replay(cached, floor, weights))


def evaluate_combo_flip(cached: list, floor: float, weights: tuple,
                        flip_ids: list) -> dict:
    """反向红：翻转指定题标注后重算（指标须变化，确认判据在读标注）。"""
    return metrics_from_results(_replay(cached, floor, weights, flip_ids))


def evaluate_grid(cached: list) -> list:
    """30 组合逐组三指标带 n（检索缓存复用，只重算 CONF 合成）。"""
    out = []
    for floor, weights in all_combinations():
        m = metrics_from_results(_replay(cached, floor, weights))
        out.append({"floor": floor, "weights": list(weights), **m})
    return out


def pick_best(grid: list) -> dict:
    """P1→P2→P3→P4 四判据（先验固定）；P1 无解抛 P1NoSolution。"""
    p1 = [r for r in grid if r["false_refusal_rate"] == 0]
    if not p1:
        raise P1NoSolution("全组合误拒率>0（P1 无解）——停机上报，不填假优")
    p2_max = max(r["refusal_rate"] for r in p1)
    p2 = [r for r in p1 if r["refusal_rate"] == p2_max]
    p3_max = max(r["citation_accuracy"] for r in p2)
    p3 = [r for r in p2 if r["citation_accuracy"] == p3_max]
    # P4 平手取现基线
    for r in p3:
        if (r["floor"], tuple(r["weights"])) == BASELINE:
            return r
    return p3[0]


def _fmt_pct(v):
    return "N/A" if v is None else f"{v:.2%}"


def _write_artifacts(grid: list, best, out_dir: str) -> tuple:
    """双产物（JSON+md）。best=None 表示 P1 无解——如实填哨兵，不填假优。"""
    os.makedirs(out_dir, exist_ok=True)
    p1_solved = best is not None
    best_block = (
        {"floor": best["floor"], "weights": best["weights"],
         "is_baseline": (best["floor"], tuple(best["weights"])) == BASELINE}
        if best else {"status": "P1_NO_SOLUTION", "floor": None, "weights": None,
                      "is_baseline": None,
                      "note": "全部组合误拒率>0（最小 8.33%）——停机上报，不填假优"}
    )
    data = {
        "schema": "grid_search_conf-GA60 v1（复冻批 T02；规则替身非模型判定）",
        "synthetic": True,
        "golden": "GA60_v0.1.csv（qa 48 行；Demo 口径/黄金集 n=48）",
        "grid_order_note": "FLOOR 升序×权重先验固定；判据 P1-P4 先验声明不依结果调整",
        "criteria": {"P1": "误拒率=0 优先", "P2": "拒答率最高",
                     "P3": "引用正确率最高", "P4": "平手取现基线 0.55/0.45-0.35-0.20"},
        "baseline": {"floor": BASELINE[0], "weights": list(BASELINE[1])},
        "best": best_block,
        "grid": grid,
    }
    jpath = os.path.join(out_dir, "grid_search_conf-GA60.json")
    mpath = os.path.join(out_dir, "grid_search_conf-GA60.md")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    best_line = (
        f"**最优组合**：FLOOR={best['floor']} 权重={best['weights']} "
        f"（{'=现基线，rag.py 零改动' if best_block['is_baseline'] else '≠基线，按授权改常量'}）"
        if best else
        "**P1 无解**：全部 30 组合误拒率>0（最小 8.33%）——按停止条件①停机上报，不填假优；rag.py 零改动。"
    )
    lines = [
        "# #7 置信度权重网格搜索结果（G-A60 qa 48 行）",
        "",
        "> 合成演示数据 · 规则替身（非模型判定）· Demo 口径/黄金集 n=48；frozen≠生产达标。",
        "> 判据先验固定：P1 误拒率=0 → P2 拒答率最高 → P3 引用正确率最高 → P4 平手取基线（0.55/0.45-0.35-0.20）。",
        "",
        best_line,
        "",
        "| # | FLOOR | 权重(检索/覆盖/命中) | 引用正确率(n=答出题) | 拒答率(n=应拒答题) | 误拒率(n=可答题) |",
        "|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(grid, 1):
        lines.append(
            f"| {i} | {r['floor']:.2f} | {'/'.join(f'{w:.2f}' for w in r['weights'])} "
            f"| {_fmt_pct(r['citation_accuracy'])} (n={r['citation_n']}) "
            f"| {_fmt_pct(r['refusal_rate'])} (n={r['refusal_n']}) "
            f"| {_fmt_pct(r['false_refusal_rate'])} (n={r['false_refusal_n']}) |")
    lines.append("")
    lines.append("> 分母纪律：引用=答出题数 / 拒答=应拒答题数 / 误拒=可答题数；G-A60 与 A-EVAL60 分母不互算。")
    with open(mpath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return jpath, mpath


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="#7 置信度网格搜索（G-A60 离线重放）")
    parser.add_argument("--out", default=os.path.join(REPO, "docs", "eval"),
                        help="产物目录（默认 docs/eval）")
    parser.add_argument("--golden", default=None, help="G-A60 CSV 路径（默认指针）")
    args = parser.parse_args(argv)

    db_path = os.path.join(REPO, "data", "tenants", "factory_demo.db")
    # 步骤 0 清场（与 run_eval_factory 同款）：先重建种子再导入评测语料，
    # 保证同进程多次调用/不同调用顺序下检索分一致（可复算 sha256 硬要求）。
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO, check=True, capture_output=True)
    from scripts.gen_factory_qa_eval import import_truth_corpus
    conn = sqlite3.connect(db_path)
    try:
        import_truth_corpus(conn, TENANT)  # 评测语料在位（与 runner 步骤 0 同函数）
        cached = scan_golden(conn, args.golden)
    finally:
        conn.close()
    grid = evaluate_grid(cached)
    try:
        best = pick_best(grid)  # P1 无解→P1NoSolution（不填假优）
    except P1NoSolution as e:
        best = None
    jpath, mpath = _write_artifacts(grid, best, args.out)
    print(f"网格 30 组合完成；30 行逐组三指标带 n 已落盘")
    if best is None:
        print("STOP 停止条件①：P1 无解（全部组合误拒率>0）——停机上报，不填假优；rag.py 零改动。")
        print(f"产物：{jpath} / {mpath}")
        print("合成演示数据 · 规则替身（非模型判定）· Demo 口径/黄金集 n=48；frozen≠生产达标。")
        return {"status": "P1_NO_SOLUTION", "grid": grid,
                "json": jpath, "md": mpath}
    # 反向红自验证（翻转前 3 题→指标变化）
    flipped = evaluate_combo_flip(cached, best["floor"], tuple(best["weights"]),
                                  flip_ids=[0, 1, 2])
    base = metrics_from_results(_replay(cached, best["floor"], tuple(best["weights"])))
    red_ok = flipped != base
    print(f"最优 FLOOR={best['floor']} 权重={best['weights']} "
          f"{'=基线' if (best['floor'], tuple(best['weights'])) == BASELINE else '≠基线'}")
    print(f"反向红（翻转 3 题标注→指标变化）={'PASS' if red_ok else 'FAIL'}")
    print(f"产物：{jpath} / {mpath}")
    print("合成演示数据 · 规则替身（非模型判定）· Demo 口径/黄金集 n=48；frozen≠生产达标。")
    if not red_ok:
        sys.exit(1)
    return {"status": "OK", "best": best, "grid": grid, "json": jpath, "md": mpath}


if __name__ == "__main__":
    _result = main()
    if _result["status"] == "P1_NO_SOLUTION":
        sys.exit(2)  # 停机信号：P1 无解，不填假优

