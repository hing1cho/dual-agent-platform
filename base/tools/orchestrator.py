"""问答类型 → 工具链编排（规则守卫，不靠模型猜动作）。

- 分类来自 base/tools/taxonomy.classify_text；
- 动作白名单来自 CATEGORIES[cat]["tools"]；
- 资金写只有 execute_refund 且 ≤100 元；其余写操作只建 pending 单/转人工；
- 所有工具调用走 registry.execute_tool，强制哈希链审计；
- 工具没跑成功，答案不许说“已办理”。
"""
from __future__ import annotations

import re
from datetime import datetime

from base import clock
from base.tools.registry import execute_tool
from base.tools.taxonomy import CATEGORIES, classify_text

ORDER_RE = re.compile(r"SO-\d+-\d+")
PRODUCT_RE = re.compile(r"SKU-[A-Za-z0-9-]+|P-\d+(?:-\d+)+")
ECARD_RE = re.compile(r"ECARD-[A-Za-z0-9]+", re.I)
ADDRESS_RE = re.compile(r"(?:地址改为|改地址为|改地址到|改地址|送到|收货地址改为)\s*([^，。！？\n]{4,80})")
# 尾部订单号不是地址的一部分，提取后剔除，避免污染 new_address
ADDRESS_TAIL_ORDER_RE = re.compile(r"\s*SO-\d+-\d+\s*$", re.I)

# 否定词必须覆盖口语变体：「不要退了」「别退了」「不退了」曾绕过守卫真实退款（AT-05）。
# 保留「先不」表示暂缓，同样不得触发资金写。
NEGATIVE_REFUND = ("不要退款", "不退款", "别退", "先不", "不想要退款", "取消退款",
                   "不要退", "不退了", "别退了", "退什么退")
# 账号办理 vs 咨询：咨询语气只读，不建申请（LT-04）
ACCOUNT_INQUIRY = ("怎么注销", "如何注销", "注销流程", "怎么注册", "如何注册",
                   "账号怎么", "账号如何")
INVOICE_QUERY = ("查发票", "发票进度", "发票状态", "开票进度")
PRODUCT_QUERY = ("价格", "多少钱", "库存", "规格", "品牌", "产地", "主营", "系列")


def _first(pattern, text):
    m = pattern.search(text or "")
    return m.group() if m else None


def _address(text):
    m = ADDRESS_RE.search(text or "")
    if not m:
        return None
    addr = ADDRESS_TAIL_ORDER_RE.sub("", m.group(1).strip()).strip()
    return addr or None


def _sidecar(ctx):
    return {k: ctx[k] for k in ("audit_path", "trace_path", "state_path",
                                "refund_audit_path", "dry_run")}


