"""三段式路由器（FR-B03，B-S6 specs.md S2 / design §1）。

route(text, db, pack, mode, *, request_id, tenant_id, config) -> 判定字典：
{segment: faq|rag|task|None, confidence, citations, task_signal, router_mode,
 degraded, degrade_reason, label}。

强信号序（规则版冻结，tests/test_dialogue_router.py 守护；任何重排=口径变更）：
1. 意图关键词（场景包 intents 数组序，首个命中）→ task（关键词=包内行业内容，
   控制面只读包，不自带词表——solutions/0001）；
2. 订单/商品 ID 模式（SO-nnn-nnn / P-nnn-nnn）→ task（核验路径信号）；
3. 检索强信号：strict-AND 命中且 bm25 ≤ ROUTE_FTS_SCORE_MAX → 顶部 doc_type
   定段（faq→faq 直答 / policy→rag）；policy 允许 OR 兜底达标（rag 召回），
   faq 仅 AND——OR 噪声不直答（冻结：eval unr 文本零 AND 命中，离线零回归）。
弱信号（检索命中未达标）+ mode=model → 经网关模型三分类（system prompt+
temperature=0，#14 C1 口径；fast→quality 链复用 B-S4）；失败降级规则路由，
degraded=true 留痕（S5，不静默）。mode=model 强信号短路不调模型（D1：路由
快档优先——既有网关验收 frozen calls 行数约束 + 阈值 #6 快档优先建议）。
低置信（< ROUTE_CONFIDENCE_FLOOR=0.55，provisional，B-S9 校准）→ segment=None
兜底（不硬答、不计费）。规则定段一律标"非模型判定"（铁律 9）。
"""
import json
import re
import sqlite3

from base.gateway.gateway import model_generate
from base.knowledge.search import search as knowledge_search

# 阈值（provisional，design §1；B-S9 黄金集复冻，改动=口径变更走变更单）
ROUTE_CONFIDENCE_FLOOR = 0.55
ROUTE_FTS_SCORE_MAX = -3.0  # bm25（FTS5 语义：更负=更相关）
TASK_KEYWORD_CONFIDENCE = 0.90
WEAK_SIGNAL_CONFIDENCE = 0.30
NO_SIGNAL_CONFIDENCE = 0.10
MODEL_CONF_WEIGHT = 0.8  # 置信组合：模型自评主导 + 检索弱信号修正
RETRIEVAL_CONF_WEIGHT = 0.2

ORDER_ID_RE = re.compile(r"SO-\d+-\d+")
PRODUCT_ID_RE = re.compile(r"P-\d+-\d+")

# 转人工原因枚举（specs/m3-supplement design §2；消费方=B-S11 看板"转人工原因分布"）
ESCALATION_REASONS = ("拦截词", "超权限", "低置信", "客户主动")


def escalation_reason(result: dict):
    """escalated 判定的转人工原因映射（只增函数，不碰既有判定逻辑）。

    从判定链既有信号（result.hits 命中层）映射：
    escalation 命中→客户主动（用户显式要求转人工/投诉升级）；block 命中→拦截词；
    fallback 命中→低置信（低置信兜底终态——pack fallback_status=escalated 时为
    escalated 判定；当前两个场景包 fallback_status 均为 unresolved，runtime 不触发，
    机制就绪）。无法归类（intent 命中/空 hits 等）→ None：由组装层（main.py
    judged detail 组装点）按口径缺省「客户主动」并写 warn 日志，不许空值。
    超权限信号（退款金额>自动上限=权限上限）不走 hits——由 D9 接线预判在 judged
    落盘前以 forced_reason 注入（specs/m3-supplement design §2"权限上限→超权限"）。
    """
    for h in result.get("hits") or []:
        if not h.get("hit"):
            continue
        if h.get("layer") == "escalation":
            return "客户主动"
        if h.get("layer") == "block":
            return "拦截词"
        if h.get("layer") == "fallback":
            return "低置信"
        break  # 首个命中层即停（判定链"命中即停"语义同源）
    return None

MODEL_LABEL = "非模型判定"  # 铁律 9：规则定段标注

