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
"""
import json


def load_pack(path: str) -> dict:
    """加载场景包并校验 platform（E6 预演：包不跨产品混装）。"""
    with open(path, encoding="utf-8") as f:
        pack = json.load(f)
    if pack.get("platform") != "service":
        raise ValueError(f"场景包 platform 校验失败: {pack.get('platform')!r} != 'service'")
    return pack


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


def judge(text: str, pack: dict, db) -> dict:
    """四级判定：escalation → block → intent → fallback。返回 {status, answer, intent}。"""
    # 1. escalation：人工专属词先于一切
    if any(k in text for k in pack["escalation_keywords"]):
        return {"status": "escalated", "answer": pack["escalation_answer"], "intent": None}
    # 2. 包级 block：独立安全层，命中即转人工、不渲染意图模板
    if any(k in text for k in pack["block_keywords"]):
        return {"status": "escalated", "answer": pack["block_answer"], "intent": None}
    # 3. intent：按包内数组序取首个命中
    for intent in pack["intents"]:
        if any(k in text for k in intent["keywords"]):
            return {"status": "resolved",
                    "answer": _render(intent["answer_template"], db),
                    "intent": intent["name"]}
    # 4. fallback
    return {"status": pack.get("fallback_status", "unresolved"),
            "answer": pack["fallback_answer"], "intent": None}