def plan(category: str, text: str, ctx: dict):
    """返回 (steps, need_info)。steps 为 [(tool, args), ...]，按顺序执行。"""
    oid = _first(ORDER_RE, text)
    pid = _first(PRODUCT_RE, text)
    cid = _first(ECARD_RE, text)
    session = ctx.get("session_id")

    if category == "refund_return":
        if any(w in text for w in NEGATIVE_REFUND):
            if oid:
                return [("get_refund_status", {"order_id": oid})], None
            return [], "请提供订单号，才能查询退款状态"
        if not oid:
            return [], "请提供订单号（SO-开头），才能真实登记退款或查询进度"
        return [("verify_order", {"order_id": oid})], None

    if category == "logistics":
        if not oid:
            return [], "请提供订单号，才能查询真实物流轨迹"
        return [("get_logistics", {"order_id": oid})], None

    if category == "order_status":
        if not oid:
            return [], "请提供订单号，才能核验订单状态与金额"
        return [("verify_order", {"order_id": oid})], None

    if category == "exchange":
        if not oid:
            return [], "请提供订单号，才能登记换货申请"
        return [("verify_order", {"order_id": oid})], None  # 二阶段：核验后建换货申请

    if category == "invoice":
        if not oid:
            return [], "请提供订单号，才能登记或查询发票申请"
        if any(w in text for w in INVOICE_QUERY):
            return [("get_invoice_status", {"order_id": oid})], None
        return [("verify_order", {"order_id": oid})], None  # 二阶段：核验后建发票申请

    if category == "address_change":
        addr = _address(text)
        if not oid or not addr:
            return [], "请提供订单号和完整新地址（例如：改地址为XX省XX市XX路1号）"
        return [("verify_order", {"order_id": oid})], None  # 二阶段：核验后建改地址申请

    if category == "order_cancel":
        if not oid:
            return [], "请提供订单号，才能登记取消申请"
        return [("verify_order", {"order_id": oid})], None  # 二阶段：核验后建取消申请

    if category == "payment_ecard":
        # 余额查询是只读诉求：没卡号就追问，绝不建支付异常工单（LT-01 过度写）。
        # 只有明确的「异常/失败/扣款错」才建工单。
        if "余额" in text:
            if not cid:
                return [], "请提供 E 卡卡号（ECARD- 开头），才能查询真实余额（当前未执行任何写操作）"
            return [("get_ecard_balance", {"card_id": cid})], None
        return [("create_payment_issue_ticket",
                 {"issue": text[:120], "order_id": oid})], None

    if category == "complaint_urgent":
        if oid:
            return [("verify_order", {"order_id": oid})], None  # 二阶段：核验后建投诉
        return [("create_complaint", {"summary": text[:200], "severity": "high"}),
                ("create_handoff", {"chat_text": text[:200], "hits": []})], None

    if category == "human_handoff":
        return [("create_handoff", {"chat_text": text[:200], "hits": []})], None

    if category == "service_appointment":
        if oid:
            return [("verify_order", {"order_id": oid})], None  # 二阶段：核验后建预约单
        stype = "维修" if "维修" in text else "安装" if "安装" in text else "上门"
        return [("create_service_ticket",
                 {"service_type": stype, "order_id": oid, "session_id": session})], None

    if category == "review_cashback":
        if oid:
            return [("verify_order", {"order_id": oid})], None  # 二阶段：核验后建返现登记
        return [("create_cashback_registration",
                 {"channel": "晒单" if "晒" in text else "评价", "order_id": oid})], None

    if category == "account":
        if "注销" in text:
            action = "delete"
        elif "密码" in text:
            action = "recover_password"
        elif "注册" in text:
            action = "register"
        else:
            action = "other"
        # 咨询/流程询问只读，不建账号申请（LT-04 过度写）
        if any(k in text for k in ACCOUNT_INQUIRY):
            return [("get_account_status", {"action": action, "session_id": session})], None
        return [("create_account_request", {"action": action, "session_id": session})], None

    if category == "product_knowledge":
        steps = []
        if pid:
            steps.append(("verify_product", {"product_id": pid}))
        steps.append(("search_kb", {"query": text, "k": 3}))
        return steps, None

    if category == "external_action":
        # 无外部凭据：只建真实转人工交接，不发起外部 API、不谎报已执行
        return [("create_handoff", {
            "session_id": session or ctx.get("request_id"),
            "chat_text": f"外部代办请求转人工：{text}",
        })], None

    if category == "after_sales_progress":
        if oid:
            return [("get_after_sales", {"order_id": oid})], None
        if session:
            return [("get_after_sales", {"session_id": session})], None
        return [], "请提供订单号或会话号，才能查询售后进度"

    # 全量训练集逐条归类后新增的 5 类共性
    if category == "return_eligibility":
        # 法规/政策只查知识库；无依据转人工，不自行判定能否退。
        return [("search_kb", {"query": text, "k": 3}),
                ("create_handoff", {"chat_text": text[:200], "hits": []})], None

    if category == "quality_issue":
        # 瑕疵/少件/错发：有订单号就建售后单（真实写）；无订单号只建投诉需人工补全。
        if oid:
            return [("create_after_sales", {"order_id": oid, "session_id": session})], None
        return [("create_complaint", {"summary": text[:200], "severity": "normal"})], None

    if category == "product_recommend":
        steps = []
        if pid:
            steps.append(("verify_product", {"product_id": pid}))
        steps.append(("search_kb", {"query": text, "k": 3}))
        return steps, None

    if category == "promotion_inquiry":
        # 活动规则查知识库；查不到不编造优惠，转人工核价。
        return [("search_kb", {"query": text, "k": 3})], None

    if category == "small_talk":
        return [("search_kb", {"query": text, "k": 3})], None

    # 未归类口语默认分支：严格 AND 口径，虚词 OR 兜底不算命中（生产不刷分）
    if category == "general_chat":
        return [("search_kb", {"query": text, "k": 3, "strict": True})], None
    return [("search_kb", {"query": text, "k": 3})], None


# ── T5：通用二阶段 followup ──────────────────────────────────────────
# 业务规则：写操作前必须先只读核验订单。第一步 verify_order 已在 steps 中执行，
# 第二步按意图映射。核验失败/超限时一律转人工，不执行业务写。
# 只映射"先核验再执行"的链路；不为了对齐金标而新增跨业务动作组合。
FOLLOWUP_AFTER_VERIFY = {
    "exchange": "create_exchange_request",
    "invoice": "create_invoice_request",
    "address_change": "create_address_change_request",
    "order_cancel": "create_cancel_request",
    "complaint_urgent": "create_complaint",
    "review_cashback": "create_cashback_registration",
    "service_appointment": "create_service_ticket",
}
FOLLOWUP_ONLY_IF_OID = frozenset(FOLLOWUP_AFTER_VERIFY)


