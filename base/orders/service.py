"""合成订单服务（FR-B04 数字核验，B-S6 specs.md S3 / design §3）。

核验服务=数字类回答（价格/库存/订单状态/金额）的唯一数值来源：
- verify_order(db, order_id) / verify_product(db, product_id)：纯函数查租户库
  （连接由调用方经 open_tenant_db 受控入口取得——租户隔离=per-tenant DB 结构性）；
  正常返回 {exists: True, ...}；不存在/核验失败/非法入参返回 None（S3：不编造、
  不输出猜测数值）。参数化 SQL，无字符串拼接。
- collect_verification_sources(db)：核验结果集合（全量字段值串 + 元值串），
  喂 validate_numbers 的 sources_extra（design §3；T04 接入 finalize_answer）。
零新增依赖，仅标准库。
"""
_ORDER_COLS = "id, product_id, status, amount_cents"
_PRODUCT_COLS = "id, name, price_cents, stock"


def _valid_id(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def verify_order(db, order_id):
    """核验订单：存在→{exists, order_id, status, amount_cents}；否则 None。"""
    if not _valid_id(order_id):
        return None
    row = db.execute(
        f"SELECT {_ORDER_COLS} FROM orders WHERE id=?", (order_id,)).fetchone()
    if row is None:
        return None
    return {"exists": True, "order_id": row[0], "status": row[2],
            "amount_cents": row[3]}


def verify_product(db, product_id):
    """核验商品：存在→{exists, product_id, name, price_cents, stock}；否则 None。"""
    if not _valid_id(product_id):
        return None
    row = db.execute(
        f"SELECT {_PRODUCT_COLS} FROM products WHERE id=?", (product_id,)).fetchone()
    if row is None:
        return None
    return {"exists": True, "product_id": row[0], "name": row[1],
            "price_cents": row[2], "stock": row[3]}


def collect_verification_sources(db) -> set:
    """核验结果集合（design §3：核验服务返回 ∪ 渲染模板常量的核验侧）。

    全量 products/orders 字段值串 + price/amount 元值（两位小数，与渲染层
    round-half-up 口径一致）；token 命中规则=validate_numbers 的子串匹配。
    """
    sources = set()
    for row in db.execute(
            f"SELECT {_PRODUCT_COLS} FROM products").fetchall():
        sources.update(str(c) for c in row)
        sources.add(f"{row[2] / 100:.2f}")
        sources.add(f"{row[2] / 100:.2f} 元")  # SEC1 单位边界配套（加法）
    for row in db.execute(
            f"SELECT {_ORDER_COLS} FROM orders").fetchall():
        sources.update(str(c) for c in row)
        sources.add(f"{row[3] / 100:.2f}")
        sources.add(f"{row[3] / 100:.2f} 元")  # SEC1 单位边界配套（加法）
    return sources