# 分类 prompt（judge 口径 #14 C1：system prompt + temperature=0，gateway 落实）
CLASSIFY_SYSTEM_PROMPT = (
    "你是客服系统的意图路由器。判断用户消息应走的处理段，只输出一行 JSON，"
    '不输出任何其他文字：{"segment": "faq"|"rag"|"task"|null, '
    '"confidence": 0到1的小数}。segment 定义：faq=知识库常见问题可直答；'
    "rag=需基于政策/知识片段检索组织回答；task=售后任务型诉求"
    "（退款/换货/物流/订单/商品操作）；null=与知识库和售后无关。"
    "confidence=你对该判定的置信度。"
)

_VALID_SEGMENTS = ("faq", "rag", "task", None)


def _parse_classification(answer: str):
    """模型分类输出解析：返回 (segment, confidence)；非法即抛 ValueError。"""
    match = re.search(r"\{[^{}]*\}", answer or "", re.S)
    if not match:
        raise ValueError("no json object")
    obj = json.loads(match.group())
    segment = obj.get("segment")
    if segment not in _VALID_SEGMENTS:
        raise ValueError(f"invalid segment: {segment!r}")
    conf = float(obj.get("confidence"))
    if not 0.0 <= conf <= 1.0:
        raise ValueError(f"confidence out of range: {conf}")
    return segment, round(conf, 2)


def _conf_from_score(score: float) -> float:
    """bm25 → 置信映射：达标线 0.55 起，越相关越高，上限 0.90（确定性）。"""
    return round(min(0.90, ROUTE_CONFIDENCE_FLOOR
                     + (-score + ROUTE_FTS_SCORE_MAX) / 20.0), 2)


def _doc_type_map(db, doc_ids) -> dict:
    rows = db.execute(
        f"SELECT id, doc_type FROM knowledge_docs WHERE id IN "
        f"({','.join('?' for _ in doc_ids)})", tuple(doc_ids)).fetchall()
    return {r[0]: r[1] for r in rows}


def _run_search(db, text, allow_or_fallback: bool) -> list:
    try:
        return knowledge_search(db, text, allow_or_fallback=allow_or_fallback)
    except (ValueError, sqlite3.OperationalError):
        return []  # 空/超长/FTS 语法不可分词（如 ID 段）→ 无检索信号


def _citation(hit: dict, doc_type: str) -> dict:
    return {"doc_id": hit["doc_id"], "version": hit["version"], "seq": hit["seq"],
            "score": hit["score"], "doc_type": doc_type}


def _result(segment, confidence, citations=(), task_signal=None, router_mode="rule_stand_in",
            degraded=False, degrade_reason=None, retrieval_hits=(), classify_call=None):
    label = MODEL_LABEL if router_mode == "rule_stand_in" else None
    return {"segment": segment, "confidence": confidence,
            "citations": list(citations), "task_signal": task_signal,
            "router_mode": router_mode, "degraded": degraded,
            "degrade_reason": degrade_reason, "label": label,
            "retrieval_hits": list(retrieval_hits), "classify_call": classify_call}


