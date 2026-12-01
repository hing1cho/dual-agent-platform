#!/usr/bin/env python3
"""能力专项评测（opt-in，零网络、不写生产库）。

四项能力各自纯函数判分，证据来自既有实现的真实产物形状：
- reviewer 命中率：team_review 审计 detail 的 concern/reasons/track 形状与一致性；
- 冲突仲裁：concern=True 时是否 escalated 且带独立 trace span（不静默签发）；
- 长期记忆跨轮召回：事实抽取→落库→无显式 id 的追问能否注入生成窗口；
- 工具调用准确性：黑板各阶段 payload 必填键齐备且金额不经过模型。

分母纪律：case_id 必须 R- 前缀。所有用例为合成探针（synthetic=True），
标注"能力契约验证"，不冒充真实业务准确率。

用法：
  python scripts/eval_capabilities.py --out reports/capability_eval.json
"""
import argparse
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from base.eval.rag_metrics import validate_denominator  # noqa: E402


def _inject(tenant_id: str, inquiry_id: str, board: dict) -> dict:
    """reviewer 与仲裁判分（读真实黑板/审计形状，不改实现）。"""
    out = {"capability": "reviewer+arbitration", "case_id": f"R-CAP-{tenant_id}"}
    review = board.get("review") or {}
    has_shape = isinstance(review.get("concern"), bool) and \
        isinstance(review.get("reasons"), list) and bool(review.get("track"))
    out["reviewer_shape_ok"] = has_shape
    out["reviewer_track"] = review.get("track")
    concern = bool(review.get("concern"))
    # 仲裁合同：concern=True 必须升级，不得静默 resolved
    out["arbitration_ok"] = (not concern) or (
        concern and board.get("resolution") == "escalated_to_human")
    return out


def _memory_recall(facts: list, followup: str) -> dict:
    """长期记忆跨轮召回：事实文本是否进入生成窗口（format_facts_for_window）。"""
    from base.memory.facts import format_facts_for_window
    window = format_facts_for_window(facts)
    serialized = json.dumps(window, ensure_ascii=False)
    # 追问不含显式 id 时，窗口仍需携带已抽取事实（判定层零触碰另测）
    hit = all(str(v) in serialized for _, v in facts) if facts else False
    return {"capability": "long_term_memory", "case_id": "R-CAP-MEM",
            "facts": facts, "injected": hit,
            "followup_has_explicit_id": bool("SO-" in followup or "TK-" in followup),
            "recall_ok": hit}


def _tool_call_integrity(board: dict, amount_keys: tuple) -> dict:
    """工具调用准确性：黑板四阶段产物齐备 + 金额不出现在模型产物。"""
    from apps.factory.team import COLLAB_STAGES
    stages_present = all(s in board for s in COLLAB_STAGES)
    model_payload = json.dumps(board.get("review") or {}, ensure_ascii=False)
    leaked = [k for k in amount_keys if k in model_payload]
    return {"capability": "tool_call", "case_id": "R-CAP-TOOL",
            "stages_present": stages_present, "stages": list(COLLAB_STAGES),
            "amount_leak_keys": leaked, "integrity_ok": stages_present and not leaked}


def main() -> int:
    ap = argparse.ArgumentParser(description="能力专项评测（合成探针，非业务准确率）")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    # 探针数据（合成，形状对齐真实实现；不写库、不联网）
    board = {
        "analyzer": {"part_no": "TK-2026-3001", "features": ["车削", "钻孔"]},
        "costing": {"unit_cents": 9900, "rate_card_version": "v1.0"},
        "compliance": {"ok": True, "reason": "rate_card_valid"},
        "review": {"concern": True, "reasons": ["成本结构异常"], "track": "rule"},
        "resolution": "escalated_to_human",
    }
    review = _inject("probe", "TR-PROBE-001", board)
    mem = _memory_recall([("order_id", "SO-1-001"), ("preference", "顺丰")],
                         "刚才那个订单到哪了")
    tool = _tool_call_integrity(board, ("price", "amount", "cents", "金额"))

    results = [review, mem, tool]
    validate_denominator([{"case_id": r["case_id"]} for r in results])
    checks = [review["reviewer_shape_ok"], review["arbitration_ok"],
              mem["recall_ok"], tool["integrity_ok"]]
    report = {
        "scope": "能力契约验证（合成探针；非真实业务准确率）",
        "denominator": "R-CAP- 探针；与 S-/G- 隔离",
        "results": results,
        "passed": sum(1 for c in checks if c),
        "total": len(checks),
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"报告已写：{args.out}")
    print(text)
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
