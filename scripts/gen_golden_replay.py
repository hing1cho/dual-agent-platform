#!/usr/bin/env python3
"""G-A60 函数级重放 predictions 生成（复冻批 T04 实测路径，S4/D2）。

复用 grid_search_conf 的检索缓存 + 最优基线 combo（0.55/0.45-0.35-0.20），
逐题产出 {id, answerable, predicted_status, citations} → docs/eval/
golden_replay-GA60.json，供 compute_roi(golden_results_path=...) 出数与
accept_a4_2 检查⑧两态断言消费。

确定性零 RNG：步骤 0 重建种子+导入评测语料（与 runner/网格同款），检索分缓存
复用；两次运行 sha256 全等（可复算硬要求）。纯函数级重放——不起服务、不调模型、
零网络、零新依赖（铁律 9 规则替身）。合成演示数据 · Demo 口径/黄金集 n=48；
frozen≠生产达标。
"""
import json
import os
import sqlite3
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from scripts import grid_search_conf as grid  # noqa: E402
from scripts.gen_factory_qa_eval import import_truth_corpus  # noqa: E402

TENANT = grid.TENANT


def build_replay(cached: list, floor=None, weights=None) -> dict:
    """按基线 combo 逐题产出 predictions（与网格评分同源）。"""
    floor = floor if floor is not None else grid.BASELINE[0]
    weights = weights or grid.BASELINE[1]
    results = grid._replay(cached, floor, tuple(weights))
    out = []
    for r in results:
        answered = r["refused"] is False
        # 标注回读：从 G-A60 qa 行取 answerable（缓存的 expected_status 反向映射）
        ans = "可答" if r["expected_status"] == "resolved" else "应拒答"
        out.append({
            "id": r["id"],
            "answerable": ans,
            "predicted_status": "resolved" if answered else "unresolved",
            "citations": r["citations"] if answered else [],
        })
    return {
        "golden": "GA60_v0.1.csv（qa 48 行；Demo 口径/黄金集 n=48）",
        "synthetic": True,
        "source": "G-A60 replay（函数级重放，rag 评分同源；FLOOR={:.2f} 权重={}）".format(
            floor, list(weights)),
        "results": out,
    }


def main(argv=None) -> dict:
    db_path = os.path.join(REPO, "data", "tenants", "factory_demo.db")
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO, check=True, capture_output=True)
    conn = sqlite3.connect(db_path)
    try:
        import_truth_corpus(conn, TENANT)
        cached = grid.scan_golden(conn)
    finally:
        conn.close()
    payload = build_replay(cached)
    out_path = os.path.join(REPO, "docs", "eval", "golden_replay-GA60.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    qa = [r for r in payload["results"] if r["answerable"] == "可答"]
    hit = sum(1 for r in qa
              if r["predicted_status"] == "resolved" and r["citations"])
    print(f"G-A60 replay 产物：{out_path}（qa 可答 n={len(qa)}，命中 {hit}）")
    print("合成演示数据 · 规则替身（非模型判定）· Demo 口径/黄金集 n=48；frozen≠生产达标。")
    return {"path": out_path, "qa_n": len(qa), "hit": hit}


if __name__ == "__main__":
    main()