def route(text: str, db, pack: dict, mode: str = "rule_stand_in", *,
          request_id=None, tenant_id=None, config=None) -> dict:
    """三段式路由判定（design §1 签名；model 模式需传 request_id/tenant_id/config）。"""
    # 1) 强信号：意图关键词（包内数组序）
    for intent in pack.get("intents", []):
        if any(k in text for k in intent.get("keywords", [])):
            return _result("task", TASK_KEYWORD_CONFIDENCE, task_signal="intent")
    # 2) 强信号：订单/商品 ID 模式（核验路径）
    if ORDER_ID_RE.search(text) or PRODUCT_ID_RE.search(text):
        return _result("task", TASK_KEYWORD_CONFIDENCE, task_signal="id")
    # 3) 检索信号
    strict = _run_search(db, text, allow_or_fallback=False)
    loose = _run_search(db, text, allow_or_fallback=True)
    top = strict[0] if strict else None
    strong = None
    if top is not None and top["score"] <= ROUTE_FTS_SCORE_MAX:
        strong = top
    elif loose and loose[0]["score"] <= ROUTE_FTS_SCORE_MAX \
            and _doc_type_map(db, [loose[0]["doc_id"]]).get(loose[0]["doc_id"]) == "policy":
        strong = loose[0]  # rag：policy OR 兜底达标（faq 无 OR 信号）
    if strong is not None:
        doc_type = _doc_type_map(db, [strong["doc_id"]]).get(strong["doc_id"])
        segment = "faq" if doc_type == "faq" else "rag"
        return _result(segment, _conf_from_score(strong["score"]),
                       [_citation(strong, doc_type)],
                       retrieval_hits=[strong])
    # 4) 弱信号 + model 模式 → 模型三分类（失败降级规则路由，S5）
    weak = bool(loose)
    if weak and mode == "model" and config is not None:
        gen = model_generate(request_id, tenant_id, config,
                             system=CLASSIFY_SYSTEM_PROMPT, user_prompt=text,
                             function="router_classify",
                             validator=_parse_classification)
        classify_call = {"ok": gen["ok"], "tier": gen["tier"], "usage": gen["usage"],
                         "cost_cents": gen["cost_cents"],
                         "degraded": gen["degraded"],
                         "degrade_reason": gen["degrade_reason"]}
        if gen["ok"]:
            segment, model_conf = gen["parsed"]
            conf = round(model_conf * MODEL_CONF_WEIGHT
                         + WEAK_SIGNAL_CONFIDENCE * RETRIEVAL_CONF_WEIGHT, 2)
            if conf >= ROUTE_CONFIDENCE_FLOOR and segment in ("faq", "rag", "task"):
                citations = ()
                retrieval_hits = ()
                if segment in ("faq", "rag"):
                    doc_type = _doc_type_map(db, [loose[0]["doc_id"]]).get(
                        loose[0]["doc_id"])
                    citations = (_citation(loose[0], doc_type),)
                    retrieval_hits = (loose[0],)
                return _result(segment, conf, citations, task_signal=None,
                               router_mode="model", degraded=gen["degraded"],
                               degrade_reason=gen["degrade_reason"],
                               retrieval_hits=retrieval_hits,
                               classify_call=classify_call)
            # 模型判定=低置信/None → 兜底（模型定段，无铁律 9 标注）
            return _result(None, conf, router_mode="model",
                           degraded=gen["degraded"],
                           degrade_reason=gen["degrade_reason"],
                           classify_call=classify_call)
        # 分类失败（key 未设/两档全败）→ 降级规则路由，degraded 留痕不静默
        return _result(None, WEAK_SIGNAL_CONFIDENCE if weak else NO_SIGNAL_CONFIDENCE,
                       router_mode="rule_stand_in", degraded=True,
                       degrade_reason=gen["degrade_reason"],
                       classify_call=classify_call)
    # 5) 规则模式 / 无信号 → 低置信兜底
    conf = WEAK_SIGNAL_CONFIDENCE if weak else NO_SIGNAL_CONFIDENCE
    return _result(None, conf)


# ============ 段答案构造（design §2；main.py 编排调用） ============

def faq_direct_answer(hit: dict, router_mode: str) -> str:
    """段1 FAQ 直答：chunk 内容引用渲染（引用 doc_id/version/seq；合成标注必带；
    规则定段加"非模型判定"——铁律 9）。chunk 文本=来源（数字溯源，T04 sources）。"""
    cite = f"（引用 {hit['doc_id']} v{hit['version']}#{hit['seq']:03d}，合成演示数据）"
    label = f"规则定段，{MODEL_LABEL}。" if router_mode == "rule_stand_in" else ""
    return f"{hit['text']}\n{cite}{label}"


def rag_rule_answer(hit: dict) -> str:
    """段2 RAG 规则版回答：片段原文引用渲染（非模型判定；片段=来源，数字溯源）。"""
    return (f"根据知识库《{hit['doc_title']}》：{hit['text']}"
            f"（引用 {hit['doc_id']} v{hit['version']}#{hit['seq']:03d}"
            f"，合成演示数据，检索回答，{MODEL_LABEL}）")


def rag_model_prompt(text: str, hits: list) -> tuple:
    """段2 RAG model 版 prompt（design §2：只许改写片段内容、禁止新增数字）。

    返回 (system, user)；片段在前（mock 回复=用户消息前缀 → 片段数字可溯源）。
    """
    system = ("你是客服知识助手。只允许用以下知识片段中的内容作答；"
              "禁止新增任何数字、订单号、商品名或片段没有的事实。"
              "只输出最终答案本身：金额题只给金额，状态题只给结论与必要字段；"
              "不要复述问题、商品名、来源说明或推理过程。")
    fragments = "\n".join(f"[{h['doc_id']} v{h['version']}#{h['seq']:03d}] {h['text']}"
                          for h in hits)
    user = f"{fragments}\n问题：{text}"
    return system, user
