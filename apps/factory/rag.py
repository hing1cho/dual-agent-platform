"""A 问答 RAG 答案段（specs/a-m3-qa-eval S1/S2/design §1；FR-A04）。

编排层 fallback 态后的**答案生成段**（非新判定层）：judge_lite 四级判定语义零改动
（本模块不 import judge_lite、不改其返回语义；编排层读 result["status"]=="unresolved"
才进本段）。检索=search_factory（A M2 既有签名零改动，谓词下推+时钟注入）。

置信度（S2 规则替身基线，#7 provisional，非模型判定——铁律 9）：
- 检索分：bm25 归一（SQLite bm25 越负越好，max(0,-score)/BM25_NORM 封顶 1.0；
  BM25_NORM=5.0 实测标定 D-T02-1：评测语料答出题 top1 |bm25|≥5.24、OR 弱匹配≈0）；
- 覆盖度：tokenize(query) 词元（去重保序）在 top1 **证据文本**的命中比例；证据文本
  =chunk.text（工序段）+doc.title+metadata 中文字段语义（零件号/名称/版本/工序/效期止）
  ——P1 治本（CHANGE-PLAN-REFREEZE-P1-FIX-v1 §3a）：效期提问的"效期止"字段存于
  metadata、原仅算 chunk.text 致 coverage=0.1 误拒；纯口径修复，**常量零改动**；
- 命中数信号：n≥2 加成（1.0/0.0）；
- CONF=0.45·检索分+0.35·覆盖度+0.20·命中信号，CONF_FLOOR=0.55——**常量集中本文件
  头部单处**。 evidence 文本函数 _coverage_text 为网格重放与运行时评分的**单一真源**
  （grid_search_conf 直接 import 复用，不自造第二套口径）。

答案组装：top1..top3 片段要点行摘录（截取原文行，不生成新句）；citations 必带
（{doc_id,version,seq,process}×top3），**citations 为空则不构成答案**（强制带引用，
FR-A04——空=转拒答路径）；数字溯源=片段文本+pack 模板常量喂 base.security.validate
（F-05 语义零改动，B-S6 finalize_answer 同款语义复用），校验失败=降级拒答不静默。

拒答：answer=pack["fallback_answer"]（话术零新增，行业内容在包，0003 纪律）、
citations=[]、refused=True、不编造不猜答。零网络调用/零模型调用；零本地钟直调
（now 注入透传 search_factory，契约 §3）。返回含 k（命中数）/conf（置信度）诊断
字段——编排层审计 retrieved 行 detail={"k","refused"} 与 trace 承载（S4）。
"""
import json

from base.knowledge.store import tokenize
from base.security.mask import mask_pii
from base.security.validate import validate_numbers
from apps.factory.search import search_factory

# ---- 置信度常量（provisional 基线，集中单处可调；变更单②/#7 注记授权） ----
CONF_WEIGHTS = {"retrieval": 0.45, "coverage": 0.35, "hit": 0.20}
CONF_FLOOR = 0.55
BM25_NORM = 5.0  # 检索分归一常数（D-T02-1 实测标定，见模块 docstring）
TOP_CITATIONS_K = 3  # citations 组装窗口（design §1：top1..top3）
DEFAULT_K = 5  # 检索窗口（与 search_factory DEFAULT_K 同值，显式透传）

# 数字溯源来源的 pack 模板常量键（与 base.security.collect_sources 包部分同口径）
_PACK_TEMPLATE_KEYS = ("escalation_answer", "block_answer", "fallback_answer")

# metadata 英文字段键 → 中文语义别名（chunking.py 注入的同名字段；P1 治本单一映射处）
_META_CN_ALIASES = {
    "part_no": "零件号", "name": "名称", "version": "版本",
    "process": "工序", "valid_to": "效期止",
}


def _chunk_text(conn, doc_id: str, version: int, seq: int) -> str:
    """片段文本（chunks 表按 doc_id/version 取；答案摘录与数字溯源来源同源）。"""
    row = conn.execute(
        "SELECT text FROM knowledge_chunks WHERE doc_id=? AND version=? AND seq=?",
        (doc_id, version, seq)).fetchone()
    return row[0] if row else ""


def _coverage_text(conn, doc_id: str, version: int, seq: int) -> str:
    """覆盖度证据文本（P1 治本）：chunk.text + doc.title + metadata 中文字段语义。

    纯口径修复——效期提问的"效期止"字段由 chunking 注入 metadata.valid_to，
    原覆盖度仅算 chunk.text（工序段）丢弃该语义致 4 题 conf 0.43~0.46 误拒。
    本函数为运行时评分与网格重放的**单一真源**（grid_search_conf 直接 import）。
    不触答案组装（_answer_excerpt 仍逐字摘录 chunk.text）/citations/数字溯源/话术。
    """
    text = _chunk_text(conn, doc_id, version, seq) or ""
    row = conn.execute(
        "SELECT d.title, c.metadata FROM knowledge_docs d "
        "JOIN knowledge_chunks c ON c.doc_id=d.id AND c.version=d.current_version "
        "WHERE c.doc_id=? AND c.version=? AND c.seq=?",
        (doc_id, version, seq)).fetchone()
    if not row:
        return text
    parts = [text, row[0] or ""]
    try:
        meta = json.loads(row[1] or "{}")
    except (ValueError, TypeError):
        meta = {}  # 元数据形态异常→如实缺省（不抛异常、不假绿）
    if isinstance(meta, dict):
        for key, value in meta.items():
            parts.append(_META_CN_ALIASES.get(key, key))
            parts.append(str(value))
    return " ".join(parts)


