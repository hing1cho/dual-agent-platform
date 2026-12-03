"""工具注册表与统一执行入口（真实沙库写 + 哈希链审计）。

规则：
- 只有注册表内的工具可被编排层调用；
- 写工具强制幂等键 = sha256(tenant|request|tool|args)；
- dry_run 只登记不执行；
- 每次调用都写 logs/tool_audit.jsonl（哈希链）与 logs/tool_trace.jsonl；
- 无外部 API 凭据时，本层不发起任何网络请求。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime

from base import clock
from base.tools import executors as ex
from base.tools.audit import append_tool_audit, append_tool_trace, masked_args
from base.tools.schema import ensure_tool_schema
from base.workflow.closure import iso


def _t(zh, fn, risk, side_effect, required, note=""):
    return {"zh": zh, "fn": fn, "risk": risk, "side_effect": side_effect,
            "required": list(required), "note": note}


TOOL_REGISTRY = {
    "verify_order": _t("订单核验", ex.tool_verify_order, "read", False, ["order_id"]),
    "verify_product": _t("商品核验", ex.tool_verify_product, "read", False, ["product_id"]),
    "get_logistics": _t("物流轨迹查询", ex.tool_get_logistics, "read", False, ["order_id"],
                        "本地沙库轨迹，非承运商实时数据"),
    "get_refund_status": _t("退款进度查询", ex.tool_get_refund_status, "read", False, [],
                            "request_id 或 order_id 至少其一"),
    "get_after_sales": _t("售后进度查询", ex.tool_get_after_sales, "read", False, [],
                          "after_sales_id / order_id / session_id 至少其一"),
    "get_ecard_balance": _t("E卡余额查询", ex.tool_get_ecard_balance, "read", False, ["card_id"]),
    "get_invoice_status": _t("发票申请查询", ex.tool_get_invoice_status, "read", False, [],
                             "request_id 或 order_id 至少其一"),
    "get_account_status": _t("账号申请查询", ex.tool_get_account_status, "read", False, []),
    "search_kb": _t("知识检索", ex.tool_search_kb, "read", False, ["query"]),
    "execute_refund": _t("自动退款", ex.tool_execute_refund, "money", True,
                         ["order_id", "amount_cents"], "仅≤100元自动；其余转人工"),
    "create_after_sales": _t("建售后单", ex.tool_create_after_sales, "write", True, ["order_id"]),
    "create_handoff": _t("转人工交接", ex.tool_create_handoff, "write", True, ["chat_text"]),
    "write_label": _t("人工真值标签", ex.tool_write_label, "write", True, ["label", "labeler"]),
    "open_dispute": _t("争议入队", ex.tool_open_dispute, "write", True,
                       ["request_id", "reason"]),
    "create_exchange_request": _t("换货申请", ex.tool_create_exchange_request, "write", True,
                                  ["order_id"]),
    "create_invoice_request": _t("发票申请", ex.tool_create_invoice_request, "write", True,
                                 ["order_id"]),
    "create_address_change_request": _t("改地址申请", ex.tool_create_address_change_request,
                                        "write", True, ["order_id", "new_address"]),
    "create_cancel_request": _t("取消订单申请", ex.tool_create_cancel_request, "write", True,
                                ["order_id"]),
    "create_payment_issue_ticket": _t("支付异常工单", ex.tool_create_payment_issue_ticket,
                                      "write", True, []),
    "create_service_ticket": _t("预约服务单", ex.tool_create_service_ticket, "write", True, []),
    "create_complaint": _t("投诉登记", ex.tool_create_complaint, "write", True, ["summary"]),
    "create_cashback_registration": _t("返现登记", ex.tool_create_cashback_registration,
                                       "write", True, []),
    "create_account_request": _t("账号申请", ex.tool_create_account_request, "write", True,
                                 ["action"]),
}


def tool_schemas() -> dict:
    """给报告/端点用的只读 schema 视图（不含函数对象）。"""
    return {name: {k: v for k, v in meta.items() if k != "fn"}
            for name, meta in TOOL_REGISTRY.items()}


def _canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _idem_key(tenant_id, request_id, tool, args) -> str:
    raw = f"{tenant_id}|{request_id}|{tool}|{_canonical(args)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _validate(name: str, args: dict) -> None:
    meta = TOOL_REGISTRY[name]
    for key in meta["required"]:
        if args.get(key) in (None, "", [], {}):
            raise ValueError(f"工具 {name} 缺少必填参数 {key}")


def execute_tool(db, name: str, args: dict, *, request_id: str, tenant_id: str,
                 session_id: str = None, category: str = None, now: datetime = None,
                 principal_id: str = None, dry_run: bool = False,
                 audit_path: str = "logs/tool_audit.jsonl",
                 trace_path: str = "logs/tool_trace.jsonl",
                 state_path: str = "logs/tool_audit.state",
                 refund_audit_path: str = "logs/refund_exec_audit.jsonl") -> dict:
    """调用单个工具；返回统一结果，并强制留痕。"""
    if name not in TOOL_REGISTRY:
        raise KeyError(f"未注册工具: {name}")
    args = dict(args or {})
    now = now or clock.now()
    meta = TOOL_REGISTRY[name]
    ensure_tool_schema(db)
    key = _idem_key(tenant_id, request_id, name, args) if meta["side_effect"] else None

    duplicate = None
    if key:
        duplicate = db.execute(
            "SELECT result_json, status FROM tool_call_log WHERE idempotency_key=?",
            (key,)).fetchone()
    if duplicate:
        out = result = {"status": "duplicate", "data": json.loads(duplicate[0] or "{}"),
                        "summary": "幂等命中，未重复执行", "state_before": None,
                        "state_after": duplicate[1], "error": None}
        executed = False
    else:
        from base.ops.release import load_config, should_execute
        _release_blocked = (meta["side_effect"] and
                            not should_execute(tenant_id, name, True, load_config()))
        if dry_run or _release_blocked:
            out = {"status": "would_execute", "data": {},
                   "summary": "影子模式（dry_run 或发布档位未放行），未执行写操作",
                   "state_before": None, "state_after": None, "error": None}
            executed = False
        else:
            ctx = {"request_id": request_id, "tenant_id": tenant_id,
                   "session_id": session_id, "principal_id": principal_id,
                   "now": now, "audit_path": audit_path,
                   "refund_audit_path": refund_audit_path}
            try:
                _validate(name, args)
                out = meta["fn"](db, args, ctx)
                executed = True
            except ValueError as e:
                out = {"status": "validation_error", "data": {}, "summary": "参数校验失败",
                       "state_before": None, "state_after": None, "error": str(e)}
                executed = False
            except Exception as e:  # 不吞异常语义：状态与错误原文都进审计（脱敏）
                out = {"status": "error", "data": {}, "summary": "工具执行异常",
                       "state_before": None, "state_after": None,
                       "error": f"{type(e).__name__}: {e}"}
                executed = False

    if key and not duplicate and not (dry_run and meta["side_effect"]):
        log_id = "TC-" + hashlib.sha256((key + _canonical(out)).encode()).hexdigest()[:12].upper()
        db.execute(
            "INSERT OR IGNORE INTO tool_call_log(id, request_id, tenant_id, session_id,"
            " tool, idempotency_key, args_hash, result_json, status, created_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (log_id, request_id, tenant_id, session_id, name, key,
             hashlib.sha256(_canonical(args).encode()).hexdigest(),
             _canonical(out), out["status"], iso(now)))
        db.commit()

    # 审计语义修正：`executed`/`side_effect` 必须反映本次实际副作用，
    # 不能只看工具声明的 risk。守卫拒绝（blocked/over_limit）与失败态均未真实写。
    _NO_WRITE_STATUS = {"blocked", "over_limit", "validation_error", "error",
                        "duplicate", "would_execute"}
    actual_side_effect = bool(meta["side_effect"]) and \
        out["status"] not in _NO_WRITE_STATUS and executed
    actual_executed = executed and out["status"] not in _NO_WRITE_STATUS

    ts = iso(now)
    detail = {"step": "tool_call", "category": category, "tool": name,
              "risk": meta["risk"], "side_effect": actual_side_effect,
              "args": masked_args(args), "status": out["status"],
              "summary": out["summary"], "state_before": out.get("state_before"),
              "state_after": out.get("state_after"), "executed": actual_executed,
              "dry_run": bool(dry_run), "idempotency_key": key,
              "error": out.get("error"), "source": "sandbox"}
    audit_row = {"ts": ts, "request_id": request_id, "tenant_id": tenant_id,
                 "session_id": session_id, **detail}
    append_tool_audit(audit_row, audit_path=audit_path, state_path=state_path)
    append_tool_trace({"ts": ts, "request_id": request_id, "tenant_id": tenant_id,
                       "session_id": session_id, "category": category,
                       "spans": [detail]}, trace_path=trace_path)

    return {"tool": name, "zh": meta["zh"], "risk": meta["risk"],
            "executed": actual_executed, "side_effect": actual_side_effect,
            "dry_run": bool(dry_run), "idempotency_key": key, **out}