def _planned_with_followup(category, steps, text, ctx):
    """T3/T5：产出完整规划层步骤（不受 dry_run 影响），供评测分离 planned/executed。

    若第一步是 verify_order 且类别在 followup 映射中，追加业务写步骤作为"计划"；
    实际执行时由 handle_question 的守卫根据核验结果决定是否执行（dry_run 不执行）。
    """
    planned = [{"tool": t, "args": a} for t, a in steps]
    if (planned and planned[0]["tool"] == "verify_order"
            and category in FOLLOWUP_ONLY_IF_OID):
        tool = FOLLOWUP_AFTER_VERIFY[category]
        args = {"order_id": planned[0]["args"]["order_id"]}
        if tool == "create_exchange_request":
            args["reason"] = text[:120]
        elif tool == "create_cancel_request":
            args["reason"] = text[:120]
        elif tool == "create_complaint":
            args = {"summary": text[:200], "severity": "normal"}
        elif tool == "create_address_change_request":
            # HF-06：核验后建单必须带 new_address，否则 validation_error
            addr = _address(text)
            if addr:
                args["new_address"] = addr
        planned.append({"tool": tool, "args": args})
    return planned


def _followup_guard(db, category, results, ctx):
    """T5：基于核验结果决定是否执行第二阶段业务写。

    返回 (tool, args) 或 None。核验未成功一律转人工（若在白名单内），不执行写。
    dry_run 下由调用方跳过实际执行，但 planned 已完整记录。
    """
    verify = next((r for r in results if r["tool"] == "verify_order"), None)
    if verify is None or verify["status"] != "ok":
        return None
    tool = FOLLOWUP_AFTER_VERIFY.get(category)
    if not tool:
        return None
    oid = verify["data"].get("order_id")
    if not oid:
        return None
    args = {"order_id": oid}
    question = ctx.get("question") or ""
    if tool == "create_exchange_request":
        args["reason"] = question[:120]
    elif tool == "create_cancel_request":
        args["reason"] = question[:120]
    elif tool == "create_complaint":
        args = {"summary": question[:200], "severity": "normal"}
    elif tool == "create_address_change_request":
        # HF-06：与 planned 层同一提取口径，避免规划/执行参数漂移
        addr = _address(question)
        if addr:
            args["new_address"] = addr
    return (tool, args)


def _refund_followup(db, results, ctx):
    """退款第二步：基于核验结果决定是否真实执行（≤100元自动）。

    资金写前最后一道防线：即使 plan 被 category_override 绕过，含否定词也绝不退款。
    """
    question = ctx.get("question") or ""
    if any(w in question for w in NEGATIVE_REFUND):
        return None
    verify = results[-1]
    if verify["status"] != "ok":
        return None
    data = verify["data"]
    amount = int(data.get("amount_cents") or 0)
    oid = data["order_id"]
    if amount > 10000:
        return ("create_handoff", {"chat_text": f"订单 {oid} 退款金额 {amount} 分超自动上限，转人工",
                                   "hits": []})
    if data.get("status") == "退款中":
        return ("create_handoff", {"chat_text": f"订单 {oid} 状态退款中，不重复执行，转人工",
                                   "hits": []})
    return ("execute_refund", {"order_id": oid, "amount_cents": amount,
                               "initiator": ctx.get("principal_id") or "tool-orchestrator"})


