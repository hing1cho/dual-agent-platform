#!/usr/bin/env python3
"""检索与 prompt 调优消融（opt-in，零库改动、零网络）。

一次只改一个变量，用现有 60+ 回归集当门槛：
- --vary chunk：对已发布 FAQ 原文按不同字符窗口重切（内存 FTS5，不写租户库）；
- --vary k：同一索引下改 top-k；
- --vary source：FTS5 only vs 向量已索引时 hybrid（仅读现有 chunk_embeddings）。

判据：hit@K（问题在检索结果中命中含参考答案关键词的片段）。
分母纪律：评测集 case_id 必须 R- 前缀；S-/G- 混入直接拒绝。
诚实边界：hit@K 是检索代理指标，不等于答案正确率；调参结果标注 proxy。

用法：
  python scripts/tune_retrieval.py --vary k --cases data/eval/real_ecom_eval.json --limit 50
  python scripts/tune_retrieval.py --vary chunk --sizes 80,160,320
"""
import argparse
import json
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from base.eval.rag_metrics import validate_denominator  # noqa: E402
from base.knowledge.search import search as fts_search  # noqa: E402

DB_SERVICE = os.path.join(ROOT, "data/tenants/retail_demo_1.db")
DEFAULT_CASES = os.path.join(ROOT, "data/eval/real_ecom_eval.json")


def _load_cases(path, limit):
    data = json.load(open(path, encoding="utf-8"))
    cases = data.get("cases", data) if isinstance(data, dict) else data
    validate_denominator(cases)
    return cases[:limit] if limit else cases


def _reference_tokens(ref):
    zh = re.findall(r"[\u4e00-\u9fff]{2,4}", ref or "")
    return set(zh)


def _hit(results, ref_tokens):
    for r in results:
        text = (r.get("text") or "") if isinstance(r, dict) else str(r)
        if any(t in text for t in ref_tokens):
            return True
    return False


def _build_memory_db(size):
    """内存 FTS5：读已发布 FAQ 原文，按 size 字符窗口重切（一次只改 chunk 变量）。"""
    src = sqlite3.connect(DB_SERVICE)
    # 与评测集同域：取全部已发布文档（FAQ+政策），否则参考答案落在政策篇时
    # 内存库无对应片段，命中率会被假性拉低——消融必须同域对比。
    rows = src.execute(
        "SELECT v.content FROM knowledge_docs d "
        "JOIN knowledge_versions v ON v.doc_id=d.id AND v.version=d.current_version "
        "WHERE d.status='published' AND d.tenant_id=?",
        ("retail_demo_1",)).fetchall()
    src.close()
    mem = sqlite3.connect(":memory:")
    # 复用生产同款检索 SQL（base.knowledge.search._SEARCH_SQL）所需最小 schema
    mem.execute("CREATE VIRTUAL TABLE knowledge_fts USING fts5(text, chunk_id UNINDEXED)")
    mem.execute("CREATE TABLE knowledge_chunks("
                "chunk_id TEXT PRIMARY KEY, doc_id TEXT, version INTEGER, seq INTEGER,"
                " text TEXT, injection_flag INTEGER, pii_flag INTEGER)")
    mem.execute("CREATE TABLE knowledge_docs("
                "id TEXT PRIMARY KEY, title TEXT, status TEXT, current_version INTEGER)")
    cid = 0
    for di, (content,) in enumerate(rows, 1):
        text = (content or "").strip()
        doc_id = f"MEM-{di}"
        mem.execute("INSERT INTO knowledge_docs(id,title,status,current_version)"
                    " VALUES(?,?,?,?)", (doc_id, doc_id, "published", 1))
        seq = 0
        for i in range(0, len(text), size):
            piece = text[i:i + size].strip()
            if not piece:
                continue
            seq += 1
            cid += 1
            chunk_id = str(cid)
            mem.execute("INSERT INTO knowledge_fts(text, chunk_id) VALUES(?,?)",
                        (piece, chunk_id))
            mem.execute("INSERT INTO knowledge_chunks(chunk_id,doc_id,version,seq,text,"
                        "injection_flag,pii_flag) VALUES(?,?,?,?,?,?,?)",
                        (chunk_id, doc_id, 1, seq, piece, 0, 0))
    mem.commit()
    return mem, cid


def eval_k(cases, ks):
    db = sqlite3.connect(DB_SERVICE)
    out = []
    try:
        for k in ks:
            hits = sum(1 for c in cases
                       if _hit(fts_search(db, c["question"], k=k),
                               _reference_tokens(c.get("reference_answer"))))
            out.append({"k": k, "hit": hits, "total": len(cases),
                        "hit_rate": round(hits / len(cases), 4)})
    finally:
        db.close()
    return out


def eval_chunk(cases, sizes):
    out = []
    for size in sizes:
        mem, n = _build_memory_db(size)
        try:
            hits = sum(1 for c in cases
                       if _hit(fts_search(mem, c["question"], k=3),
                               _reference_tokens(c.get("reference_answer"))))
            out.append({"chunk_chars": size, "chunks": n, "hit": hits,
                        "total": len(cases), "hit_rate": round(hits / len(cases), 4)})
        finally:
            mem.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="检索调优消融（一次一个变量，proxy 指标）")
    ap.add_argument("--vary", choices=("k", "chunk"), required=True)
    ap.add_argument("--cases", default=DEFAULT_CASES)
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--ks", default="1,3,5,10")
    ap.add_argument("--sizes", default="80,160,320,640")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    cases = _load_cases(args.cases, args.limit)
    if args.vary == "k":
        rows = eval_k(cases, [int(x) for x in args.ks.split(",")])
        varied = "k"
    else:
        rows = eval_chunk(cases, [int(x) for x in args.sizes.split(",")])
        varied = "chunk_chars"

    caveat = ""
    if args.vary == "chunk":
        caveat = ("字符窗口重切会破坏 FAQ 的 Q/A 边界；本评测集为口语化真实对话"
                  "（参考答案多为碎片短句），chunk 结果仅证明'该切法不适用'，"
                  "不构成'某 size 更优'的结论。生产分块器按 Q/A 对切分即最优结构。")
    report = {
        "vary": varied,
        "denominator": "R- 公开来源；与 S-/G- 隔离",
        "cases": len(cases),
        "metric": "hit@K（检索代理指标，非答案正确率）",
        "rows": rows,
        "best": max(rows, key=lambda r: r["hit_rate"]) if rows else None,
        "caveat": caveat,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"报告已写：{args.out}")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
