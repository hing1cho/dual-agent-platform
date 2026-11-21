r"""退款执行前置守卫+订单号解析（SEC1 T01，specs/sec1-safety-hardening specs.md
S1/S2/design §1；审计 ROUND1/ROUND2 Must 1/Must 2）。

**判定主干零触碰**（0003 铁律/变更单 SEC1 零授权判定层）：本模块=执行器/编排层
机制，在 judged 落盘后、退款执行器调用前由 chat 编排层调用；judge.py 零 diff。
词进包、机制进控制面（solutions/0003）：否定/疑问词表=pack 内 `refund_guard`
键（retail_aftersales.json 承载），本模块只承载匹配机制。

- `parse_order_id(text)`：S2 订单号解析口径（用户 2026-11-21 拍板=解析订单号，
  恒首单语义退役）——`SO-\d+-\d+` 形态首个命中，未命中=None。
- `refund_guard(text, pack)`：否定/疑问词表命中=拒绝执行退款（宁可转人工）；
  词表缺失（machining/maintenance/digital3c 无 refund intent）=零影响放行。
  返回 {"ok", "reason", "keyword"}；reason=refund_guard_hit（词表命中）。
"""
import re

ORDER_ID_RE = re.compile(r"SO-\d+-\d+")


def parse_order_id(text: str):
    r"""S2：文本中首个 `SO-\d+-\d+` 形态订单号；未命中 None（不猜不编造）。"""
    if not isinstance(text, str):
        return None
    m = ORDER_ID_RE.search(text)
    return m.group() if m else None


def refund_guard(text: str, pack: dict) -> dict:
    """S1 ①否定/疑问检测（judged 后执行器前调用）：词表命中=拒绝执行。

    词表=pack["refund_guard"]（缺失/形状非法=空词表→放行，A 侧包零影响）；
    命中返回 {"ok": False, "reason": "refund_guard_hit", "keyword": 命中词}；
    未命中 {"ok": True, "reason": None, "keyword": None}。
    """
    words = pack.get("refund_guard")
    if not isinstance(words, list):
        words = []
    hit = next((k for k in words if isinstance(k, str) and k and k in text),
               None)
    if hit is not None:
        return {"ok": False, "reason": "refund_guard_hit", "keyword": hit}
    return {"ok": True, "reason": None, "keyword": None}
