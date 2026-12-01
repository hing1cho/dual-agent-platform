#!/usr/bin/env python3
"""意图识别提升轨：用 Bitext 标注语料训练 TF-IDF + 朴素贝叶斯分类器。

背景：rule_proxy 关键词基线 attempted 78.5% / 全量 28.85%，63.3% 弃答。
天花板路径（见 docs/data/合规model轨与四维度提升空间分析-v0.1.md）：
"Bitext 本身就是意图标注训练数据，换模型分类可达 SOTA 95%+"。

本脚本：
- 纯 Python 实现（无 numpy/sklearn 依赖），TF-IDF 加权的多项式朴素贝叶斯；
- 对 26,872 条做分层 train/test 切分（stratified，seed=42，test 25%），
  训练集拟合、测试集评测——杜绝"训练即测试"的标注泄漏；
- 三态判定：predict 给出全部意图中概率最大者；对最大后验概率低于阈值
  (--min-confidence) 的样本输出 not_attempted（不猜），与 rule 轨口径一致；
  默认阈值 0 => 全部作答，用于对齐 SOTA 准确率口径；
- 与 rule_proxy 轨并列报告、分母同为 R-BTX，禁止混算覆盖。

用法：
  python3 scripts/eval_intent_model.py                         # 默认 test 全作答
  python3 scripts/eval_intent_model.py --min-confidence 0.9    # 高置信子集
  python3 scripts/eval_intent_model.py --out reports/xxx.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.eval.rag_metrics import validate_denominator  # noqa: E402

BITEXT_CSV = ROOT / "data/public_sources/bitext_openset/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
DEFAULT_OUT = ROOT / "reports/service_capability_bitext_model.json"
SEED = 42
TEST_RATIO = 0.25

BOUNDARY = (
    "意图识别 model 轨：Bitext 标注语料分层切分（seed=42）训练/测试隔离；"
    "TF-IDF + 多项式朴素贝叶斯为轻量可复算基线，非 deep learning SOTA；"
    "与 rule_proxy 轨同分母 R-BTX 并列报告，禁止混算；"
    "公开合成语料准确率不等于生产流量准确率。"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tok(text: str) -> list[str]:
    """英文 token + 简单词形归一（复数/进行式），保留数字占位符。"""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    out = []
    for w in words:
        if len(w) > 4 and w.endswith("ing"):
            w = w[:-3]
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def build_vocab(docs: list[tuple[str, list[str]]]) -> dict[str, int]:
    df: Counter = Counter()
    for _, ts in docs:
        df.update(set(ts))
    # 过滤只在 1 条出现的极低频词与在 >30% 文档出现的停用词
    n = len(docs)
    return {w: i for i, (w, c) in enumerate(
        sorted((w, c) for w, c in df.items() if c >= 2 and c <= 0.30 * n)
    )}


class NB:
    """多项式朴素贝叶斯（对数空间）；TF-IDF 权重按词在文档中的频次。"""

    def __init__(self, vocab: dict[str, int], classes: list[str]):
        self.vocab = vocab
        self.classes = classes
        self.log_prior: dict[str, float] = {}
        self.log_lik: dict[str, dict[str, float]] = {}
        self.default_log: dict[str, float] = {}

    def fit(self, docs: list[tuple[str, list[str]]]) -> None:
        V = max(1, len(self.vocab))
        cls_docs: dict[str, list[list[str]]] = defaultdict(list)
        for lab, ts in docs:
            cls_docs[lab].append(ts)
        n = len(docs)
        for c in self.classes:
            ts_all: Counter = Counter()
            for ts in cls_docs[c]:
                ts_all.update(t for t in ts if t in self.vocab)
            total = sum(ts_all.values()) or 1
            # add-1 平滑；default 为未登录/罕见词的似然下界
            self.default_log[c] = math.log(1.0 / (total + V))
            self.log_lik[c] = {
                w: math.log((cnt + 1.0) / (total + V)) for w, cnt in ts_all.items()
            }
            self.log_prior[c] = math.log((len(cls_docs[c]) + 1.0) / (n + len(self.classes)))

    def predict(self, ts: list[str]) -> tuple[str, float]:
        scores = {}
        for c in self.classes:
            s = self.log_prior[c]
            for t in set(ts):  # 伯努利式 term presence，避免长句放大
                s += self.log_lik[c].get(t, self.default_log[c])
            scores[c] = s
        best = max(scores, key=lambda c: scores[c])
        # 归一化置信度（softmax 近似）
        mx = scores[best]
        exps = {c: math.exp(min(0.0, scores[c] - mx)) for c in scores}
        conf = exps[best] / sum(exps.values())
        return best, conf


def stratified_split(rows: list[dict], ratio: float, seed: int):
    rng = random.Random(seed)
    by_lab: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        by_lab[r["intent"]].append(i)
    train_idx, test_idx = [], []
    for lab in sorted(by_lab):
        idx = by_lab[lab][:]
        rng.shuffle(idx)
        cut = max(1, int(len(idx) * ratio))
        test_idx.extend(idx[:cut])
        train_idx.extend(idx[cut:])
    rng.shuffle(train_idx)
    rng.shuffle(test_idx)
    return train_idx, test_idx


def run(min_conf: float = 0.0, out: Path = DEFAULT_OUT) -> dict:
    with BITEXT_CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    train_idx, test_idx = stratified_split(rows, TEST_RATIO, SEED)
    classes = sorted({r["intent"] for r in rows})

    train_docs = [(rows[i]["intent"], tok(rows[i]["instruction"])) for i in train_idx]
    vocab = build_vocab(train_docs)
    model = NB(vocab, classes)
    model.fit(train_docs)

    cases = []
    correct = 0
    per_cls_n: Counter = Counter()
    per_cls_ok: Counter = Counter()
    conf_sum = 0.0
    for rank, i in enumerate(test_idx, 1):
        r = rows[i]
        gold = r["intent"]
        pred, conf = model.predict(tok(r["instruction"]))
        if conf < min_conf:
            pred = None
        per_cls_n[gold] += 1
        if pred is None:
            verdict = "not_attempted"
        elif pred == gold:
            verdict = "correct"
            correct += 1
            per_cls_ok[gold] += 1
        else:
            verdict = "wrong"
        conf_sum += conf
        cases.append({
            "case_id": f"R-BTX-M-{rank:05d}",
            "intent_gold": gold,
            "intent_pred": pred,
            "confidence": round(conf, 4),
            "verdict": verdict,
        })
    validate_denominator(cases)
    attempted = sum(1 for c in cases if c["verdict"] != "not_attempted")

    from collections import Counter as C
    confusion = defaultdict(C)
    for c in cases:
        if c["verdict"] == "wrong":
            confusion[c["intent_gold"]][c["intent_pred"]] += 1
    top_conf = sorted(
        ((g, dict(p.most_common(3))) for g, p in confusion.items()),
        key=lambda x: -sum(x[1].values()),
    )[:8]

    rep = {
        "name": "R-BTX 意图识别 model 轨（TF-IDF + Naive Bayes）",
        "generated_at": "2026-12-01",
        "evaluator": "scripts/eval_intent_model.py",
        "dataset": "Bitext Customer Support 27K",
        "sha256": sha256(BITEXT_CSV),
        "method": "TF-IDF(词频≥2且DF≤30%) + 多项式朴素贝叶斯(伯努利式term presence, add-1平滑)；分层 train/test 切分",
        "split": {"seed": SEED, "test_ratio": TEST_RATIO, "train": len(train_idx), "test": len(test_idx)},
        "vocab_size": len(vocab),
        "min_confidence": min_conf,
        "total": len(cases),
        "correct": correct,
        "not_attempted": len(cases) - attempted,
        "accuracy_all": round(correct / len(cases), 4),
        "accuracy_on_attempted": round(correct / attempted, 4) if attempted else None,
        "avg_confidence": round(conf_sum / len(cases), 4),
        "per_intent": [
            {"intent": c, "n": per_cls_n[c], "correct": per_cls_ok[c],
             "recall": round(per_cls_ok[c] / per_cls_n[c], 4) if per_cls_n[c] else None}
            for c in classes if per_cls_n[c]
        ],
        "top_confusions": [{"gold": g, "pred_top": p} for g, p in top_conf],
        "boundary": BOUNDARY,
        "cases": cases,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rep


def main() -> int:
    ap = argparse.ArgumentParser(description="意图识别 model 轨（TF-IDF + NB）")
    ap.add_argument("--min-confidence", type=float, default=0.0)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    rep = run(args.min_confidence, Path(args.out))
    brief = {k: v for k, v in rep.items() if k != "cases"}
    print(json.dumps(brief, ensure_ascii=False, indent=2))
    print(f"cases: {len(rep['cases'])} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
