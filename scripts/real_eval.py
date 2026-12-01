#!/usr/bin/env python3
"""真人双标评测：κ 一致率 + 分母隔离检查（零网络，只读本地 CSV）。

- 输入两份独立标注 CSV（同一 case_id 集合），指定状态列名（tri_state / answer_state）
- 计算 Cohen's kappa、简单一致率、逐类别分布、分歧清单
- 分母隔离：case_id 必须 R- 前缀（真实集），出现 S-/G- 前缀立即拒绝
- 不写库、不联网、不改受保护脚本；输出报告到 stdout 或 --report

用法：
  .venv/bin/python scripts/real_eval.py \
    --a gold/annotator_a.csv --b gold/annotator_b.csv \
    --label-column tri_state --report reports/kappa_b.json
"""
import argparse
import csv
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from base.clock import now  # noqa: E402


def _read(path: str, label_column: str) -> dict:
    if not os.path.isfile(path):
        raise ValueError(f"标注文件不存在: {path}")
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "id" not in reader.fieldnames:
            raise ValueError(f"{path}: 缺 id 列")
        if label_column not in reader.fieldnames:
            raise ValueError(f"{path}: 缺标注列 {label_column!r}")
        rows = {}
        for i, row in enumerate(reader, 2):
            cid = (row.get("id") or "").strip()
            label = (row.get(label_column) or "").strip()
            if not cid or not label:
                raise ValueError(f"{path}:{i}: id 与 {label_column} 都不能为空")
            if not cid.startswith("R-"):
                raise ValueError(f"{path}:{i}: case_id {cid!r} 非真实集前缀 R-"
                                 "（分母隔离：禁止混入 S-/G-）")
            if cid in rows:
                raise ValueError(f"{path}:{i}: id 重复 {cid!r}")
            rows[cid] = label
    return rows


def kappa(a: dict, b: dict) -> dict:
    ids_a, ids_b = set(a), set(b)
    common = sorted(ids_a & ids_b)
    if not common:
        raise ValueError("两份标注无共同 case_id")
    only_a, only_b = sorted(ids_a - ids_b), sorted(ids_b - ids_a)
    n = len(common)
    agree = sum(1 for cid in common if a[cid] == b[cid])
    po = agree / n
    labels = sorted(set(a[cid] for cid in common) | set(b[cid] for cid in common))
    pe = sum((sum(1 for cid in common if a[cid] == lab) / n) *
             (sum(1 for cid in common if b[cid] == lab) / n) for lab in labels)
    k = (po - pe) / (1 - pe) if pe < 1 else 1.0
    return {
        "n": n, "agree": agree, "po": round(po, 6), "pe": round(pe, 6),
        "kappa": round(k, 6),
        "kappa_target_0_8": k >= 0.8,
        "only_in_a": only_a, "only_in_b": only_b,
        "disagreements": [{"id": cid, "a": a[cid], "b": b[cid]}
                          for cid in common if a[cid] != b[cid]],
        "distribution_a": {lab: sum(1 for cid in common if a[cid] == lab)
                           for lab in labels},
        "distribution_b": {lab: sum(1 for cid in common if b[cid] == lab)
                           for lab in labels},
        "generated_at": now().replace(microsecond=0).isoformat(),
        "denominator": "R- 真实集；与 S- 合成集、G- 黄金集分母隔离",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="真人双标 κ 评测")
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--label-column", default="tri_state",
                    help="tri_state（客服）或 answer_state（工厂）")
    ap.add_argument("--report", default=None)
    args = ap.parse_args()
    try:
        result = kappa(_read(args.a, args.label_column),
                       _read(args.b, args.label_column))
    except ValueError as exc:
        print(f"拒绝判分：{exc}", file=sys.stderr)
        return 2
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    if result["only_in_a"] or result["only_in_b"]:
        print("警告：两份标注 case_id 集合不一致，κ 仅按交集计算", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
