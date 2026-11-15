"""输出校验——数值溯源（F-05，B-S5 design §4）。

validate_numbers(answer, sources)：答案中每个数值 token（r'\\d+(?:\\.\d+)?'）
必须存在于本次渲染的来源集合（DB 字段值 + 场景包模板常量）；失败=该答案
被拒绝渲染（由 main.py finalize_answer 替换为 pack fallback——校验不可旁路，
不静默放行；判定/计量/审计语义不变）。
collect_sources(db, pack)：渲染来源收集（products/orders 字段串 + 元值串 +
包模板常量）；token 命中规则=token 是任一来源串的子串（订单号内数字段天然可溯源）。
"""
import re

NUM_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?")

_PACK_TEMPLATE_KEYS = ("escalation_answer", "block_answer", "fallback_answer")


def collect_sources(db, pack: dict) -> set:
    """渲染来源集合（design §4：DB 字段值 + 模板常量）。"""
    sources = set()
    for row in db.execute("SELECT id, name, price_cents, stock FROM products").fetchall():
        sources.update(str(c) for c in row)
        sources.add(f"{row[2] / 100:.2f}")  # price_yuan 渲染值
    for row in db.execute("SELECT id, product_id, status, amount_cents, created_at"
                          " FROM orders").fetchall():
        sources.update(str(c) for c in row)
        sources.add(f"{row[3] / 100:.2f}")  # 金额元值（模板可能展示）
    for key in _PACK_TEMPLATE_KEYS:
        if pack.get(key):
            sources.add(pack[key])
    for intent in pack.get("intents", []):
        if intent.get("answer_template"):
            sources.add(intent["answer_template"])
    return sources


def validate_numbers(answer: str, sources: set) -> dict:
    """纯函数：全部数值 token 可溯源 → {ok: True, offender: None}；
    任一 token 不在来源集合 → {ok: False, offender: token}。"""
    if not answer:
        return {"ok": True, "offender": None}
    for m in NUM_TOKEN_RE.finditer(answer):
        token = m.group()
        if not any(token in s for s in sources):
            return {"ok": False, "offender": token}
    return {"ok": True, "offender": None}
