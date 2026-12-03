"""真模型意图分类轨（可选增强，默认不启用）。

设计纪律：
- prompt 只由 taxonomy CATEGORIES（单一契约源）构造，不含任何测试集题面或金标；
- 不读 rubric / gold / answer_truth；不根据评测分数改 prompt；
- 输出非法标签或上游失败 → 明确返回 None，由调用方决定降级到规则轨；
- 与规则轨分轨，绝不静默覆盖：调用方必须显式 request 并留痕 model 归属。

用法：
    from base.tools.model_intent import classify_by_model
    cat = classify_by_model(conn, tenant_id, text, request_id)
    if cat is None:  # 降级
        cat = classify_text(text)
"""
from __future__ import annotations

import sqlite3

from base.gateway.gateway import load_tenant_config, model_generate
from base.tools.taxonomy import CATEGORIES

# T6：类目边界定义只由 taxonomy 的 zh 描述构造，不含任何测试集题面或金标。
# 消歧规则来自类目名称的语义区分（订单状态/售后进度/退款/换货/瑕疵），不针对盲测错题。
_BOUNDARY_RULES = (
    "易混类边界（按核心诉求区分，不要按出现的名词归类）：\n"
    "- order_status（订单状态/金额核验）：用户问的是订单本身的状态或金额，"
    "如是否付款、发货状态、订单金额。\n"
    "- after_sales_progress（售后进度/争议）：售后单或争议已经存在，用户查的是"
    "售后处理进度；若同时提到退款进度，核心是查售后进展则归此类。\n"
    "- refund_return（退款/退货）：用户明确要求退钱、退货或首次登记退款诉求。\n"
    "- exchange（换货/调换/换新）：用户要换一个同款/新品，不是退钱。\n"
    "- quality_issue（瑕疵/少件/错发/漏发）：用户描述商品本身的质量问题，"
    "如破损、少件、发错、异味，诉求是处理瑕疵。\n"
    "- 判断优先级：先看用户要做什么（查状态/退款/换货/处理瑕疵/查售后进度），"
    "再看涉及的名词；名词只是上下文，不是意图。"
)

SYSTEM = (
    "你是电商客服意图分类器。只输出一个意图标签的英文键名，不要解释、不要标点。\n"
    "可选标签及中文含义：\n"
    + "\n".join(f"{k}（{v['zh']}）" for k, v in CATEGORIES.items())
    + "\n" + _BOUNDARY_RULES
    + "\n规则：按用户当前最核心诉求归类；多诉求按主要诉求；无法归类输出 general_chat。"
)


def classify_by_model(conn: sqlite3.Connection, tenant_id: str, text: str,
                      request_id: str, function: str = "intent_classify") -> tuple[str | None, dict]:
    """返回 (category|None, meta)。None 表示上游失败/非法输出，调用方须显式降级。"""
    cfg = load_tenant_config(conn, tenant_id)
    out = model_generate(request_id, tenant_id, cfg, SYSTEM, text, function)
    answer = (out.get("answer") or "").strip().lower()
    cat = answer.split()[0] if answer else ""
    valid = cat if cat in CATEGORIES else None
    return valid, {
        "model": out.get("model"), "tier": out.get("tier"),
        "ok": bool(out.get("ok")) and valid is not None,
        "degrade_reason": out.get("degrade_reason"),
        "raw": answer[:80], "usage": out.get("usage"),
    }
