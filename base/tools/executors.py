"""真实工具执行器：全部落在 per-tenant SQLite 沙库，无外部 API 伪调用。

只读工具：verify_order / verify_product / get_logistics / get_refund_status /
get_after_sales / get_ecard_balance / get_invoice_status / get_account_status / search_kb
写工具：execute_refund（仅≤100元）与各类 pending 申请/工单/转人工/审计工具。
"""
from __future__ import annotations

import json
import uuid

from base import clock
from base.knowledge.search import search as kb_search
from base.orders.refund_executor import (
    REFUND_AUTO_LIMIT_CENTS,
    execute_refund,
    open_dispute,
)
from base.orders.service import verify_order, verify_product
from base.tools.schema import ensure_tool_schema
from base.workflow.closure import (
    create_after_sales,
    ensure_schema as ensure_closure_schema,
    get_after_sales as _get_after_sales_row,
    iso,
)
from base.workflow.handoff import create_handoff
from base.workflow.labels import write_label


def result(status, data=None, summary=None, state_before=None, state_after=None,
           error=None) -> dict:
    return {"status": status, "data": data or {}, "summary": summary or status,
            "state_before": state_before, "state_after": state_after,
            "error": error}


def _need(args: dict, *names: str) -> None:
    for n in names:
        if args.get(n) in (None, "", [], {}):
            raise ValueError(f"缺少必填参数: {n}")


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


# ---------------- 只读工具 ----------------

def tool_verify_order(db, args, ctx):
    _need(args, "order_id")
    v = verify_order(db, args["order_id"])
    return result("ok" if v else "not_found", v or {},
                  "订单核验成功" if v else "未查到该订单，不编造")


def tool_verify_product(db, args, ctx):
    _need(args, "product_id")
    v = verify_product(db, args["product_id"])
    return result("ok" if v else "not_found", v or {},
                  "商品核验成功" if v else "未查到该商品，不编造")


def tool_get_logistics(db, args, ctx):
    _need(args, "order_id")
    row = db.execute(
        "SELECT tracking_no, carrier, status, eta, actual_delivery, events_json"
        " FROM logistics_shipments WHERE order_id=?", (args["order_id"],)
    ).fetchone()
    if not row:
        return result("not_found", {}, "未查到该订单物流档案，不编造轨迹")
    data = {"order_id": args["order_id"], "tracking_no": row[0],
            "carrier": row[1], "status": row[2], "eta": row[3],
            "actual_delivery": row[4], "events": json.loads(row[5] or "[]"),
            "source": "sandbox"}
    return result("ok", data, f"物流状态：{row[2]}（本地沙库，非承运商实时数据）")


def tool_get_refund_status(db, args, ctx):
    ensure_closure_schema(db)
    if args.get("request_id"):
        rows = db.execute(
            "SELECT request_id, order_id, amount_cents, status, created_at"
            " FROM refunds WHERE request_id=?", (args["request_id"],)
        ).fetchall()
    elif args.get("order_id"):
        rows = db.execute(
            "SELECT request_id, order_id, amount_cents, status, created_at"
            " FROM refunds WHERE order_id=? ORDER BY created_at DESC", (args["order_id"],)
        ).fetchall()
    else:
        raise ValueError("request_id 或 order_id 至少传一个")
    data = [{"request_id": r[0], "order_id": r[1], "amount_cents": r[2],
             "status": r[3], "created_at": r[4]} for r in rows]
    return result("ok" if data else "not_found", {"refunds": data},
                  f"查到 {len(data)} 条退款记录" if data else "未查到退款记录")


def tool_get_after_sales(db, args, ctx):
    ensure_closure_schema(db)
    clauses, vals = [], []
    for col in ("after_sales_id", "order_id", "session_id"):
        if args.get(col):
            clauses.append(f"{col}=?")
            vals.append(args[col])
    if not clauses:
        raise ValueError("after_sales_id / order_id / session_id 至少传一个")
    row = db.execute(
        "SELECT id, session_id, order_id, state, opened_at, closed_at"
        " FROM after_sales WHERE " + " OR ".join(clauses) +
        " ORDER BY opened_at DESC LIMIT 1", vals
    ).fetchone()
    if not row:
        return result("not_found", {}, "未查到售后单，不编造进度")
    data = dict(zip(("after_sales_id", "session_id", "order_id", "state",
                     "opened_at", "closed_at"), row))
    return result("ok", data, f"售后单状态：{data['state'] or '未受理'}")


def tool_get_ecard_balance(db, args, ctx):
    _need(args, "card_id")
    row = db.execute("SELECT owner_ref, balance_cents FROM ecards WHERE card_id=?",
                     (args["card_id"],)).fetchone()
    if not row:
        return result("not_found", {}, "未查到该 E 卡，不编造余额")
    return result("ok", {"card_id": args["card_id"], "owner_ref": row[0],
                         "balance_cents": row[1], "source": "sandbox"},
                  "E 卡余额来自本地沙库")


