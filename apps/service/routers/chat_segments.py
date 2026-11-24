"""chat 域：三段式段函数+答案统一出口（REF1 T10 自 design §3 ⑥ chat.py 范围
二级切分 D-T10-1——chat.py 与本文件合计承载 chat+segments+finalize+wiring，
拆分动机=S3 全仓 files_over_400=0 体检判据；函数原文自 main.py 逐字搬移零 diff；
判定语义/审计形状/错误包络逐位不变）。"""
from base.dialogue.router import (
    ORDER_ID_RE,
    PRODUCT_ID_RE,
    faq_direct_answer,
    rag_model_prompt,
    rag_rule_answer,
)
from base.gateway.gateway import model_generate
from base.orders.service import verify_order, verify_product
from base.security.mask import mask_pii
from base.security.validate import validate_numbers


def finalize_answer(answer: str, sources: set, fallback_answer: str,
                    sources_extra: set = None) -> str:
    """chat 答案统一出口（F-05，B-S5 design §4）：渲染后、返回前调用。

    1) 数值溯源校验：任一数值 token 不可溯源 → 整条答案降级为 pack fallback
       （校验不可旁路，不静默放行；判定/计量/审计语义不变——被替换答案仍按
       原判定计量，诚实矩阵标注"校验失败=答案降级"）。B-S6（design §3）：
       sources=渲染模板常量+DB 字段值+检索片段文本；sources_extra=核验服务返回
       值集合——答案数字唯一来源=检索片段/系统核验，签名加可选参数零改动。
    2) PII 脱敏：中文模式表薄层（S7），命中片段替换 ***。
    """
    check = validate_numbers(answer, sources, sources_extra=sources_extra)
    if not check["ok"]:
        answer = fallback_answer
    masked, _ = mask_pii(answer)
    return masked


def _stand_in_result(status: str, answer: str, intent, mode: str, *,
                     degraded=False, degrade_reason=None) -> dict:
    """非网关段（faq/rag 规则版/核验段）结果形状：与 gateway_reply stand_in 分支
    字段逐字对齐（mode=租户配置档位；answer_source=实际答案来源 rule_stand_in）。"""
    return {"status": status, "answer": answer, "intent": intent,
            "hits": [{"layer": "route", "hit": True, "keyword": None,
                      "intent": intent}],
            "mode": mode, "answer_source": "rule_stand_in", "model": None,
            "degraded": degraded, "degrade_reason": degrade_reason,
            "usage": {"prompt_tokens": None, "completion_tokens": None},
            "cost_cents": None}


def _faq_segment(db, route_result: dict, mode: str):
    """段1 FAQ 直答（design §2）：chunk 内容引用渲染；片段文本入溯源来源。"""
    hit = route_result["retrieval_hits"][0]
    answer = faq_direct_answer(hit, route_result["router_mode"])
    return _stand_in_result("resolved", answer, "faq", mode), (hit["text"],)


def _rag_segment(request_id, tenant_id, config, mode: str, text: str,
                 route_result: dict, window=None):
    """段2 RAG 回答（design §2）：mode=model 经模型基于片段生成（禁止新增数字），
    失败降级规则版（degraded 留痕不静默，S5）；片段文本入溯源来源。
    B-S14 T03（specs/b-s14-multiturn design §3）：window=窗口装配器输出（可 None）
    ——mode=model 分支经 model_generate(history=window) 传入多轮上下文；判定零触碰
    （护栏 3），None=既有单条 user 行为逐字。"""
    hits = route_result["retrieval_hits"]
    gen = None
    if mode == "model":
        system, user = rag_model_prompt(text, hits)
        gen = model_generate(request_id, tenant_id, config, system=system,
                             user_prompt=user, function="router_rag",
                             history=window)
    if gen is not None and gen["ok"]:
        result = _stand_in_result("resolved", gen["answer"] + "（合成演示数据）",
                                  "rag", mode)
        result["answer_source"] = "model"
        result["model"] = gen["tier"]
        result["degraded"] = gen["degraded"]
        result["degrade_reason"] = gen["degrade_reason"]
        result["usage"] = gen["usage"]
        result["cost_cents"] = gen["cost_cents"]
        return result, tuple(h["text"] for h in hits)
    # 规则版（rule 模式；或 model 降级——degraded=true 留痕不静默，S5）
    answer = rag_rule_answer(hits[0])
    return (_stand_in_result("resolved", answer, "rag", mode,
                             degraded=gen is not None,
                             degrade_reason=gen["degrade_reason"] if gen else None),
            (hits[0]["text"],))


def _verify_segment(text: str, db, mode: str):
    """段3 订单/商品核验回答（FR-B04 S3：数值唯一来源=核验服务；不存在不编造）。"""
    m = ORDER_ID_RE.search(text)
    if m:
        v = verify_order(db, m.group())
        if v:
            answer = (f"订单 {v['order_id']} 当前状态：{v['status']}，"
                      f"金额 {v['amount_cents'] / 100:.2f} 元"
                      "（合成演示数据，核验服务返回）。")
        else:
            return (_stand_in_result(
                "unresolved",
                "未查到该订单（合成演示数据，核验服务无记录）。已记录，可转人工处理。",
                None, mode), ())
        return _stand_in_result("resolved", answer, None, mode), ()
    v = verify_product(db, PRODUCT_ID_RE.search(text).group())
    if v:
        answer = (f"商品 {v['name']}：价格 {v['price_cents'] / 100:.2f} 元，"
                  f"库存 {v['stock']}（合成演示数据，核验服务返回）。")
        return _stand_in_result("resolved", answer, None, mode), ()
    return (_stand_in_result(
        "unresolved",
        "未查到该商品（合成演示数据，核验服务无记录）。已记录，可转人工处理。",
        None, mode), ())


