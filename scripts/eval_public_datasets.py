#!/usr/bin/env python3
"""公开数据集离线评测（零网络，只读本地数据）。

- --dataset cwru：CWRU 142 题轴承故障诊断，最近邻基线（RMS+峭度），输出准确率与混淆矩阵
- --dataset ecom：ModelScope 电商客服 200 题，检索召回基线（FAQ 库命中率）

诚实边界：评测集为公开数据集派生、合成 QA；非真实企业生产流量。
不联网、不写库、不改受保护文件。
"""
import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def eval_cwru() -> dict:
    feats = json.load(open(os.path.join(ROOT, "data/datasets/cwru_features.json"),
                           encoding="utf-8"))
    cases = json.load(open(os.path.join(ROOT, "data/eval/real_cwru_eval.json"),
                           encoding="utf-8"))["cases"]
    train = [f for f in feats if f["split"] == "train"]

    def predict(q):
        rms = float(re.search(r"RMS=([\d.]+)", q).group(1))
        kurt = float(re.search(r"峭度=([-\d.]+)", q).group(1))
        best, bd = None, 1e9
        for t in train:
            d = ((t["rms"] - rms) / max(0.01, rms)) ** 2 + \
                ((t["kurtosis"] - kurt) / max(1, abs(kurt))) ** 2
            if d < bd:
                bd, best = d, t
        return best["fault_type"] if best else "未知"

    cm = collections.Counter()
    for c in cases:
        cm[(c["answer"], predict(c["question"]))] += 1
    correct = sum(n for (g, p), n in cm.items() if g == p)
    return {"dataset": "CWRU-142（公开数据集派生，合成 QA）",
            "method": "最近邻基线（RMS + 峭度，train 集参考）",
            "total": len(cases), "correct": correct,
            "accuracy": round(correct / len(cases), 4),
            "confusion": [{"truth": g, "pred": p, "n": n}
                          for (g, p), n in cm.most_common()]}


def eval_ecom() -> dict:
    cases = json.load(open(os.path.join(ROOT, "data/eval/real_ecom_eval.json"),
                           encoding="utf-8"))["cases"]
    import sqlite3
    from base.knowledge.search import search
    db = sqlite3.connect(os.path.join(ROOT, "data/tenants/retail_demo_1.db"))
    hits = 0
    scores = []
    try:
        for c in cases:
            results = search(db, c["question"], k=3)
            scores.append(len(results))
            if results:
                hits += 1
    finally:
        db.close()
    return {"dataset": "ECOM-200（ModelScope 公开电商客服，合成 QA）",
            "method": "FAQ 库 FTS5 检索召回（k=3）",
            "total": len(cases), "with_hits": hits,
            "hit_rate": round(hits / len(cases), 4),
            "avg_hits": round(sum(scores) / len(scores), 3),
            "note": "召回率≠答案正确率；真实答案质量需人工标注后按 κ 协议判分"}


def main() -> int:
    ap = argparse.ArgumentParser(description="公开数据集离线评测")
    ap.add_argument("--dataset", choices=("cwru", "ecom"), required=True)
    args = ap.parse_args()
    result = eval_cwru() if args.dataset == "cwru" else eval_ecom()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