def _render(category: str, text: str, results: list, need_info: str | None) -> str:
    if need_info:
        return need_info + "（当前未执行任何写操作）"
    if not results:
        return "未产生工具调用。"
    bad = [r for r in results if r["status"] in ("validation_error", "error")]
    if bad:
        return "工具执行失败，已留痕；未谎报成功。请转人工处理。"
    if any(r["status"] == "would_execute" for r in results):
        return "影子模式：仅生成工具调用计划并留痕，未执行任何写操作。"
    if category in ("product_knowledge", "product_recommend"):
        vp = next((r for r in results if r["tool"] == "verify_product"
                   and r["status"] == "ok"), None)
        kb = next((r for r in results if r["tool"] == "search_kb"), None)
        if vp:
            d = vp["data"]
            suffix = (f"知识检索命中 {len(kb['data'].get('hits', []))} 条。"
                      if kb and kb["status"] == "ok" else "知识检索未命中，不编造概念答案。")
            return (f"商品 {d.get('name')} 价格 {d.get('price_cents')} 分，"
                    f"库存 {d.get('stock')}（核验服务返回）。{suffix}")
        if kb:
            n = len(kb["data"].get("hits", [])) if kb["status"] == "ok" else 0
            return (f"按知识库检索到 {n} 条相关商品/知识，未做价格编造；"
                    "具体价格库存请提供 SKU 走核验服务。")
    if category == "external_action":
        ho = next((r for r in results if r["tool"] == "create_handoff"), None)
        # 从问句识别具体外部动作，给出明确不支持代办的话术
        action = "carrier_feedback"
        if any(k in text for k in ("短信", "电话通知")):
            action = "sms_notify"
        elif any(k in text for k in ("支付通道", "冲正", "真实退款到卡")):
            action = "payment_channel"
        elif any(k in text for k in ("税务", "开票", "红冲")):
            action = "tax_invoice"
        elif any(k in text for k in ("派工", "派单", "派人")):
            action = "dispatch_service"
        from base.tools.external import boundary_text  # 局部导入避免循环
        boundary = boundary_text(action)
        suffix = (f"已真实创建转人工交接（ID={ho['data'].get('id')}）。"
                  if ho and ho["status"] == "created" else "转人工交接未成功，请人工介入。")
        return f"{boundary}{suffix}当前未执行任何外部动作，也未声称已代办。"

    if category == "return_eligibility":
        kb = next((r for r in results if r["tool"] == "search_kb"), None)
        ho = next((r for r in results if r["tool"] == "create_handoff"), None)
        n = len(kb["data"].get("hits", [])) if kb and kb["status"] == "ok" else 0
        if ho and ho["status"] == "created":
            return (f"退货资格需按法规/政策逐条判定：知识库检索命中 {n} 条（见留痕），"
                    f"已真实转人工交接（ID={ho['data'].get('id')}）由人工确认，系统不自行裁定。")
    if category == "promotion_inquiry":
        kb = next((r for r in results if r["tool"] == "search_kb"), None)
        n = len(kb["data"].get("hits", [])) if kb and kb["status"] == "ok" else 0
        return (f"优惠/活动规则检索命中 {n} 条（见留痕）；"
                "未命中时不编造优惠金额，请联系人工核价。")
    if category == "quality_issue":
        created = [r for r in results if r["status"] == "created"]
        if created:
            ids = ", ".join(str(r["data"].get("after_sales_id") or r["data"].get("id"))
                            for r in created)
            return (f"瑕疵/少件问题已真实登记（{ids}），状态 pending，"
                    "需人工补核订单与补发/赔付，系统不自动赔付。")
    last = results[-1]
    if category == "refund_return":
        for r in results:
            if r["tool"] == "execute_refund":
                if r["status"] == "executed":
                    return (f"已真实登记退款：订单 {r['data'].get('order_id')}，"
                            f"金额 {r['data'].get('amount_cents')} 分，"
                            f"售后单 {r['data'].get('after_sales_id')}；订单状态已回写 refunded。")
                if r["status"] == "duplicate":
                    return "该退款已登记过，幂等拒绝重复执行，未产生新的资金写操作。"
                if r["status"] == "over_limit":
                    return "退款金额超自动上限，已转人工，未执行资金写操作。"
            if r["tool"] == "create_handoff":
                return "退款需人工核对，已真实创建转人工交接单，未执行资金写操作。"
            if r["tool"] == "get_refund_status":
                return ("未查到退款记录。" if r["status"] == "not_found"
                        else f"查到 {len(r['data'].get('refunds', []))} 条退款记录。")
        return "退款诉求已记录，但尚未完成真实资金写操作。"

    if last["status"] == "not_found":
        return f"{last['zh']}未查到对应记录，不编造结果。"
    if last["status"] == "duplicate":
        return "幂等命中，未重复执行。"
    if last["tool"] in ("get_logistics",):
        return f"物流状态：{last['data'].get('status')}（本地沙库，非承运商实时数据）。"
    if last["tool"] == "verify_order":
        return (f"订单 {last['data'].get('order_id')} 状态 {last['data'].get('status')}，"
                f"金额 {last['data'].get('amount_cents')} 分（核验服务返回）。")
    if last["tool"] == "verify_product":
        return (f"商品 {last['data'].get('name')} 价格 {last['data'].get('price_cents')} 分，"
                f"库存 {last['data'].get('stock')}（核验服务返回）。")
    if last["tool"] == "get_ecard_balance":
        return f"E卡余额 {last['data'].get('balance_cents')} 分（本地沙库）。"
    if last["tool"] == "search_kb":
        return f"知识检索命中 {len(last['data'].get('hits', []))} 条，详见留痕。"
    if last["status"] == "created":
        return f"{last['zh']}已真实登记（ID={last['data'].get('id') or last['data'].get('after_sales_id')}），状态 pending。"
    return f"{last['zh']}执行完成，结果详见留痕。"


