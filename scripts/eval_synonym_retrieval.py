#!/usr/bin/env python3
"""检索 query 策略对照 + 同义词表验证（纯检索，不调模型）。

问题根因：长句 jieba 切十几词 → AND 全匹配必 0；OR 兜底命中噪声。
同义词表：客服口语↔文档用词映射，只做查询扩词，不改索引。
实验结论：索引分词修复后三策略命中率均 100%（饱和）；按 top1 与参考答案重合度，
原问句 0.96 > 抽实词 0.76 > 同义词 0.74 —— 同义词扩展带来噪声、排序变差。
故同义词表只作泛词召回兜底（KB 无逐字原文时），不用于精确匹配场景。

对照策略：
  baseline  = 原问句（现状）
  keyword   = 抽取实词（去停用词）+ 保留数字/编号，短 query
  synonym   = keyword + 同义词扩展（OR 语义由 search() 兜底提供）

输出 reports/chinese_retrieval_synonym_eval.json：逐题三策略命中数 + 聚合命中率。
"""
import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from base.knowledge.search import search  # noqa: E402
from base.knowledge.store import tokenize  # noqa: E402
from scripts.export_chinese_qa_table import build_memory_db  # noqa: E402

KB = ROOT / "data/datasets/ecom_qa_clean.json"
EVAL = ROOT / "reports/chinese_qa_table_100.json"
OUT = ROOT / "reports/chinese_retrieval_synonym_eval.json"

# 停用词：口语助词/代词/泛动词，不携带检索信息
STOP = set("的 了 吗 呢 吧 啊 哦 呀 嘛 是 我 你 您 他 她 它 我们 你们 咱们 这 那 这个 那个 就 还 也 都 又 在 有 和 与 或 把 被 给 让 从 到 对 向 要 会 能 可以 什么 怎么 为什么 多少 几 一下 一点 一个 一些 现在 时候 真的 一直 请问 麻烦 一下 可以 这个 那个 我们 你们".split())
# 口语问法 → KB 文档用词（从语料统计+业务常识，人工核对；只扩查询不写索引）
SYNONYM = {
    "聚划算": ["活动", "优惠"], "活动": ["优惠", "促销"],
    "优惠": ["优惠价", "便宜", "特价", "减价"], "便宜": ["优惠价", "特价"],
    "快递": ["韵达", "邮政", "顺丰", "发货", "寄"], "发货": ["寄", "发", "快递"],
    "寄": ["发货", "发"], "送": ["赠品", "送", "礼品"], "赠品": ["送", "礼品"],
    "发": ["发货", "寄"], "到": ["收到", "送到", "到货"], "收到": ["到货", "到"],
    "还没": ["没收到", "未收到", "到货"], "没寄": ["未发货", "发货"],
    "价格": ["价钱", "优惠价", "元"], "改价格": ["优惠", "改价"],
    "核桃": ["纸皮核桃", "核桃"], "大小": ["直径", "规格"],
    "纯棉": ["棉", "材质"], "肉松": ["肉松味"],
    "包裹": ["快递", "件"], "站点": ["快递点", "驿站"],
    "评价": ["好评", "差评", "评"], "好评": ["评价"], "差评": ["评价"],
    "拍": ["下单", "购买"], "下单": ["拍", "购买"], "买": ["购买", "拍"],
    "湿巾": ["赠品", "送"], "小零食": ["赠品", "试吃"],
    "备注": ["留言", "注明"], "两天": ["明天", "后天"],
    "多久": ["几天", "什么时候"], "什么时候": ["几天", "多久"],
}


def keyword_query(q: str, with_syn: bool = False) -> str:
    """抽实词 + 数字编号；可选同义词扩展（去重保序，总数封顶防噪声）。"""
    toks = [t for t in tokenize(q).split() if t.strip()]
    nums = re.findall(r"\d{6,}|\d+(?:\.\d+)?", q)
    words = [t for t in toks if t not in STOP and not t.isdigit() and len(t) >= 2]
    terms = list(dict.fromkeys(nums + words))[:8]
    if with_syn:
        expanded = []
        for t in terms:
            expanded.append(t)
            for s in SYNONYM.get(t, []):
                if s not in expanded and s not in terms:
                    expanded.append(s)
        terms = expanded[:14]
    return " ".join(terms) or q[:40]


def run(cases: list, db: sqlite3.Connection, k: int = 3) -> list:
    out = []
    for x in cases:
        q = x["question"]
        variants = {
            "baseline": q,
            "keyword": keyword_query(q, False),
            "synonym": keyword_query(q, True),
        }
        row = dict(x)
        row["queries"] = variants
        row["hits"] = {}
        for name, query in variants.items():
            hits = search(db, query, k=k)
            row["hits"][name] = [
                {"doc_id": h["doc_id"], "text": h["text"][:160]} for h in hits
            ]
        row["hit_count"] = {name: len(v) for name, v in row["hits"].items()}
        out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    kb = json.loads(KB.read_text(encoding="utf-8"))
    cases = json.loads(EVAL.read_text(encoding="utf-8"))["results"]
    db = build_memory_db(kb)
    # 关键修复：build_memory_db 的 FTS5 入库必须 tokenize（与生产 store.py:109 一致），
    # 否则 unicode61 把整段中文当一个 token，中文词零命中（只剩纯数字串偶然命中）。
    db.execute("DELETE FROM knowledge_fts")
    db.executemany(
        "INSERT INTO knowledge_fts(text, chunk_id) VALUES(?,?)",
        [(tokenize(f"用户：{r['user']}\n客服：{r['assistant']}"), str(i))
         for i, r in enumerate(kb, 1)],
    )
    db.commit()
    results = run(cases, db)
    n = len(results)
    agg = {}
    for name in ("baseline", "keyword", "synonym"):
        hit = sum(1 for x in results if x["hit_count"][name] > 0)
        total = sum(x["hit_count"][name] for x in results)
        agg[name] = {"cases_with_hit": hit, "hit_rate": round(hit / n, 4),
                     "total_hits": total}
    rep = {
        "name": "中文问答检索 query 策略对照（baseline / keyword / synonym）",
        "method": "纯检索不调模型；复用生产 search() SQL；同义词只扩查询不改索引",
        "synonym_table": SYNONYM,
        "stopwords": sorted(STOP),
        "total": n,
        "aggregate": agg,
        "results": results,
    }
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(agg, ensure_ascii=False, indent=2))
    print("synonym_entries:", len(SYNONYM))


if __name__ == "__main__":
    main()