def tool_get_invoice_status(db, args, ctx):
    ensure_tool_schema(db)
    clauses, vals = ["kind='invoice'"], []
    for col in ("request_id", "order_id"):
        if args.get(col):
            clauses.append(f"{col}=?")
            vals.append(args[col])
    if len(clauses) == 1:
        raise ValueError("request_id 或 order_id 至少传一个")
    rows = db.execute(
        "SELECT id, request_id, order_id, payload_json, status, created_at"
        " FROM change_requests WHERE " + " AND ".join(clauses) +
        " ORDER BY created_at DESC", vals
    ).fetchall()
    data = [{"id": r[0], "request_id": r[1], "order_id": r[2],
             "payload": json.loads(r[3] or "{}"), "status": r[4],
             "created_at": r[5]} for r in rows]
    return result("ok" if data else "not_found", {"invoices": data},
                  f"查到 {len(data)} 条发票申请" if data else "未查到发票申请")


def tool_get_account_status(db, args, ctx):
    ensure_tool_schema(db)
    clauses, vals = [], []
    for col in ("session_id", "action"):
        if args.get(col):
            clauses.append(f"{col}=?")
            vals.append(args[col])
    if not clauses:
        raise ValueError("session_id 或 action 至少传一个")
    rows = db.execute(
        "SELECT id, action, status, created_at FROM account_requests WHERE " +
        " AND ".join(clauses) + " ORDER BY created_at DESC", vals
    ).fetchall()
    data = [{"id": r[0], "action": r[1], "status": r[2],
             "created_at": r[3]} for r in rows]
    return result("ok" if data else "not_found", {"requests": data},
                  f"查到 {len(data)} 条账号申请" if data else "未查到账号申请")


def tool_search_kb(db, args, ctx):
    """FTS 检索；纯数字/短码等无有效 token 时降级为参数化 LIKE 实查。"""
    _need(args, "query")
    query = args["query"]
    k = int(args.get("k", 3))
    strict = bool(args.get("strict", False))  # 生产严格口径：虚词 OR 兜底不算命中
    try:
        hits = kb_search(db, query, k, allow_or_fallback=not strict)
    except ValueError:
        rows = db.execute(
            "SELECT d.id, d.title, c.version, c.seq, c.text, c.injection_flag,"
            " c.pii_flag FROM knowledge_chunks c"
            " JOIN knowledge_docs d ON d.id=c.doc_id AND c.version=d.current_version"
            " WHERE d.status='published' AND c.text LIKE ?"
            " ORDER BY d.id, c.seq LIMIT ?", (f"%{query}%", k)
        ).fetchall()
        hits = [{"doc_id": r[0], "doc_title": r[1], "version": r[2], "seq": r[3],
                 "text": r[4], "injection_flag": r[5], "pii_flag": r[6],
                 "score": None, "fallback": "like"} for r in rows]
    return result("ok" if hits else "not_found", {"hits": hits},
                  f"知识检索命中 {len(hits)} 条")


# ---------------- 写工具 ----------------

def tool_execute_refund(db, args, ctx):
    _need(args, "order_id", "amount_cents")
    amount = int(args["amount_cents"])
    if amount <= 0:
        raise ValueError("amount_cents 必须为正整数")
    ensure_closure_schema(db)
    row = verify_order(db, args["order_id"])
    before = row["status"] if row else None
    if amount > REFUND_AUTO_LIMIT_CENTS:
        return result("over_limit", {}, "金额超自动上限，转人工", before, before)
    if row and row["status"] == "退款中":
        return result("blocked", {}, "订单状态不允许自动退款，转人工", before, before)
    out = execute_refund(
        db, ctx["request_id"], None, args["order_id"], amount, ctx["now"],
        audit_path=ctx.get("refund_audit_path", "logs/refund_exec_audit.jsonl"),
        initiator=args.get("initiator") or "tool-orchestrator",
        tenant_id=ctx["tenant_id"])
    after = (verify_order(db, args["order_id"]) or {}).get("status")
    st = out["status"]
    data = dict(out)
    data.update({"order_id": args["order_id"], "amount_cents": amount,
                 "initiator": args.get("initiator") or "tool-orchestrator"})
    return result(st, data, {"executed": "退款已真实登记", "duplicate": "重复退款已拒绝",
                             "failed": "退款失败已转争议", "over_limit": "超权限转人工"}.get(st, st),
                  before, after, None if st != "failed" else "order_missing")


def tool_create_after_sales(db, args, ctx):
    _need(args, "order_id")
    ensure_closure_schema(db)
    sid = _uid("AS")
    create_after_sales(db, sid, args.get("session_id") or ctx["session_id"],
                       args["order_id"], ctx["now"])
    return result("created", {"after_sales_id": sid}, "售后单已真实创建", None, "未受理")


def tool_create_handoff(db, args, ctx):
    _need(args, "chat_text")
    ensure_closure_schema(db)
    out = create_handoff(db, args.get("session_id") or ctx["session_id"] or "",
                         ctx["now"], chat_text=args["chat_text"],
                         hits=args.get("hits") or [])
    return result("created", out, "转人工交接单已真实创建")