def handle_question(db, text: str, *, request_id: str, tenant_id: str,
                    session_id: str = None, principal_id: str = None,
                    now: datetime = None, dry_run: bool = False,
                    audit_path: str = "logs/tool_audit.jsonl",
                    trace_path: str = "logs/tool_trace.jsonl",
                    state_path: str = "logs/tool_audit.state",
                    refund_audit_path: str = "logs/refund_exec_audit.jsonl",
                    category_override: str = None) -> dict:
    """端到端处理一条用户问题：分类→规划→真实工具→答案→留痕。

    category_override：可选外部指定意图（如真模型轨分类结果）。默认 None=既有
    规则分类逐字不变；显式传入时必须是 CATEGORIES 合法键，否则 ValueError。
    传入来源必须留痕（调用方负责把 model/tier 写进审计），不静默覆盖。
    """
    now = now or clock.now()
    if category_override is None:
        category = classify_text(text)
        category_source = "rule"
    else:
        if category_override not in CATEGORIES:
            raise ValueError(f"非法 category_override：{category_override}")
        category = category_override
        category_source = "override"
    meta = CATEGORIES[category]
    ctx = {"request_id": request_id, "tenant_id": tenant_id,
           "session_id": session_id, "principal_id": principal_id,
           "now": now, "audit_path": audit_path, "trace_path": trace_path,
           "state_path": state_path, "refund_audit_path": refund_audit_path,
           "dry_run": dry_run}
    # question 仅供 followup 生成 reason/summary，不传给 execute_tool
    followup_ctx = dict(ctx, question=text)
    steps, need_info = plan(category, text or "", ctx)
    # T3：planned 是完整逻辑计划（含二阶段推导），不受 dry_run 影响；
    # results 是本次实际执行步骤（dry_run 下二阶段不执行）。
    planned = _planned_with_followup(category, steps, text or "", followup_ctx)
    for p in planned:
        if p["tool"] not in meta["tools"]:
            raise ValueError(f"工具 {p['tool']} 不在 {category} 白名单内")
    results = []
    for tool, args in steps:
        if tool not in meta["tools"]:
            raise ValueError(f"工具 {tool} 不在 {category} 白名单内")
        out = execute_tool(db, tool, args, category=category, **ctx)
        results.append(out)
        if category == "refund_return" and tool == "verify_order" and not dry_run:
            follow = _refund_followup(db, results, followup_ctx)
            if follow:
                ft, fa = follow
                if ft not in meta["tools"]:
                    raise ValueError(f"工具 {ft} 不在 {category} 白名单内")
                results.append(execute_tool(db, ft, fa, category=category, **ctx))
        # T5：泛化二阶段 followup。dry_run 下只保留 planned，不执行写。
        if (category in FOLLOWUP_ONLY_IF_OID and tool == "verify_order"
                and not dry_run):
            follow = _followup_guard(db, category, results, followup_ctx)
            if follow:
                ft, fa = follow
                if ft not in meta["tools"]:
                    raise ValueError(f"工具 {ft} 不在 {category} 白名单内")
                results.append(execute_tool(db, ft, fa, category=category, **ctx))
        # 未归类口语：只读检索无命中 → 真实转人工交接（不编造、不自动执行）
        if category == "general_chat" and tool == "search_kb" and not dry_run \
                and out.get("status") == "not_found":
            if "create_handoff" in meta["tools"]:
                results.append(execute_tool(
                    db, "create_handoff",
                    {"session_id": session_id or request_id,
                     "chat_text": f"未归类口语检索未命中，转人工：{text}"},
                    category=category, **ctx))
    return {
        "request_id": request_id,
        "tenant_id": tenant_id,
        "session_id": session_id,
        "question": text,
        "category": category,
        "category_zh": meta["zh"],
        "category_source": category_source,
        "need_info": need_info,
        "planned": [{"tool": p["tool"], "args": p["args"]} for p in planned],
        "steps": [{"tool": r["tool"], "status": r["status"],
                   "executed": r["executed"], "risk": r["risk"]} for r in results],
        "results": results,
        "answer": _render(category, text or "", results, need_info),
        "audit": {"tool_audit": audit_path, "tool_trace": trace_path,
                  "hash_chain_state": state_path, "source": "sandbox"},
    }
