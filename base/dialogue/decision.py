"""决策位模块（效果优先改造 v3 / S1）。

与既有「润色位」的本质区别：
- 润色位（gateway.reply）：规则 judge 先定 status/intent/answer，模型只看规则答案模板；
- 决策位（本模块）：模型看**用户原始问题**，输出意图、缺什么信息、工具计划、答复草稿。

设计纪律（与 model_intent.py 同源，不因评测结果改 prompt）：
- prompt 只由 taxonomy CATEGORIES（单一契约源）与场景包 pack 的公开字段构造；
- 不读 rubric / gold / answer_truth；不含任何测试集题面或金标；
- 模型输出的工具必须落在所选意图的白名单内，越权即视为非法输出 → 降级；
- 模型不执行任何写操作：tool_plan 只是计划，实际执行由 handle_question 的
  dry_run / RELEASE_MODE 守卫决定；
- 上游失败 / 非法输出 → 返回 None，由调用方显式降级，绝不静默冒充规则判定。

用法：
    dec = decide_by_model(request_id, tenant_id, config, text, pack, db)
    if dec is None:      # 降级
        ... 走原规则链路 ...
"""
from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from base.gateway.gateway import model_generate
from base.tools.taxonomy import CATEGORIES

# 意图边界定义沿用 taxonomy 的中文名（单一契约源），不额外引入测试集语义。
_BOUNDARY_RULES = (
    "判断优先级：先看用户要做什么（查状态 / 退款 / 换货 / 处理瑕疵 / 查售后进度 / "
    "改地址 / 取消 / 投诉），再看涉及的名词；名词只是上下文，不是意图。\n"
    "多诉求按用户当前最核心诉求归类；无法归类输出 general_chat。"
)


@dataclass(frozen=True)
class Decision:
    """结构化决策。tool_plan 是计划，不是已执行动作。"""
    intent: str
    answerable: bool
    need_info: tuple[str, ...]
    tool_plan: tuple[str, ...]
    draft_answer: str
    reason: str
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "intent": self.intent,
            "answerable": self.answerable,
            "need_info": list(self.need_info),
            "tool_plan": list(self.tool_plan),
            "draft_answer": self.draft_answer,
            "reason": self.reason,
            "meta": self.meta,
        }


def _build_system(pack: dict) -> str:
    labels = "\n".join(
        f"- {k}（{v['zh']}）：允许工具 {', '.join(v['tools'])}"
        for k, v in CATEGORIES.items()
    )
    pack_intents = [i.get("name") for i in (pack.get("intents") or []) if i.get("name")]
    pack_info = (
        "\n场景包支持的意图名（仅供理解业务范围，输出仍须用上面的英文键名）："
        + ", ".join(pack_intents)
        if pack_intents else ""
    )
    return (
        "你是电商售后客服的决策助手。用户会给一个问题，你要输出结构化决策。\n"
        "可选意图标签及允许工具：\n" + labels + pack_info + "\n"
        + _BOUNDARY_RULES + "\n"
        "字段规则：\n"
        "1. intent：从上面标签里选一个英文键名。\n"
        "2. answerable：信息足够且属于可处理范围 = true；否则 false。\n"
        "3. need_info：缺少的必要信息（如订单号、商品型号、新地址、收件人电话），"
        "不缺则空数组。\n"
        "4. tool_plan：建议的工具名，必须全部来自所选 intent 的允许工具；不调用则空数组。"
        "缺必要信息时不要给工具，先追问。\n"
        "5. draft_answer：给用户的答复草稿。只用用户已经提供的信息；"
        "禁止编造订单状态、金额、物流轨迹、库存数字或任何未提供的事实。"
        "信息不足时直接追问缺什么。\n"
        "6. reason：一句话决策理由。\n"
        '只输出一个 JSON 对象，形如 {"intent":"...","answerable":true,'
        '"need_info":[],"tool_plan":[],"draft_answer":"...","reason":"..."}，不要其他文字。'
    )


def _parse_decision(answer: str):
    """validator：严格校验结构、标签、工具白名单。非法即抛 ValueError → 降级。"""
    match = re.search(r"\{[^{}]*\}", answer or "", re.S)
    if not match:
        raise ValueError("no json object")
    obj = json.loads(match.group())

    intent = obj.get("intent")
    if intent not in CATEGORIES:
        raise ValueError(f"invalid intent: {intent!r}")

    answerable = obj.get("answerable")
    if not isinstance(answerable, bool):
        raise ValueError(f"invalid answerable: {answerable!r}")

    need_info = obj.get("need_info")
    if not isinstance(need_info, list) or not all(isinstance(x, str) and x.strip() for x in need_info):
        raise ValueError("invalid need_info")

    tool_plan = obj.get("tool_plan")
    if not isinstance(tool_plan, list) or not all(isinstance(x, str) for x in tool_plan):
        raise ValueError("invalid tool_plan")
    allowed = set(CATEGORIES[intent]["tools"])
    illegal = [t for t in tool_plan if t not in allowed]
    if illegal:
        raise ValueError(f"tool not in {intent} whitelist: {illegal}")

    draft = obj.get("draft_answer")
    reason = obj.get("reason")
    if not isinstance(draft, str) or not isinstance(reason, str):
        raise ValueError("invalid draft_answer/reason")

    if not answerable and not need_info:
        raise ValueError("not answerable but no need_info")

    return Decision(intent=intent, answerable=answerable,
                    need_info=tuple(x.strip() for x in need_info),
                    tool_plan=tuple(tool_plan), draft_answer=draft.strip(),
                    reason=reason.strip())


def decide_by_model(request_id: str, tenant_id: str, config: dict, text: str,
                    pack: dict, db: sqlite3.Connection, *, window=None) -> Decision | None:
    """让真模型基于**用户原始问题**做决策。失败/非法输出返回 None（调用方降级）。

    config 由调用方从 load_tenant_config 读取并传入（避免重复查库，与 chat 链路一致）。
    window 为多轮窗口（可选），只影响生成，不改变判定输入 text。
    """
    out = model_generate(request_id, tenant_id, config,
                         system=_build_system(pack), user_prompt=text,
                         function="decision", validator=_parse_decision,
                         history=window)
    if not out.get("ok") or out.get("parsed") is None:
        return None
    dec: Decision = out["parsed"]
    object.__setattr__(dec, "meta", {  # frozen dataclass：用 object.__setattr__ 注入可观测元数据
        "model": out.get("model"), "tier": out.get("tier"),
        "degraded": out.get("degraded"),
        "degrade_reason": out.get("degrade_reason"),
        "usage": out.get("usage"), "cost_cents": out.get("cost_cents"),
        "request_id": request_id,
    })
    return dec
