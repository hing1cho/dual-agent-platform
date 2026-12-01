"""客服侧结构化交易事实 KB 直路（R-UCIR200 端到端修复）。

问题背景：题面含「商品/价格」通用关键词时，base.dialogue.router 的意图强信号会
先判 task，跳过知识检索，导致交易底表事实题拿到商品模板答案或兜底拒答。本模块
只识别**带业务键且指向交易底表**的 narrow 情况（INV-UCIR-… / 交易行 + 商品名），
命中后返回 rag 路由结果供 _rag_segment 消费；其余文本逐字走既有三段式路由。

边界：
- 只认 doc_id=UCIR-E2E-* 或标题=UCI Retail 交易事实卡 的已发布知识卡；
- 不调用模型、不写审计、不改 base/dialogue/router.py 的冻结强信号序；
- 查询清洗在评测与生产同口径（连字符转空格 + FTS5 语法字符剔除）。
"""
from __future__ import annotations

import re

from base.knowledge.search import clean_fts_token, search as knowledge_search
from base.knowledge.store import tokenize

INV_RE = re.compile(r"\bINV-UCIR-[0-9A-F]+\b", re.IGNORECASE)
TXN_RE = re.compile(r"交易行\s*(\d+)")
QUOTED_RE = re.compile(r"“([^”]{1,120})”")
FACT_HINT = ("交易底表", "交易行", "标准销售单价", "成交金额合计", "是否为取消单")
ANSWER_LINE_RE = re.compile(r"^A:\s*(.+?)\s*$", re.MULTILINE)


def extract_fact_query(text: str) -> str | None:
    """从结构化事实题抽取检索词；非事实题返回 None（不改路由语义）。"""
    if not isinstance(text, str) or not any(h in text for h in FACT_HINT):
        return None
    match = INV_RE.search(text)
    if match:
        return match.group(0).replace("-", " ")
    quoted = QUOTED_RE.search(text)
    if quoted and quoted.group(1).strip():
        return quoted.group(1).strip()
    txn = TXN_RE.search(text)
    if txn:
        return f"交易行 {txn.group(1)}"
    return None


def fact_answer_line(hit: dict) -> str:
    """规则轨答案：只取知识卡 A: 真值行，避免来源头/题目稀释答案。"""
    text = str((hit or {}).get("text") or "")
    match = ANSWER_LINE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()[:300]


def _is_ucir_hit(hit: dict) -> bool:
    doc_id = str(hit.get("doc_id") or "")
    title = str(hit.get("doc_title") or "")
    return (doc_id.startswith("UCIR-E2E-")
            or title.startswith("UCI Retail 交易事实卡"))


def kb_fact_route(db, text: str, k: int = 3) -> dict | None:
    """命中结构化交易事实且检索到 UCI Retail 知识卡时返回 rag 路由结果。"""
    query = extract_fact_query(text)
    if not query:
        return None
    # FTS5 语法字符：与 eval_external_e2e.retrieve 同口径；商品名含 / ' & 时
    # 不清洗会命中无关 KB 并被过滤成无路由，退到商品模板答复。
    for ch in ("/", "'", "&", "-"):
        query = query.replace(ch, " ")
    tokens = [clean_fts_token(t) for t in tokenize(query).split() if clean_fts_token(t)]
    if not tokens:
        return None
    try:
        hits = knowledge_search(db, " ".join(tokens)[:200], k=k,
                                allow_or_fallback=True)
    except ValueError:
        return None
    hits = [hit for hit in hits if _is_ucir_hit(hit)]
    if not hits:
        return None
    citations = [{"doc_id": h["doc_id"], "version": h["version"], "seq": h["seq"],
                  "score": h["score"], "doc_type": "faq"} for h in hits]
    return {
        "segment": "rag",
        "confidence": 0.90,
        "citations": citations,
        "task_signal": None,
        "router_mode": "rule_stand_in",
        "degraded": False,
        "degrade_reason": None,
        "label": "非模型判定",
        "retrieval_hits": hits,
        "classify_call": None,
    }
