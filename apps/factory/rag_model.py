"""工厂 RAG 模型改写段（opt-in，仅在租户 gateway_mode=model 时生效）。

定位：rag_answer 仍负责检索、置信度门、citations 与数字溯源；本模块只把命中的
片段交给 gateway 的真模型做"只改写不新增"的回答润色。模型输出失败/不可溯源/
含未授权数字 → 返回 None，调用方保留规则摘录答案，不静默放行。
"""
from __future__ import annotations

from base.gateway.gateway import model_generate
from base.security.mask import mask_pii
from base.security.validate import validate_numbers

SYSTEM_PROMPT = (
    "你是工厂质量知识助手。只允许改写给定知识片段的内容作答；"
    "禁止新增任何数字、日期、批次号或片段中没有的事实；"
    "必须直接给出线内测试结论，不要复述批次编号。"
)


def rewrite_from_citations(conn, rag: dict, query: str, tenant_id: str,
                           request_id: str, config: dict, pack: dict) -> dict | None:
    """模型改写成功才返回元数据；任何失败返回 None（保留规则答案）。"""
    if not rag or rag.get("refused") or not config \
            or config.get("gateway_mode") != "model":
        return None
    citations = rag.get("citations") or []
    if not citations:
        return None
    texts = []
    for cit in citations:
        row = conn.execute(
            "SELECT text FROM knowledge_chunks WHERE doc_id=? AND version=? AND seq=?",
            (cit.get("doc_id"), cit.get("version"), cit.get("seq"))).fetchone()
        if row and row[0]:
            texts.append(row[0])
    if not texts:
        return None
    sources = set(texts)
    for key in ("escalation_answer", "block_answer", "fallback_answer"):
        if pack.get(key):
            sources.add(pack[key])
    for intent in pack.get("intents", []):
        if intent.get("answer_template"):
            sources.add(intent["answer_template"])
    fragments = "\n---\n".join(texts)[:3000]
    user_prompt = f"知识片段：\n{fragments}\n\n问题：{query}\n只输出答案："
    result = model_generate(request_id=request_id, tenant_id=tenant_id,
                            config=config, system=SYSTEM_PROMPT,
                            user_prompt=user_prompt, function="factory_rag")
    if not result.get("ok"):
        return None
    answer = (result.get("answer") or "").strip()
    if not answer or not validate_numbers(answer, sources)["ok"]:
        return None
    answer, _ = mask_pii(answer)
    return {"answer": answer, "tier": result.get("tier"),
            "model": result.get("tier"), "degraded": result.get("degraded", False),
            "degrade_reason": result.get("degrade_reason"),
            "usage": result.get("usage"), "cost_cents": result.get("cost_cents")}
