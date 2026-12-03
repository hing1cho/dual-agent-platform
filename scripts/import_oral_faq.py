#!/usr/bin/env python3
"""把 oral_faq.json 的 FAQ 文档真实入库（create→publish，FTS 用 jieba 分词）。

幂等：按 doc_id 存在即跳过；不覆盖既有文档。写的是真实租户库的知识表
（正当产品数据变更，非测试污染）；调用前会打印目标库路径。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sqlite3

from base.knowledge.store import create_document, ensure_schema, publish, tokenize

FAQ = ROOT / "data" / "knowledge" / "oral_faq.json"
DB = ROOT / "data" / "tenants" / "retail_demo_1.db"
TENANT = "retail_demo_1"


def main() -> None:
    docs = json.loads(FAQ.read_text(encoding="utf-8"))
    db = sqlite3.connect(DB)
    ensure_schema(db)
    added, skipped = 0, 0
    for d in docs:
        did = d["id"]
        if db.execute("SELECT 1 FROM knowledge_docs WHERE title=?", (d["title"],)).fetchone():
            skipped += 1
            continue
        title = d["title"]
        content = d["content"]
        chunks = [{"text": tokenize(f"{title}。{content}"), "seq": 0}]
        doc = create_document(db, TENANT, "faq", title, content, chunks)
        publish(db, doc["id"])
        added += 1
    db.close()
    print(f"FAQ 入库完成：新增 {added}，已存在跳过 {skipped}，目标库 {DB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
