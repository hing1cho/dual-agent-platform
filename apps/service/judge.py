"""三态判定（规则替身）：四级顺序 escalation → block → intent → fallback（docs/solutions/0003）。

判定顺序铁律（任何场景包不得重排，specs.md S2 / design §5）：
1. 命中包级 escalation_keywords → escalated + escalation_answer（优先于 block/intent）；
2. 否则命中包级 block_keywords → escalated + block_answer，不渲染任何意图模板，
   judged 日志 detail.intent=null（包级 block 是独立安全层，非"意图命中后的拦截"）；
3. 否则按 intents 数组序取首个命中 → resolved，渲染 answer_template（字段查库）；
4. 都未命中 → unresolved + fallback_answer。

answer 渲染数据源（design §5）：refund/logistics 取该租户 orders 表第一行；
product 取 products 表第一行；{price_yuan}=price_cents/100 保留两位小数。
字段必须查库，禁止硬编码进 answer。

B-S3（design §2）：返回值新增 hits 字段（判定依据暴露，只加字段不改判定逻辑）：
[{layer, hit, keyword, intent}]，layer ∈ escalation|block|intent|fallback。
只记实际被评估的层：命中层 hit=true（keyword=命中的词；intent 层记意图名），
被评估未命中 hit=false，命中即停、后续层不产生记录；fallback 是终态层，
走到即 hit=true。四级顺序、答案渲染、status/intent 语义逐字保持。
"""
from base.packs.loader import load_pack as _loader_load_pack


def load_pack(path: str) -> dict:
    """B-S7 specs.md S2：薄委托（签名不变）——schema v1 校验 + E6 platform
    校验下沉 base/packs/loader.py，本模块只保留判定逻辑（四级顺序铁律零改动）。
    """
    return _loader_load_pack(path, expect_platform="service")


def _first_order(db):
    return db.execute(
        "SELECT id, status FROM orders ORDER BY id LIMIT 1").fetchone()


def _first_product(db):
    return db.execute(
        "SELECT name, price_cents, stock FROM products ORDER BY id LIMIT 1").fetchone()


def _render(template: str, db) -> str:
    """按模板占位符渲染；数据一律查库，不编造。"""
    if "{order_id}" in template or "{order_status}" in template:
        order_id, order_status = _first_order(db)
        template = template.replace("{order_id}", order_id).replace("{order_status}", order_status)
    if "{product_name}" in template or "{price_yuan}" in template or "{stock}" in template:
        name, price_cents, stock = _first_product(db)
        template = (template.replace("{product_name}", name)
                    .replace("{price_yuan}", f"{price_cents / 100:.2f}")
                    .replace("{stock}", str(stock)))
    return template


def safety_check(text: str, pack: dict):
    """安全层前置检查（B-S6 specs.md S1）：escalation/block 关键词规则匹配，
    先于三段式路由执行——模型零参与（本模块为纯规则判定，不触及任何模型通路）。

    命中 → 返回与 judge() 四级判定完全一致的结果形状（hits 只含被评估层：
    escalation 命中=[命中行]；block 命中=[escalation 未命中行, 命中行]——与
    judge() 的"命中即停、前置层记 miss"行为逐字一致）；未命中 → None。
    """
    hit = next((k for k in pack["escalation_keywords"] if k in text), None)
    if hit is not None:
        return {"status": "escalated", "answer": pack["escalation_answer"],
                "intent": None,
                "hits": [{"layer": "escalation", "hit": True, "keyword": hit,
                          "intent": None}]}
    hit = next((k for k in pack["block_keywords"] if k in text), None)
    if hit is not None:
        return {"status": "escalated", "answer": pack["block_answer"],
                "intent": None,
                "hits": [{"layer": "escalation", "hit": False, "keyword": None,
                          "intent": None},
                         {"layer": "block", "hit": True, "keyword": hit,
                          "intent": None}]}
    return None


def judge(text: str, pack: dict, db) -> dict:
    """四级判定：escalation → block → intent → fallback。

    返回 {status, answer, intent, hits}（hits=判定依据暴露，design §2，只加字段）。
    """
    hits = []

    def _missed(layer: str) -> dict:
        return {"layer": layer, "hit": False, "keyword": None, "intent": None}

    # 1. escalation：人工专属词先于一切
    hit = next((k for k in pack["escalation_keywords"] if k in text), None)
    if hit is not None:
        hits.append({"layer": "escalation", "hit": True, "keyword": hit, "intent": None})
        return {"status": "escalated", "answer": pack["escalation_answer"],
                "intent": None, "hits": hits}
    hits.append(_missed("escalation"))
    # 2. 包级 block：独立安全层，命中即转人工、不渲染意图模板
    hit = next((k for k in pack["block_keywords"] if k in text), None)
    if hit is not None:
        hits.append({"layer": "block", "hit": True, "keyword": hit, "intent": None})
        return {"status": "escalated", "answer": pack["block_answer"],
                "intent": None, "hits": hits}
    hits.append(_missed("block"))
    # 3. intent：按包内数组序取首个命中
    for intent in pack["intents"]:
        hit = next((k for k in intent["keywords"] if k in text), None)
        if hit is not None:
            hits.append({"layer": "intent", "hit": True,
                         "keyword": hit, "intent": intent["name"]})
            return {"status": "resolved",
                    "answer": _render(intent["answer_template"], db),
                    "intent": intent["name"], "hits": hits}
    hits.append(_missed("intent"))
    # 4. fallback（终态层：走到即 hit=true）
    hits.append({"layer": "fallback", "hit": True, "keyword": None, "intent": None})
    return {"status": pack.get("fallback_status", "unresolved"),
            "answer": pack["fallback_answer"], "intent": None, "hits": hits}
