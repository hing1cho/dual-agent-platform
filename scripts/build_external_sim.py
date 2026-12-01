#!/usr/bin/env python3
"""从外部公开真实数据生成生产仿真验证用例。

默认零网络：只读取 data/external_sim/raw/ 下已下载的原始文件。
输出全部标记 R- 分母；问题模板为仿真，答案为原始字段真值派生。
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "external_sim" / "raw"
OUT = ROOT / "data" / "external_sim"
SEED = 20261201
BUILD_DATE = "2026-12-01"

UCI_RETAIL_SOURCE = {
    "type": "public",
    "name": "UCI Online Retail (Dataset 352)",
    "url": "https://archive.ics.uci.edu/dataset/352/online-retail",
    "mirror": "github.com/eaintkyawthmu/UCI_Online_Retail_Dataset_Cleaned_Version @ f2ce9cf",
    "license": "CC BY 4.0",
    "file": "data/external_sim/raw/Online_Retail.xlsx",
    "rows": 541909,
    "note": "真实英国非门店零售交易；问题模板为仿真，答案为字段真值派生；非真实客服会话",
}

UCI_SECOM_SOURCE = {
    "type": "public",
    "name": "UCI SECOM (Dataset 179)",
    "url": "https://archive.ics.uci.edu/dataset/179",
    "license": "CC BY 4.0",
    "file": "data/external_sim/raw/secom.zip",
    "rows": 1567,
    "features": 590,
    "note": "真实半导体制造批次传感数据与 pass/fail 标签；问题模板为仿真，非 fab 生产流量",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def mask_invoice(invoice: Any) -> str:
    digest = hashlib.sha256(f"{invoice}|{SEED}".encode("utf-8")).hexdigest()[:10].upper()
    return f"INV-UCIR-{digest}"


def mask_description(description: str) -> str:
    text = " ".join(str(description).split())
    return text[:120]


def build_retail_cases() -> list[dict[str, Any]]:
    xlsx = RAW / "Online_Retail.xlsx"
    wb = load_workbook(xlsx, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]

    invoices: dict[str, dict[str, Any]] = {}
    price_pool: list[tuple[str, float, int]] = []
    seen_price = 0
    rng = random.Random(SEED)

    for row_no, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        invoice, stock, description, quantity, _date, unit_price, _customer, country = row[:8]
        if invoice is None:
            continue
        invoice_key = str(invoice)
        stat = invoices.setdefault(
            invoice_key,
            {
                "count": 0,
                "amount": 0.0,
                "qty": 0,
                "cancel": str(invoice_key).upper().startswith("C"),
                "descriptions": Counter(),
                "rows": [],
                "country": country,
            },
        )
        qty = float(quantity or 0)
        price = float(unit_price or 0)
        stat["count"] += 1
        stat["amount"] += qty * price
        stat["qty"] += int(qty)
        stat["rows"].append(row_no)
        if description:
            stat["descriptions"][str(description)] += 1

        if description and price > 0:
            candidate = (mask_description(str(description)), price, row_no)
            seen_price += 1
            if len(price_pool) < 5000:
                price_pool.append(candidate)
            else:
                idx = rng.randrange(seen_price)
                if idx < len(price_pool):
                    price_pool[idx] = candidate

    wb.close()

    source = dict(UCI_RETAIL_SOURCE)
    source["sha256"] = sha256(xlsx)
    cases: list[dict[str, Any]] = []

    cancellation_keys = [k for k, v in invoices.items() if v["cancel"] and v["descriptions"]]
    for invoice_key in sorted(rng.sample(cancellation_keys, min(60, len(cancellation_keys)))):
        stat = invoices[invoice_key]
        top = "、".join(name[:40] for name, _ in stat["descriptions"].most_common(3))
        cases.append(
            {
                "case_id": f"R-UCIR-C-{len(cases) + 1:03d}",
                "kind": "cancellation_invoice",
                "question": f"客户询问订单 {mask_invoice(invoice_key)} 是否为取消单。请根据交易底表给出结论，并说明商品行数与主要商品。",
                "answer_truth": f"取消单；商品行数 {stat['count']}；主要商品：{top}",
                "evidence": {
                    "invoice_mask": mask_invoice(invoice_key),
                    "is_cancellation": True,
                    "line_count": stat["count"],
                    "top_descriptions": [name for name, _ in stat["descriptions"].most_common(3)],
                    "country": stat["country"],
                },
                "source_row_numbers": stat["rows"][:20],
                "denominator": "R-",
                "source": source,
            }
        )

    dedup_prices: dict[tuple[str, float], tuple[str, float, int]] = {}
    for desc, price, row_no in price_pool:
        dedup_prices.setdefault((desc, round(price, 2)), (desc, price, row_no))
    price_candidates = list(dedup_prices.values())
    for desc, price, row_no in rng.sample(price_candidates, min(70, len(price_candidates))):
        cases.append(
            {
                "case_id": f"R-UCIR-P-{len(cases) + 1:03d}",
                "kind": "unit_price",
                "question": f"交易行 {row_no} 中商品“{desc}”在交易底表中的销售单价是多少？",
                "answer_truth": f"£{price:.2f}",
                "evidence": {"description": desc, "unit_price": round(price, 4)},
                "source_row_numbers": [row_no],
                "denominator": "R-",
                "source": source,
            }
        )

    total_keys = [
        k
        for k, v in invoices.items()
        if not v["cancel"] and v["amount"] > 0 and v["count"] >= 2
    ]
    for invoice_key in sorted(rng.sample(total_keys, min(70, len(total_keys)))):
        stat = invoices[invoice_key]
        cases.append(
            {
                "case_id": f"R-UCIR-T-{len(cases) + 1:03d}",
                "kind": "invoice_total",
                "question": f"订单 {mask_invoice(invoice_key)} 的成交金额合计是多少？",
                "answer_truth": f"£{stat['amount']:.2f}",
                "evidence": {
                    "invoice_mask": mask_invoice(invoice_key),
                    "line_count": stat["count"],
                    "total_amount": round(stat["amount"], 4),
                    "country": stat["country"],
                },
                "source_row_numbers": stat["rows"][:20],
                "denominator": "R-",
                "source": source,
            }
        )

    return cases


def parse_secom() -> tuple[list[list[float | None]], list[dict[str, Any]]]:
    feature_file = RAW / "secom_extracted" / "secom.data"
    label_file = RAW / "secom_extracted" / "secom_labels.data"
    features: list[list[float | None]] = []
    for line in feature_file.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        row: list[float | None] = []
        for token in line.split():
            row.append(None if token == "NaN" else float(token))
        features.append(row)

    labels: list[dict[str, Any]] = []
    for line in label_file.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        raw_label, timestamp = line.split(None, 1)
        labels.append(
            {
                "raw_label": int(raw_label),
                "label": "fail" if int(raw_label) == 1 else "pass",
                "timestamp": timestamp.strip().strip('"'),
            }
        )

    if len(features) != len(labels):
        raise ValueError(f"SECOM 特征/标签行数不一致: {len(features)} vs {len(labels)}")
    widths = {len(r) for r in features}
    if len(widths) != 1:
        raise ValueError(f"SECOM 特征列数不一致: {sorted(widths)}")
    return features, labels


def stratified_split(labels: list[dict[str, Any]], seed: int) -> dict[str, list[int]]:
    rng = random.Random(seed)
    groups: dict[str, list[int]] = {"pass": [], "fail": []}
    for idx, item in enumerate(labels):
        groups[item["label"]].append(idx)
    splits: dict[str, list[int]] = {"train": [], "validation": [], "holdout": []}
    for label, indices in groups.items():
        rng.shuffle(indices)
        n_train = int(len(indices) * 0.6)
        n_val = int(len(indices) * 0.2)
        splits["train"].extend(indices[:n_train])
        splits["validation"].extend(indices[n_train : n_train + n_val])
        splits["holdout"].extend(indices[n_train + n_val :])
    for indices in splits.values():
        rng.shuffle(indices)
    return splits


def pick_features(
    features: list[list[float | None]], labels: list[dict[str, Any]], train_idx: list[int], limit: int = 8
) -> list[int]:
    n_cols = len(features[0])
    scored: list[tuple[float, int]] = []
    for col in range(n_cols):
        pairs: list[tuple[float, float]] = []
        for idx in train_idx:
            value = features[idx][col]
            if value is None:
                continue
            pairs.append((value, 1.0 if labels[idx]["label"] == "fail" else 0.0))
        if len(pairs) < int(len(train_idx) * 0.95):
            continue
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        vx = sum((x - mx) ** 2 for x in xs)
        vy = sum((y - my) ** 2 for y in ys)
        if vx <= 1e-12 or vy <= 1e-12:
            continue
        cov = sum((x - mx) * (y - my) for x, y in pairs)
        corr = cov / math.sqrt(vx * vy)
        scored.append((abs(corr), col))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [col for _score, col in scored[:limit]]


def median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return 0.0
    return ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def build_secom_bundle() -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    features, labels = parse_secom()
    splits = stratified_split(labels, SEED)
    selected = pick_features(features, labels, splits["train"], limit=8)

    medians: list[float] = []
    for col in selected:
        values = [features[idx][col] for idx in splits["train"] if features[idx][col] is not None]
        medians.append(median(values))

    def vector(row_idx: int) -> list[float]:
        result: list[float] = []
        for pos, col in enumerate(selected):
            value = features[row_idx][col]
            result.append(round(value if value is not None else medians[pos], 6))
        return result

    source = dict(UCI_SECOM_SOURCE)
    source["sha256"] = sha256(RAW / "secom.zip")

    train_records: list[dict[str, Any]] = []
    for row_idx in splits["train"]:
        train_records.append(
            {
                "row_index": row_idx,
                "features": vector(row_idx),
                "label": labels[row_idx]["label"],
                "raw_label": labels[row_idx]["raw_label"],
                "split": "train",
            }
        )

    eval_pool = splits["validation"] + splits["holdout"]
    eval_fails = [idx for idx in eval_pool if labels[idx]["label"] == "fail"]
    eval_passes = [idx for idx in eval_pool if labels[idx]["label"] == "pass"]
    rng = random.Random(SEED + 7)
    rng.shuffle(eval_fails)
    rng.shuffle(eval_passes)
    n_fail = min(40, len(eval_fails))
    eval_indices = eval_fails[:n_fail] + eval_passes[: 160 - n_fail]
    rng.shuffle(eval_indices)
    split_by_index = {idx: "validation" for idx in splits["validation"]}
    split_by_index.update({idx: "holdout" for idx in splits["holdout"]})

    eval_cases: list[dict[str, Any]] = []
    for row_idx in eval_indices:
        values = vector(row_idx)
        readable = ", ".join(f"X{col}={value:g}" for col, value in zip(selected, values))
        eval_cases.append(
            {
                "case_id": f"R-SECOM-{row_idx + 1:04d}",
                "kind": "semiconductor_pass_fail",
                "question": (
                    f"半导体制造批次 SEC-{row_idx + 1:04d} 的关键传感器读数为：{readable}。"
                    "请判断该批次线内测试结论（pass/fail），并说明是否应进入异常复核。"
                ),
                "answer_truth": (
                    "fail（异常，应进入复核）"
                    if labels[row_idx]["label"] == "fail"
                    else "pass（正常，无需异常复核）"
                ),
                "label": labels[row_idx]["label"],
                "evidence": {
                    "row_index": row_idx,
                    "timestamp": labels[row_idx]["timestamp"],
                    "raw_label": labels[row_idx]["raw_label"],
                    "label": labels[row_idx]["label"],
                    "selected_feature_columns": selected,
                    "selected_values": values,
                    "split": split_by_index[row_idx],
                },
                "denominator": "R-",
                "source": source,
            }
        )

    bundle_meta = {
        "selected_feature_columns": selected,
        "imputation_medians": [round(v, 6) for v in medians],
        "split_counts": {name: len(indices) for name, indices in splits.items()},
        "eval_count": len(eval_cases),
        "label_distribution": dict(Counter(item["label"] for item in eval_cases)),
        "eval_sampling": "分层富化：最多 40 个 fail + 补足 pass；用于区分度测试，不代表自然故障率",
        "source": source,
    }
    return train_records, eval_cases, bundle_meta


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    retail_cases = build_retail_cases()
    rng.shuffle(retail_cases)
    train_records, secom_cases, secom_meta = build_secom_bundle()

    retail_path = OUT / "r_uciretail_service_200.json"
    secom_eval_path = OUT / "r_secom_factory_eval_160.json"
    secom_train_path = OUT / "r_secom_factory_train.json"
    manifest_path = OUT / "manifest.json"

    retail_payload = {
        "name": "R-UCIR200 UCI Online Retail 真实交易派生客服仿真评测集",
        "denominator": "R- 公开来源；与 S-/G- 隔离",
        "count": len(retail_cases),
        "generated_at": BUILD_DATE,
        "seed": SEED,
        "cases": retail_cases,
    }
    secom_eval_payload = {
        "name": "R-SECOM160 UCI SECOM 真实制造批次诊断仿真评测集",
        "denominator": "R- 公开来源；与 S-/G- 隔离",
        "count": len(secom_cases),
        "generated_at": BUILD_DATE,
        "seed": SEED,
        "cases": secom_cases,
    }
    secom_train_payload = {
        "name": "R-SECOM-TRAIN 训练底表",
        "denominator": "R- 公开来源；仅用于最近邻基线，不与评测分母混用",
        "count": len(train_records),
        "generated_at": BUILD_DATE,
        "seed": SEED,
        "feature_columns": secom_meta["selected_feature_columns"],
        "records": train_records,
    }

    retail_path.write_text(json.dumps(retail_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    secom_eval_path.write_text(json.dumps(secom_eval_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    secom_train_path.write_text(json.dumps(secom_train_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "name": "外部公开真实数据生产仿真包",
        "generated_at": BUILD_DATE,
        "generator": "scripts/build_external_sim.py",
        "classification": "public_real_derived",
        "boundary": [
            "公开真实数据派生，不等于线上生产流量",
            "问题模板为仿真，答案为原始字段真值派生",
            "R- 分母独立，不与 S-/G- 混用",
            "原始下载件不入库，只保留哈希与派生用例",
        ],
        "seed": SEED,
        "sources": {
            "online_retail": dict(UCI_RETAIL_SOURCE, sha256=sha256(RAW / "Online_Retail.xlsx")),
            "secom": dict(UCI_SECOM_SOURCE, sha256=sha256(RAW / "secom.zip")),
        },
        "outputs": {
            "retail_cases": {"file": str(retail_path.relative_to(ROOT)), "count": len(retail_cases)},
            "secom_eval": {
                "file": str(secom_eval_path.relative_to(ROOT)),
                "count": len(secom_cases),
                "meta": secom_meta,
            },
            "secom_train": {
                "file": str(secom_train_path.relative_to(ROOT)),
                "count": len(train_records),
            },
        },
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "retail_cases": len(retail_cases),
                "secom_eval_cases": len(secom_cases),
                "secom_train_records": len(train_records),
                "selected_feature_columns": secom_meta["selected_feature_columns"],
                "manifest": str(manifest_path.relative_to(ROOT)),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
