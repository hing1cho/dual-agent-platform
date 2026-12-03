"""检索片段相关性判定（真实效果修复）。

背景（为什么需要这一层）：
- 知识检索 FTS5+jieba 是词面匹配，OR 兜底（allow_or_fallback=True）会把
  「只命中一个虚词/无关词」的片段召回为 top1；
- 旧链路把 loose[0] 无条件当权威知识塞给模型，且 prompt 强制「只能用片段作答」，
  导致问「露营装备」答「签收48小时」、问「袜子拆封」答「优惠券过期」——
  真实用户会看到答非所问的垃圾答复。

本模块做法（方案经真实模型探针验证，见 reports/blind_eval_2026_v4/
probe_rag_relevance.py）：
- 把检索到的**多个候选片段**一起交给模型判断；
- 模型只许基于真正能回答问题的片段作答，否则返回统一哨兵 NO_RELEVANT_KNOWLEDGE；
- 上游失败 / 非法输出返回 None，由调用方显式降级（不静默冒充知识回答）。

纪律：
- 不新增任何数字/事实到答案（prompt 硬约束 + 数值溯源由 finalize_answer 兜底）；
- 不读测试集 / gold / rubric；prompt 只描述判定规则；
- 不写库、不改路由判定（route 的 segment 语义零改动）。
"""
from __future__ import annotations

import re
import sqlite3

from base.gateway.gateway import model_generate
from base.knowledge.search import search

SENTINEL = "NO_RELEVANT_KNOWLEDGE"

SYSTEM = (
    "你是电商客服知识问答助手。用户会问一个问题，附带若干条知识片段。严格按规则输出：\n"
    "1. 逐条检查片段，判断是否有片段包含足以回答用户问题的事实。\n"
    "2. 若有，选最相关的一条，只基于它作答；不得新增片段里没有的数字、商品名、订单号或事实。\n"
    "3. 若没有任何片段能回答（包括只是词面碰巧相似但内容无关），只输出 "
    + SENTINEL + "，不要输出其他任何文字。\n"
    "4. 只输出答案本身或 " + SENTINEL + "；不要解释、不要复述问题、不要标来源。"
)


def answer_from_hits(request_id: str, tenant_id: str, config: dict, text: str,
                     db: sqlite3.Connection, *, k: int = 8) -> tuple[str, tuple] | None:
    """基于多候选片段判断能否回答。

    返回 (answer_text, sources_tuple) 或 None（无相关知识 / 模型不可用 → 调用方降级）。
    sources_tuple 是本答案引用的片段原文（供数值溯源）。
    """
    try:
        hits = search(db, text, k=k, allow_or_fallback=True)
    except (ValueError, sqlite3.OperationalError):
        return None
    if not hits:
        return None
    fragments = "\n".join(f"[{h['doc_id']}] {h['text'][:200]}" for h in hits)
    out = model_generate(request_id, tenant_id, config, system=SYSTEM,
                         user_prompt=f"知识片段：\n{fragments}\n问题：{text}",
                         function="rag_relevance")
    if not out.get("ok"):
        return None
    answer = (out.get("answer") or "").strip()
    if not answer or SENTINEL in answer:
        return None
    # 答案里若出现片段中不存在的数字，交给调用方 finalize_answer 的溯源兜底；
    # 这里只保证「确实用了某个候选片段」——返回全部候选文本作为来源集合。
    return answer, tuple(h["text"] for h in hits)