def _confidence(query: str, hits: list, conn) -> float:
    """S2 规则三分量置信度（空命中=0.0，纯函数可重放）。"""
    if not hits:
        return 0.0
    retrieval = min(1.0, max(0.0, -hits[0]["score"]) / BM25_NORM)
    text = _coverage_text(conn, hits[0]["doc_id"], hits[0]["version"],
                          hits[0]["seq"])
    tokens = list(dict.fromkeys(tokenize(query).split()))
    coverage = (sum(1 for t in tokens if t in text) / len(tokens)
                if tokens else 0.0)
    hit_signal = 1.0 if len(hits) >= 2 else 0.0
    conf = (CONF_WEIGHTS["retrieval"] * retrieval
            + CONF_WEIGHTS["coverage"] * coverage
            + CONF_WEIGHTS["hit"] * hit_signal)
    return round(conf, 6)


def _citations_from_hits(hits: list, k: int = TOP_CITATIONS_K) -> list:
    """citations=[{doc_id, version, seq, process}...top k]（S1 形状逐字）。"""
    return [{"doc_id": h["doc_id"], "version": h["version"], "seq": h["seq"],
             "process": h["process"]} for h in hits[:k]]


def _preferred_excerpt_line(text: str) -> str:
    """片段要点行：优先取「线内测试结论」等结论行，缺省退回首行。

    R-SECOM160 知识卡首行是批次编号，原实现只取首行会答成编号拼接；此处仍逐字
    摘录原文行、不生成新句，仅把业务结论行提到前面。无匹配时行为与旧版逐字一致。
    """
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    for keyword in ("线内测试结论：", "测试结论：", "结论："):
        for line in lines:
            if keyword in line:
                return line
    return lines[0]


def _answer_excerpt(conn, hits: list, k: int = TOP_CITATIONS_K) -> str:
    """top1..top3 片段要点行摘录（截取原文行，结论优先，去重保序，不生成新句）。"""
    pieces = []
    for h in hits[:k]:
        text = _chunk_text(conn, h["doc_id"], h["version"], h["seq"]) or ""
        line = _preferred_excerpt_line(text)
        if line and line not in pieces:
            pieces.append(line)
    return "；".join(pieces)


def _refusal(pack: dict, k: int, conf: float) -> dict:
    """拒答（S1）：话术=pack fallback_answer 复用（零新增），不编造不猜答。"""
    return {"answer": pack["fallback_answer"], "citations": [],
            "status": "unresolved", "refused": True, "k": k, "conf": conf}


def rag_answer(conn, query: str, tenant_id: str, now, pack: dict) -> dict:
    """S1 主入口：检索→置信度门→引用答案或拒答（纯函数层，零网络/零模型调用）。

    now=时钟注入透传（apps/factory 零本地钟直调）；pack=fallback 话术来源+
    数字溯源模板常量。返回 {answer, citations, status, refused, k, conf}。
    """
    hits = search_factory(conn, query, tenant_id, now, k=DEFAULT_K)
    n = len(hits)
    conf = _confidence(query, hits, conn)
    if not hits or conf < CONF_FLOOR:
        return _refusal(pack, n, conf)
    citations = _citations_from_hits(hits)
    if not citations:  # S1：citations 为空则不构成答案（强制带引用）
        return _refusal(pack, n, conf)
    answer = _answer_excerpt(conn, hits)
    sources = {_chunk_text(conn, h["doc_id"], h["version"], h["seq"])
               for h in hits}
    for key in _PACK_TEMPLATE_KEYS:
        if pack.get(key):
            sources.add(pack[key])
    for intent in pack.get("intents", []):
        if intent.get("answer_template"):
            sources.add(intent["answer_template"])
    verdict = validate_numbers(answer, sources)
    if not verdict["ok"]:  # S1：数字溯源校验失败=降级拒答（不静默放行）
        return _refusal(pack, n, conf)
    # S9（SEC1 T08）：出口脱敏（B finalize 同款语义）——溯源校验在前、脱敏在后
    #（校验针对原文数值，脱敏替换不改变已通过的数值判定）
    answer, _hits = mask_pii(answer)
    return {"answer": answer, "citations": citations, "status": "resolved",
            "refused": False, "k": n, "conf": conf}
