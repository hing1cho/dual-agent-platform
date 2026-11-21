"""输出校验——数值溯源（F-05，B-S5 design §4）。

validate_numbers(answer, sources)：答案中每个数值 token（NUM_TOKEN_RE，整数/小数）
必须存在于本次渲染的来源集合（DB 字段值 + 场景包模板常量）；失败=该答案
被拒绝渲染（由 main.py finalize_answer 替换为 pack fallback——校验不可旁路，
不静默放行；判定/计量/审计语义不变）。
collect_sources(db, pack)：渲染来源收集（products/orders 字段串 + 元值串 +
包模板常量）；token 命中规则=token 是任一来源串的子串（订单号内数字段天然可溯源）。
"""
import re

NUM_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?")

# SEC1 T09/S10 单位边界（探针⑬）：数字后随（可含空白）单位字符 ∈ {元,天,小时}
# 时须在来源集合命中"数字+单位"连续串（裸子串规则对带单位数值失效=审计 2.9）
UNIT_CHARS = "元天小"


def _unit_after(answer: str, m_end: int):
    i = m_end
    while i < len(answer) and answer[i] in " \t":
        i += 1
    if i < len(answer) and answer[i] in UNIT_CHARS:
        return answer[i]
    return None


_PACK_TEMPLATE_KEYS = ("escalation_answer", "block_answer", "fallback_answer")


def collect_sources(db, pack: dict) -> set:
    """渲染来源集合（design §4：DB 字段值 + 模板常量）。"""
    sources = set()
    for row in db.execute("SELECT id, name, price_cents, stock FROM products").fetchall():
        sources.update(str(c) for c in row)
        sources.add(f"{row[2] / 100:.2f}")  # price_yuan 渲染值
        sources.add(f"{row[2] / 100:.2f} 元")  # SEC1 单位边界配套（加法）: "{price_yuan} 元" 模板渲染形态
    for row in db.execute("SELECT id, product_id, status, amount_cents, created_at"
                          " FROM orders").fetchall():
        sources.update(str(c) for c in row)
        sources.add(f"{row[3] / 100:.2f}")  # 金额元值（模板可能展示）
        sources.add(f"{row[3] / 100:.2f} 元")  # SEC1 单位边界配套（加法）
    for key in _PACK_TEMPLATE_KEYS:
        if pack.get(key):
            sources.add(pack[key])
    for intent in pack.get("intents", []):
        if intent.get("answer_template"):
            sources.add(intent["answer_template"])
    return sources


def validate_numbers(answer: str, sources: set, sources_extra: set = None) -> dict:
    """纯函数：全部数值 token 可溯源 → {ok: True, offender: None}；
    任一 token 不在来源集合 → {ok: False, offender: token}。
    B-S6 扩展（design §3，签名加可选参数）：sources_extra=核验服务返回值集合
    （base/orders/service.collect_verification_sources），并入同一溯源判定——
    扩展只增来源、不弱化拒绝（extra 之外数字照拒，E8）。"""
    if not answer:
        return {"ok": True, "offender": None}
    extra = sources_extra or ()
    for m in NUM_TOKEN_RE.finditer(answer):
        token = m.group()
        unit = _unit_after(answer, m.end())
        if unit:
            # SEC1 S10：带单位数值须溯源"数字+单位"连续串（裸子串不认）
            pat = re.compile(re.escape(token) + r"\s*" + re.escape(unit))
            if not any(pat.search(s) for s in sources) \
                    and not any(pat.search(s) for s in extra):
                return {"ok": False, "offender": token}
        elif not any(token in s for s in sources) \
                and not any(token in s for s in extra):
            return {"ok": False, "offender": token}
    return {"ok": True, "offender": None}
