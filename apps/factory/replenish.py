"""A 补录工单机制（specs/a-m3-qa-eval S3/design §3；拒答→补录→复测闭环，FR-A04）。

状态机（design §3，唯一关闭出口=retest 机器判据——防"人改库绕过复测"）：
open --retest 绿（resolved+citations 非空）--> resolved(resolution=retest_green)
open --retest 仍拒/空 citations--> open（响应如实返回复测结果）
无人工关闭端点/无 won't-fix 语义（badcase 靶子机制 REF1 已有，域不同不混用）。

幂等建单：同租户同 query_text 存在 open 行→复用既有 id（不重复建行，S3）。
ID=WO-<租户号>-<4 位序>（契约 §1 工单前缀；租户号取 tenant_id 尾数字缺省 0，
KB-<租户号>-<3 位序> 同款规则）。时钟注入：created_at/resolved_at=注入 now
（契约 §3；apps/factory 零本地钟直调）。DDL=apps/factory 自持表
（design §3 列集逐字），seed.py 工厂系表同 DDL 增补（tasks T03 预授权）。
"""
import re

TICKETS_DDL = """
CREATE TABLE IF NOT EXISTS factory_replenish_tickets(
  id TEXT PRIMARY KEY, tenant_id TEXT, query_text TEXT, status TEXT,
  created_request_id TEXT, created_at TEXT, resolution TEXT,
  resolved_doc_id TEXT, resolved_at TEXT);
"""

_TICKET_COLUMNS = ("id", "tenant_id", "query_text", "status",
                   "created_request_id", "created_at", "resolution",
                   "resolved_doc_id", "resolved_at")


class TicketNotFound(Exception):
    """工单不存在或不属本租户（路由层映射 404 E_CROSS_TENANT，存在性不泄漏）。"""


def ensure_tickets_schema(conn) -> None:
    """幂等建表（apps/factory 自持；跨租户库首次触达时同样幂等生效）。"""
    conn.executescript(TICKETS_DDL)


def _tenant_no(tenant_id: str) -> str:
    n = re.search(r"(\d+)$", tenant_id)
    return n.group(1) if n else "0"


def _next_ticket_id(conn, tenant_id: str) -> str:
    """WO-<租户号>-<4 位序>；序号只增不复用（契约 §1，next_doc_id 同款规则）。"""
    row = conn.execute(
        "SELECT MAX(CAST(SUBSTR(id, -4) AS INTEGER)) FROM factory_replenish_tickets"
        " WHERE tenant_id=?", (tenant_id,)).fetchone()
    seq = (row[0] or 0) + 1
    return f"WO-{_tenant_no(tenant_id)}-{seq:04d}"


def open_ticket(conn, tenant_id: str, query_text: str, request_id: str,
                now) -> dict:
    """拒答建单（S3）：同租户同 query_text 存在 open 行→幂等复用；否则 INSERT。

    返回 {id, reused, query_text, status}；created_at=注入 now。
    """
    row = conn.execute(
        "SELECT id FROM factory_replenish_tickets"
        " WHERE tenant_id=? AND query_text=? AND status='open'",
        (tenant_id, query_text)).fetchone()
    if row is not None:
        return {"id": row[0], "reused": True, "query_text": query_text,
                "status": "open"}
    tid = _next_ticket_id(conn, tenant_id)
    conn.execute(
        "INSERT INTO factory_replenish_tickets(id, tenant_id, query_text, status,"
        " created_request_id, created_at) VALUES(?,?,?,'open',?,?)",
        (tid, tenant_id, query_text, request_id, now))
    conn.commit()
    return {"id": tid, "reused": False, "query_text": query_text,
            "status": "open"}


def _get_ticket(conn, tenant_id: str, ticket_id: str) -> dict:
    row = conn.execute(
        f"SELECT {', '.join(_TICKET_COLUMNS)} FROM factory_replenish_tickets"
        " WHERE id=? AND tenant_id=?", (ticket_id, tenant_id)).fetchone()
    if row is None:
        raise TicketNotFound(ticket_id)  # 跨租户与未知同响应（存在性不泄漏）
    return dict(zip(_TICKET_COLUMNS, row))


def list_tickets(conn, tenant_id: str) -> list:
    """本租户工单列表（tenant 谓词入库查询，S3）；id 序确定性。"""
    rows = conn.execute(
        f"SELECT {', '.join(_TICKET_COLUMNS)} FROM factory_replenish_tickets"
        " WHERE tenant_id=? ORDER BY id", (tenant_id,)).fetchall()
    return [dict(zip(_TICKET_COLUMNS, r)) for r in rows]


def retest(conn, ticket_id: str, tenant_id: str, now, rag_fn) -> dict:
    """同题复测（S3 唯一关闭出口）：以工单 query_text 原文重跑 RAG 路径。

    rag_fn(query_text)→ 答出（status=resolved 且 citations 非空，S1 空 citations
    不构成答案）→ UPDATE resolved/retest_green/resolved_doc_id=首引用/resolved_at=
    注入 now；否则保持 open。返回 {ticket_id, ticket_status, resolution,
    rag=<复测结果>}（响应如实，不编造）。
    """
    ensure_tickets_schema(conn)
    ticket = _get_ticket(conn, tenant_id, ticket_id)
    result = rag_fn(ticket["query_text"])
    citations = result.get("citations") or []
    if result.get("status") == "resolved" and citations:
        resolved_doc_id = citations[0]["doc_id"]
        conn.execute(
            "UPDATE factory_replenish_tickets SET status='resolved',"
            " resolution='retest_green', resolved_doc_id=?, resolved_at=?"
            " WHERE id=?", (resolved_doc_id, now, ticket_id))
        conn.commit()
        return {"ticket_id": ticket_id, "ticket_status": "resolved",
                "resolution": "retest_green", "rag": result}
    return {"ticket_id": ticket_id, "ticket_status": "open",
            "resolution": None, "rag": result}
