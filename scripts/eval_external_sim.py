#!/usr/bin/env python3
"""评测外部公开真实数据生产仿真包。

默认零网络。输出是数据质量门禁 + 最近邻筛选基线，不作为 demo agent 准确率。
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "external_sim"
REPORT = ROOT / "reports" / "external_real_sim_evaluation.json"
K_NEIGHBORS = 5
BUILD_DATE = "2026-12-01"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def service_quality(payload: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    cases = payload["cases"]
    expected_hash = manifest["sources"]["online_retail"]["sha256"]
    source_hashes = {case["source"].get("sha256") for case in cases}
    answers = []
    for case in cases:
        kind = case["kind"]
        evidence = case["evidence"]
        truth = case["answer_truth"]
        if kind == "cancellation_invoice":
            ok = bool(evidence.get("is_cancellation")) and truth.startswith("取消单")
        elif kind == "unit_price":
            match = re.search(r"£([0-9]+\.[0-9]{2})", truth)
            ok = bool(match) and abs(float(match.group(1)) - float(evidence["unit_price"])) < 0.011
        elif kind == "invoice_total":
            match = re.search(r"£([0-9]+\.[0-9]{2})", truth)
            ok = bool(match) and abs(float(match.group(1)) - float(evidence["total_amount"])) < 0.011
        else:
            ok = False
        answers.append(ok)

    return {
        "case_count": len(cases),
        "unique_case_ids": len({case["case_id"] for case in cases}),
        "unique_questions": len({case["question"] for case in cases}),
        "kind_distribution": dict(Counter(case["kind"] for case in cases)),
        "all_have_source_rows": all(bool(case.get("source_row_numbers")) for case in cases),
        "all_source_hashes_match_manifest": source_hashes == {expected_hash},
        "traceable_truth_rate": round(sum(answers) / len(answers), 4) if answers else 0.0,
        "denominator": "R-",
        "metric_scope": "数据质量门禁；不是客服 agent 准确率",
    }


def standardize(train_vectors: list[list[float]]) -> tuple[list[float], list[float]]:
    n = len(train_vectors)
    dim = len(train_vectors[0])
    means = [sum(row[j] for row in train_vectors) / n for j in range(dim)]
    stds = []
    for j in range(dim):
        var = sum((row[j] - means[j]) ** 2 for row in train_vectors) / n
        stds.append(math.sqrt(var) if var > 1e-12 else 1.0)
    return means, stds


def weighted_knn_predict(
    vector: list[float],
    train_vectors: list[list[float]],
    train_labels: list[str],
    means: list[float],
    stds: list[float],
    k: int = K_NEIGHBORS,
) -> str:
    target = [(value - means[j]) / stds[j] for j, value in enumerate(vector)]
    distances: list[tuple[float, str]] = []
    for row, label in zip(train_vectors, train_labels):
        normalized = [(value - means[j]) / stds[j] for j, value in enumerate(row)]
        dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(target, normalized)))
        distances.append((dist, label))
    distances.sort(key=lambda item: item[0])
    scores = {"pass": 0.0, "fail": 0.0}
    for dist, label in distances[:k]:
        scores[label] += 1.0 / (dist + 1e-6)
    return "fail" if scores["fail"] > scores["pass"] else "pass"


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return ordered[low]
    return ordered[low] * (high - pos) + ordered[high] * (pos - low)


def distance(vector: list[float], centroid: list[float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(vector, centroid)))


def normalize(vector: list[float], means: list[float], stds: list[float]) -> list[float]:
    return [(value - means[j]) / stds[j] for j, value in enumerate(vector)]


def secom_baseline(
    eval_payload: dict[str, Any], train_payload: dict[str, Any], manifest: dict[str, Any]
) -> dict[str, Any]:
    cases = eval_payload["cases"]
    records = train_payload["records"]
    expected_hash = manifest["sources"]["secom"]["sha256"]
    source_hashes = {case["source"].get("sha256") for case in cases}
    train_vectors = [record["features"] for record in records]
    train_labels = [record["label"] for record in records]
    means, stds = standardize(train_vectors)

    actual: list[str] = []
    predicted: list[str] = []
    for case in cases:
        actual.append("fail" if case["evidence"]["label"] == "fail" else "pass")
        predicted.append(
            weighted_knn_predict(
                case["evidence"]["selected_values"], train_vectors, train_labels, means, stds
            )
        )

    tp = sum(1 for a, p in zip(actual, predicted) if a == "fail" and p == "fail")
    fp = sum(1 for a, p in zip(actual, predicted) if a == "pass" and p == "fail")
    tn = sum(1 for a, p in zip(actual, predicted) if a == "pass" and p == "pass")
    fn = sum(1 for a, p in zip(actual, predicted) if a == "fail" and p == "pass")
    total = len(actual)
    pass_count = actual.count("pass")
    fail_count = actual.count("fail")

    def safe_div(numerator: int, denominator: int) -> float:
        return round(numerator / denominator, 4) if denominator else 0.0

    metrics = {
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "accuracy": safe_div(tp + tn, total),
        "fail_recall": safe_div(tp, fail_count),
        "fail_precision": safe_div(tp, tp + fp),
        "pass_recall": safe_div(tn, pass_count),
        "balanced_accuracy": round((safe_div(tp, fail_count) + safe_div(tn, pass_count)) / 2, 4),
        "flagged_rate": safe_div(tp + fp, total),
    }
    majority = {
        "strategy": "always_pass",
        "accuracy": safe_div(pass_count, total),
        "fail_recall": 0.0,
        "flagged_rate": 0.0,
    }

    pass_norm = [
        normalize(row, means, stds) for row, label in zip(train_vectors, train_labels) if label == "pass"
    ]
    centroid = [sum(row[j] for row in pass_norm) / len(pass_norm) for j in range(len(pass_norm[0]))]
    train_pass_distances = [distance(row, centroid) for row in pass_norm]
    threshold = percentile(train_pass_distances, 0.95)
    screen_predicted: list[str] = []
    for case in cases:
        vector = normalize(case["evidence"]["selected_values"], means, stds)
        screen_predicted.append("fail" if distance(vector, centroid) > threshold else "pass")
    s_tp = sum(1 for a, p in zip(actual, screen_predicted) if a == "fail" and p == "fail")
    s_fp = sum(1 for a, p in zip(actual, screen_predicted) if a == "pass" and p == "fail")
    s_tn = sum(1 for a, p in zip(actual, screen_predicted) if a == "pass" and p == "pass")
    s_fn = sum(1 for a, p in zip(actual, screen_predicted) if a == "fail" and p == "pass")
    screening = {
        "strategy": "distance_to_pass_centroid_p95_train_only",
        "threshold": round(threshold, 4),
        "confusion_matrix": {"tp": s_tp, "fp": s_fp, "tn": s_tn, "fn": s_fn},
        "accuracy": safe_div(s_tp + s_tn, total),
        "fail_recall": safe_div(s_tp, fail_count),
        "fail_precision": safe_div(s_tp, s_tp + s_fp),
        "pass_recall": safe_div(s_tn, pass_count),
        "balanced_accuracy": round((safe_div(s_tp, fail_count) + safe_div(s_tn, pass_count)) / 2, 4),
        "flagged_rate": safe_div(s_tp + s_fp, total),
    }

    train_row_indices = {record["row_index"] for record in records}
    eval_row_indices = {case["evidence"]["row_index"] for case in cases}
    return {
        "case_count": total,
        "train_record_count": len(records),
        "label_distribution": {"pass": pass_count, "fail": fail_count},
        "unique_case_ids": len({case["case_id"] for case in cases}),
        "no_train_eval_row_overlap": train_row_indices.isdisjoint(eval_row_indices),
        "all_source_hashes_match_manifest": source_hashes == {expected_hash},
        "selected_feature_columns": manifest["outputs"]["secom_eval"]["meta"]["selected_feature_columns"],
        "knn_k": K_NEIGHBORS,
        "knn_screening_baseline": metrics,
        "distance_screening_baseline": screening,
        "majority_baseline": majority,
        "denominator": "R-",
        "metric_scope": "最近邻筛选基线；不是 demo 工厂 agent 准确率，也不是产线放行规则",
    }


def main() -> None:
    manifest = load_json(DATA / "manifest.json")
    retail_payload = load_json(DATA / "r_uciretail_service_200.json")
    secom_eval_payload = load_json(DATA / "r_secom_factory_eval_160.json")
    secom_train_payload = load_json(DATA / "r_secom_factory_train.json")

    expected_files = {
        "data/external_sim/r_uciretail_service_200.json": "r_uciretail_service_200.json",
        "data/external_sim/r_secom_factory_eval_160.json": "r_secom_factory_eval_160.json",
        "data/external_sim/r_secom_factory_train.json": "r_secom_factory_train.json",
    }
    for rel, _ in expected_files.items():
        if not (ROOT / rel).exists():
            raise FileNotFoundError(rel)

    result = {
        "name": "外部公开真实数据生产仿真评测报告",
        "generated_at": BUILD_DATE,
        "evaluator": "scripts/eval_external_sim.py",
        "classification": "public_real_derived",
        "boundary": [
            "公开真实数据派生，不等于线上生产流量",
            "客服侧指标是数据质量门禁，不是 agent 准确率",
            "工厂侧指标是最近邻筛选基线，不是产线放行规则",
            "R- 分母独立，不与 S-/G- 混用",
        ],
        "source_hashes": {
            name: {
                "recomputed": sha256(ROOT / source["file"]),
                "manifest": source["sha256"],
                "match": sha256(ROOT / source["file"]) == source["sha256"],
            }
            for name, source in manifest["sources"].items()
        },
        "service": service_quality(retail_payload, manifest),
        "factory": secom_baseline(secom_eval_payload, secom_train_payload, manifest),
    }

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
