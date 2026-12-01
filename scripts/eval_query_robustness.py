#!/usr/bin/env python3
"""问法鲁棒性评测（离线、零网络、可复算）。

问题背景：R-UCIR200 / R-SECOM160 的 360/360 全对，部分来自题面与 KB
同源同构（题面直接写"交易底表/标准销售单价/SEC-xxxx"）。生产里用户
不会照抄这些业务键。本脚本把题面做确定性改写，测检索命中率衰减，
量化"换了问法还能不能找到同一张知识卡"。

改写在评测侧进行，不改生产检索语义、不改生产代码：
- baseline：原评测题面
- drop_hint：去掉 FACT_HINT 术语（"交易底表/标准销售单价/是否为取消单"等）
- colloquial：口语化（"多少钱/取消了没/这批合格吗"）
- noisy：加语气词/错别字/多余空格（模拟真实输入噪声）

判据：命中 = top-k 检索结果中出现与 baseline 同一 doc_id 的知识卡。
分母纪律：R- 前缀；与 S-/G- 隔离。
诚实边界：测的是检索定位的鲁棒性，不等于答案正确率；不调用真模型。

用法：
  python scripts/eval_query_robustness.py
  python scripts/eval_query_robustness.py --out reports/query_robustness.json
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from base.eval.rag_metrics import validate_denominator  # noqa: E402
from base.knowledge.search import clean_fts_token, search as fts_search, tokenize  # noqa: E402

KBS = {
    "service": os.path.join(ROOT, "data/external_sim/kb_service_e2e.json"),
    "factory": os.path.join(ROOT, "data/external_sim/kb_factory_e2e.json"),
}
CASES = {
    "service": os.path.join(ROOT, "data/external_sim/r_uciretail_service_200.json"),
    "factory": os.path.join(ROOT, "data/external_sim/r_secom_factory_eval_160.json"),
}
K = 3

# 生产窄路触发词（与 kb_facts.FACT_HINT 对齐）；改写时移除以模拟"用户不懂术语"
FACT_HINTS = ("交易底表", "交易行", "标准销售单价", "成交金额合计", "是否为取消单")
INV_RE = re.compile(r"INV[- ]?UCIR[- ]?[0-9A-Fa-f]+")
SEC_RE = re.compile(r"SEC[- ]?\d{3,5}")
QUOTED_RE = re.compile(r"[“\"]([^”\"]+)[”\"]")


def load_cases(side: str) -> list[dict[str, Any]]:
    data = json.load(open(CASES[side], encoding="utf-8"))
    cases = data.get("cases", data) if isinstance(data, dict) else data
    validate_denominator(cases)
    return cases


def build_memory_db(side: str) -> sqlite3.Connection:
    """从 kb_*.json 在内存重建 FTS 索引（E2E 卡跑完即复原，租户库不含它们）。

    与 tune_retrieval._build_memory_db 同款最小 schema，复用生产 search SQL；
    chunk_id 用原始 doc_id，便于命中集合按 doc_id 对齐。逐卡单 chunk，
    与端到端评测导入时的分块口径一致（每卡一个 FAQ/policy 片段）。
    """
    rows = json.load(open(KBS[side], encoding="utf-8"))["rows"]
    mem = sqlite3.connect(":memory:")
    mem.execute("CREATE VIRTUAL TABLE knowledge_fts USING fts5(text, chunk_id UNINDEXED)")
    mem.execute("CREATE TABLE knowledge_chunks("
                "chunk_id TEXT PRIMARY KEY, doc_id TEXT, version INTEGER, seq INTEGER,"
                " text TEXT, injection_flag INTEGER, pii_flag INTEGER, metadata TEXT)")
    mem.execute("CREATE TABLE knowledge_docs("
                "id TEXT PRIMARY KEY, title TEXT, status TEXT, current_version INTEGER)")
    cid = 0
    for r in rows:
        doc_id = str(r["doc_id"])
        text = str(r.get("content") or "")
        cid += 1
        chunk_id = str(cid)
        mem.execute("INSERT INTO knowledge_docs(id,title,status,current_version)"
                    " VALUES(?,?,?,?)", (doc_id, r.get("title", ""), "published", 1))
        mem.execute("INSERT INTO knowledge_fts(text, chunk_id) VALUES(?,?)",
                    (text, chunk_id))
        mem.execute("INSERT INTO knowledge_chunks(chunk_id,doc_id,version,seq,text,"
                    "injection_flag,pii_flag,metadata) VALUES(?,?,?,?,?,?,?,?)",
                    (chunk_id, doc_id, 1, 1, text, 0, 0, "{}"))
    mem.commit()
    return mem


def baseline_query(case: dict[str, Any]) -> str:
    """与 eval_external_e2e.retrieval_query 同口径：从业务键抽取检索词。"""
    ev = case.get("evidence") or {}
    kind = case.get("kind")
    if kind in ("cancellation_invoice", "invoice_total") and ev.get("invoice_mask"):
        return str(ev["invoice_mask"]).replace("-", " ")
    if kind == "unit_price" and ev.get("description"):
        return str(ev["description"])
    if kind == "semiconductor_pass_fail" and "row_index" in ev:
        return f"SEC {int(ev['row_index']) + 1:04d}"
    return case.get("question", "")


VARIANTS = ("baseline", "drop_hint", "colloquial", "noisy",
            "synonym", "typo", "case_mix", "prefix_drop")


def _variants(case: dict[str, Any]) -> dict[str, str]:
    """确定性生成多问法；返回 query 字符串（评测侧适配，不改生产代码）。"""
    base = baseline_query(case)
    q = case.get("question", "")
    kind = case.get("kind")
    out = {"baseline": base}

    # 1) 去术语：只保留业务实体键（发票哈希/商品名/批次号），去掉提示性术语
    if INV_RE.search(q):
        drop = INV_RE.search(q).group(0).replace("-", " ")
    elif SEC_RE.search(q):
        drop = SEC_RE.search(q).group(0).replace("-", " ")
    elif QUOTED_RE.search(q):
        drop = QUOTED_RE.search(q).group(1).strip()
    elif case.get("evidence", {}).get("description"):
        drop = str(case["evidence"]["description"])
    else:
        drop = base
    for h in FACT_HINTS:
        drop = drop.replace(h, "")
    out["drop_hint"] = drop.strip() or base
    key = drop.strip() or base  # 纯业务键，供后续变体复用

    # 2) 口语化：业务键 + 口语问法（模拟用户不会说术语）
    colloquial_map = {
        "cancellation_invoice": "这单取消了没",
        "invoice_total": "这单一共多少钱",
        "unit_price": "这个商品单价多少",
        "semiconductor_pass_fail": "这批测试合格吗",
    }
    suffix = colloquial_map.get(kind, "")
    out["colloquial"] = (key + " " + suffix).strip() if suffix else key

    # 3) 噪声：加语气词 + 错别字 + 多余空格
    noisy = "请问 " + key + " 呢 谢了" if key else base
    out["noisy"] = noisy.replace("多少", "多 少")

    # 4) 同义词：口语后缀换成同义说法（单价→价格、取消→退单）
    synonym_map = {
        "cancellation_invoice": "这单退了吗",
        "invoice_total": "这单总共得付多少",
        "unit_price": "这个卖多少钱",
        "semiconductor_pass_fail": "这批有没有问题",
    }
    syn = synonym_map.get(kind, "")
    out["synonym"] = (key + " " + syn).strip() if syn else key

    # 5) 错字：口语后缀打错一个字（单价→单介、多少→多小）
    typo_map = {
        "cancellation_invoice": "这单取销了没",
        "invoice_total": "这单一共多少线",
        "unit_price": "这个商品单介多少",
        "semiconductor_pass_fail": "这批测式合格吗",
    }
    typo = typo_map.get(kind, "")
    out["typo"] = (key + " " + typo).strip() if typo else key

    # 6) 大小写混写：英文业务键大小写交替（用户随意输入）
    out["case_mix"] = "".join(
        ch.upper() if i % 2 else ch.lower() for i, ch in enumerate(key)
    ) if key else base

    # 7) 去前缀：用户只报核心键（"帮我查 DE7BBAE519 这单" / "1328 这批"），
    #    保留词间空格——真实输入不会把英文商品名连成一个不可切分的词。
    prefix = key
    inv_core = INV_RE.search(q)
    sec_core = SEC_RE.search(q)
    if inv_core:
        prefix = inv_core.group(0).split("-")[-1]
    elif sec_core:
        prefix = sec_core.group(0).split("-")[-1]
    out["prefix_drop"] = prefix or key
    return out


def retrieve(db: sqlite3.Connection, query: str, k: int) -> list[dict[str, Any]]:
    safe = query
    for ch in ("/", "'", "&", "-"):
        safe = safe.replace(ch, " ")
    tokens = [clean_fts_token(t) for t in tokenize(safe).split() if clean_fts_token(t)]
    if not tokens:
        return []
    try:
        return fts_search(db, " ".join(tokens)[:200], k=k,
                          allow_or_fallback=True) or []
    except ValueError:
        return []


def evaluate_side(side: str) -> dict[str, Any]:
    cases = load_cases(side)
    kb_rows = json.load(open(KBS[side], encoding="utf-8"))["rows"]
    assert len(cases) == len(kb_rows), (
        f"{side}: case {len(cases)} 与 KB {len(kb_rows)} 数量不一致，映射失效")
    db = build_memory_db(side)
    per_variant: dict[str, dict[str, int]] = {
        name: {"hit": 0, "total": 0} for name in VARIANTS
    }
    degraded: list[dict[str, Any]] = []
    try:
        for idx, case in enumerate(cases):
            target_id = str(kb_rows[idx]["doc_id"])  # 序号对齐：kb[i] ↔ case[i]
            variants = _variants(case)
            for name, query in variants.items():
                ids = {str(h.get("doc_id")) for h in retrieve(db, query, K)}
                per_variant[name]["total"] += 1
                if target_id in ids:
                    per_variant[name]["hit"] += 1
                elif name != "baseline":
                    degraded.append({
                        "case_id": case["case_id"], "variant": name,
                        "target_doc_id": target_id,
                        "kind": case.get("kind"), "query": query,
                        "retrieved_doc_ids": sorted(ids),
                    })
    finally:
        db.close()

    rows = [
        {"variant": name,
         "hit": v["hit"], "total": v["total"],
         "hit_rate": round(v["hit"] / v["total"], 4) if v["total"] else 0.0}
        for name, v in per_variant.items()
    ]
    return {
        "cases": len(cases),
        "k": K,
        "rows": rows,
        "degraded_count": len(degraded),
        "degraded_samples": degraded[:20],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="问法鲁棒性评测（离线、零网络）")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    results = {
        "service": evaluate_side("service"),
        "factory": evaluate_side("factory"),
    }
    report = {
        "name": "问法鲁棒性评测（R- 集，离线零网络）",
        "generated_by": "scripts/eval_query_robustness.py",
        "judge": "retrieval_hit@3 (top-k 命中 case 对应的目标知识卡 doc_id)",
        "boundary": [
            "测检索定位鲁棒性，不等于答案正确率",
            "改写在评测侧进行，不修改生产检索语义与代码",
            "E2E 卡跑完即复原、租户库不含它们：从 kb_*.json 在内存重建 FTS 索引复算",
            "case 与 KB 按序号一一对应（kb[i] ↔ case[i]），命中判据为目标卡 doc_id",
            "R- 集与 S-/G- 分母隔离；不调用真模型",
        ],
        "results": results,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        out = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"报告已写：{os.path.relpath(out, ROOT)}")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