def tool_write_label(db, args, ctx):
    _need(args, "label", "labeler")
    out = write_label(db, source=args.get("source", "抽检"), label=args["label"],
                      labeler=args["labeler"], now=ctx["now"],
                      request_id=ctx["request_id"], synthetic=int(args.get("synthetic", 1)))
    return result("created", out, "人工真值标签已真实落库")


def tool_open_dispute(db, args, ctx):
    _need(args, "request_id", "reason")
    ensure_closure_schema(db)
    try:
        out = open_dispute(db, args["request_id"], args["reason"], ctx["now"])
    except KeyError:
        return result("not_found", {}, "退款请求不存在，无法开争议")
    return result("created", out, "争议已真实入队")


def _change_request(db, args, ctx, kind: str, prefix: str, payload_keys: tuple):
    ensure_tool_schema(db)
    rid = _uid(prefix)
    payload = {k: args[k] for k in payload_keys if k in args}
    db.execute(
        "INSERT INTO change_requests(id, request_id, session_id, kind, order_id,"
        " payload_json, status, created_at, synthetic) VALUES(?,?,?,?,?,?,?,?,1)",
        (rid, ctx["request_id"], args.get("session_id") or ctx["session_id"], kind,
         args.get("order_id"), json.dumps(payload, ensure_ascii=False),
         "pending", iso(ctx["now"])))
    db.commit()
    return result("created", {"id": rid, "kind": kind, "status": "pending"},
                  f"{kind} 申请已真实登记，待人工处理", None, "pending")


def tool_create_exchange_request(db, args, ctx):
    _need(args, "order_id")
    return _change_request(db, args, ctx, "exchange", "EX",
                           ("product_id", "reason", "quantity"))


def tool_create_invoice_request(db, args, ctx):
    _need(args, "order_id")
    return _change_request(db, args, ctx, "invoice", "INV",
                           ("title", "tax_no", "email"))


def tool_create_address_change_request(db, args, ctx):
    _need(args, "order_id", "new_address")
    return _change_request(db, args, ctx, "address_change", "ADR",
                           ("new_address", "reason"))


def tool_create_cancel_request(db, args, ctx):
    _need(args, "order_id")
    return _change_request(db, args, ctx, "cancel", "CAN", ("reason",))


def tool_create_payment_issue_ticket(db, args, ctx):
    ensure_tool_schema(db)
    return _change_request(db, args, ctx, "payment_issue", "PAY",
                           ("issue", "order_id", "amount_cents"))


def tool_create_service_ticket(db, args, ctx):
    ensure_tool_schema(db)
    service_type = args.get("service_type")
    if service_type not in ("安装", "维修", "上门"):
        raise ValueError("service_type 必须为 安装/维修/上门")
    tid = _uid("ST")
    db.execute(
        "INSERT INTO service_tickets(id, session_id, order_id, service_type, status,"
        " scheduled_at, created_at, synthetic) VALUES(?,?,?,?,?,?,?,1)",
        (tid, args.get("session_id") or ctx["session_id"], args.get("order_id"),
         service_type, "pending", args.get("scheduled_at"), iso(ctx["now"])))
    db.commit()
    return result("created", {"id": tid, "status": "pending"},
                  "预约服务已真实登记，待派工", None, "pending")


def tool_create_complaint(db, args, ctx):
    ensure_tool_schema(db)
    _need(args, "summary")
    cid = _uid("CMP")
    db.execute(
        "INSERT INTO complaints(id, session_id, order_id, severity, summary, status,"
        " created_at, synthetic) VALUES(?,?,?,?,?,?,?,1)",
        (cid, args.get("session_id") or ctx["session_id"], args.get("order_id"),
         args.get("severity", "normal"), args["summary"], "pending", iso(ctx["now"])))
    db.commit()
    return result("created", {"id": cid, "status": "pending"},
                  "投诉已真实登记，待人工跟进", None, "pending")


def tool_create_cashback_registration(db, args, ctx):
    ensure_tool_schema(db)
    cid = _uid("CB")
    db.execute(
        "INSERT INTO cashback_registrations(id, session_id, order_id, channel, status,"
        " created_at, synthetic) VALUES(?,?,?,?,?,?,1)",
        (cid, args.get("session_id") or ctx["session_id"], args.get("order_id"),
         args.get("channel", "晒单"), "pending", iso(ctx["now"])))
    db.commit()
    return result("created", {"id": cid, "status": "pending"},
                  "返现登记已真实创建，待审核", None, "pending")


def tool_create_account_request(db, args, ctx):
    ensure_tool_schema(db)
    _need(args, "action")
    rid = _uid("ACR")
    db.execute(
        "INSERT INTO account_requests(id, session_id, action, status, created_at, synthetic)"
        " VALUES(?,?,?,?,?,1)",
        (rid, args.get("session_id") or ctx["session_id"], args["action"],
         "pending", iso(ctx["now"])))
    db.commit()
    return result("created", {"id": rid, "status": "pending"},
                  "账号申请已真实登记，待人工处理", None, "pending")
