"""多轮实体引用解析（CHANGE-PLAN-MT15-REF-ARCH-v1 T02，纯函数）。

职责：在**运行时同 session 历史窗口**中定位上一轮实体，注入当前文本前缀，
使下游 judge 渲染/路由核验使用真实引用实体，而非种子库第一行。

防作弊铁律（CHANGE-PLAN §四）：
- 实体来源只有两个入参——window（assemble_window 已按 session_id 硬隔离）
  与 db（orders/products 权威字段）；零文件读取、零 expected/golden 接触。
- 零 RNG、零隐藏状态、零跨 session 查询（不查 messages 表全表）。
- window 为空/当前 text 已含显式实体/已含 ref 前缀/无任何匹配 → 原样返回，
  单轮行为逐字不变。

返回前缀形状：f"[ref {id} {name_or_status}] {原text}"。
"""
import re

from base.dialogue.router import ORDER_ID_RE, PRODUCT_ID_RE

# 幂等检测：text 开头已带自身注入的 [ref ...] 前缀（含其后空白）→ 原样返回
_REF_PREFIX_RE = re.compile(r"^\[ref\s+[^\]\s]+\s+[^\]]*\]\s*")


def resolve_reference(text: str, window: list | None, db) -> str:
    """从 window 的 user 行（turn_seq 倒序）解析最近一轮实体并注入前缀。

    订单：ORDER_ID_RE 命中历史文本 → 查 orders 取 (id, status)；查得到才注入。
    商品：PRODUCT_ID_RE 命中历史文本 → 查 products 取 (id, name)；无 ID 则取
    products.name 作为历史文本子串的最长名称匹配；查得到才注入。
    """
    # 1) window 为空 / None → 单轮行为逐字不变
    if not window:
        return text
    # 2) 当前 text 已含显式实体 → 原样返回（不重复注入）
    if ORDER_ID_RE.search(text) or PRODUCT_ID_RE.search(text):
        return text
    # 3) 已含自身 ref 前缀 → 幂等原样返回
    if _REF_PREFIX_RE.match(text):
        return text

    # 4) 只取 user 行，按 turn_seq 倒序（最近一轮优先）；turn_seq 缺省 0
    #    保证缺失该字段的调用方仍能确定性工作（不改变既有单轮行为）
    user_rows = [row for row in window if row.get("role") == "user"]
    user_rows.sort(key=lambda row: row.get("turn_seq") or 0, reverse=True)

    for row in user_rows:
        history_text = row.get("text") or ""

        # 4a) 订单：ID 模式命中 → 按 id 查权威表
        m = ORDER_ID_RE.search(history_text)
        if m is not None:
            found = db.execute(
                "SELECT id, status FROM orders WHERE id=?", (m.group(),)
            ).fetchone()
            if found is not None:
                return f"[ref {found[0]} {found[1]}] {text}"

        # 4b) 商品：优先 ID 模式；无 ID 再取 name 最长子串匹配
        m = PRODUCT_ID_RE.search(history_text)
        if m is not None:
            found = db.execute(
                "SELECT id, name FROM products WHERE id=?", (m.group(),)
            ).fetchone()
            if found is not None:
                return f"[ref {found[0]} {found[1]}] {text}"
        else:
            candidates = db.execute(
                "SELECT id, name FROM products"
            ).fetchall()
            matched = [row for row in candidates
                       if row[1] and row[1] in history_text]
            if matched:
                # 最长名称优先（防短名误命中），同长按 id 排序保证确定性
                best = max(matched, key=lambda row: (len(row[1]), row[0]))
                return f"[ref {best[0]} {best[1]}] {text}"

    # 5) 无任何匹配 → 原样返回
    return text
