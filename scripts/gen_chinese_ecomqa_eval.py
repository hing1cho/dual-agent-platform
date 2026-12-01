#!/usr/bin/env python3
"""ChineseEcomQA 1800 题接入（公开 benchmark，零网络、只解析本地原始文件）。

来源：https://huggingface.co/datasets/OpenStellarTeam/Chinese-EcomQA
论文：arXiv 2502.20196（ChineseEcomQA，1800 题电商概念评测）
License：cc-by-nc-sa-4.0（非商业共享；demo 引用须标注）

解析规则：prompt 末尾 `***query***：X***答案***：` → question=X；gt=参考答案。
输出：data/eval/real_chinese_ecomqa_eval.json（R- 分母、source_type=public）。
原始文件 sha256 全程登记；不修改原始文件、不联网。

用法：
  python scripts/gen_chinese_ecomqa_eval.py
"""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from base.eval.rag_metrics import validate_denominator  # noqa: E402

RAW = os.path.join(ROOT, "data/datasets/raw/chinese_ecomqa_1800.jsonl")
OUT = os.path.join(ROOT, "data/eval/real_chinese_ecomqa_eval.json")
URL = "https://huggingface.co/datasets/OpenStellarTeam/Chinese-EcomQA"
_QUERY_RE = re.compile(r"\*\*\*query\*\*\*：(.*?)\*\*\*答案\*\*\*：", re.S)
_ANSWER_MARKS = ("***答案***：", "答案：")


def _extract_question(prompt: str) -> str:
    """三种任务格式：query 型取 query；网页/评论型取答案标记前全文。"""
    m = _QUERY_RE.search(prompt or "")
    if m:
        return m.group(1).strip()
    for mark in _ANSWER_MARKS:
        if mark in (prompt or ""):
            return prompt.split(mark, 1)[0].strip()
    # RLC 同款判定：题干本身无答案标记，全文即 question（gt 含逻辑链，
    # 三态 judge 需取 gt 首行为核心答案；此处保留原始 gt 并在报告标注）
    return (prompt or "").strip()


def parse_raw(path: str) -> tuple:
    raw_bytes = open(path, "rb").read()
    sha = hashlib.sha256(raw_bytes).hexdigest()
    rows = [json.loads(l) for l in raw_bytes.decode("utf-8").splitlines() if l.strip()]
    cases = []
    unparsed = 0
    for i, r in enumerate(rows, 1):
        question = _extract_question(r.get("prompt") or "")
        if not question or not (r.get("gt") or "").strip():
            unparsed += 1
            continue
        cases.append({
            "case_id": f"R-CECOM-{i:04d}",
            "question": question,
            "reference_answer": r["gt"].strip().splitlines()[0].strip(),
            "reference_full": r["gt"].strip(),  # 保留完整逻辑链供人工复核
            "task_code": r.get("task") or "",
            "source_type": "public",
            "source_name": "ChineseEcomQA (arXiv 2502.20196)",
        })
    return cases, unparsed, sha, len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description="ChineseEcomQA 评测集接入")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()

    cases, unparsed, sha, total = parse_raw(RAW)
    validate_denominator(cases)
    report = {
        "name": "R-CECOM1800 ChineseEcomQA 公开电商概念评测集",
        "denominator": "R- 公开来源；与 S-/G- 隔离",
        "source": {
            "type": "public",
            "name": "ChineseEcomQA",
            "url": URL,
            "paper": "arXiv 2502.20196",
            "license": "cc-by-nc-sa-4.0",
            "sha256": sha,
            "note": "公开 benchmark；电商概念问答，非本 demo 业务流量",
        },
        "raw_rows": total,
        "parsed": len(cases),
        "unparsed": unparsed,
        "task_distribution": dict(Counter(c["task_code"] for c in cases)),
        "judge_protocol": "Correct / Wrong / Not Attempted（三态，LLM-as-judge 需 --use-model）",
        "cases": cases,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    summary = {k: v for k, v in report.items() if k != "cases"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
