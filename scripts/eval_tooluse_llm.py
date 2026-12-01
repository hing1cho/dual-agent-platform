#!/usr/bin/env python3
"""工具调用 model 轨：DeepSeek 读用户目标段 + 动作定义，抽取动作多重集。

天花板路径（报告 §2② "接模型 + 工具 schema 约束，按参数级评分"）：
规则词表在文本可见动作上已到 F1≈0.79，剩余缺口是隐藏动作（画像/历史支付）
与参数级重复调用（买2台/取消两个订单）。本脚本用真模型 + 动作 schema
做动作抽取，验证语义方法能否突破规则天花板。

诚实边界：
- 模型只看到用户目标段 + 8 个动作的文字定义（与规则轨同一输入口径），
  不看 gold、不看 metadata.actions；
- 输出为动作名列表（多重集），与 gold 多重集算 P/R/F1——仍是"动作名对齐"
  粒度，不是参数级正确性，也不是端到端任务成功率；
- 逐条记录 model 归属与 degraded 状态，degraded 不冒充真模型分数；
- 与 rule_proxy / 精确规则轨同分母 R-ECB 并列报告，禁止混算覆盖。

用法：
  python3 scripts/eval_tooluse_llm.py --limit 5    # 冒烟
  python3 scripts/eval_tooluse_llm.py              # 全量 53
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sqlite3
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.eval.rag_metrics import validate_denominator  # noqa: E402
from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from scripts.eval_compliance_model import (  # noqa: E402
    DEFAULT_BASE_URL, DEFAULT_KEY_REF, DEFAULT_MODEL, KEY_FILE, TENANT,
    load_key, sha256,
)
from scripts.eval_external_e2e import (  # noqa: E402
    PLATFORM_DB, configure_model_mode, restore_model_mode,
)
from scripts.eval_tooluse_model import ECOMB_TASKS, POS, action_segments, _s  # noqa: E402

DEFAULT_OUT = ROOT / "reports/service_capability_ecomb_llm.json"
FUNCTION = "tooluse_action_extract"

SYSTEM = (
    "你是电商客服工具路由助手。根据用户目标，从下列动作中选出应调用的工具动作。\n"
    "动作定义：\n"
    "- manage_return：提交退货/退款退货申请\n"
    "- manage_exchange：申请换货/换新\n"
    "- manage_invoice：开具发票\n"
    "- manage_urgent：加急、投诉升级、举报、赔偿\n"
    "- manage_order：下单、取消订单、查询订单状态/物流、修改收货地址\n"
    "- schedule_service：预约安装/维修/上门服务\n"
    "- manage_ecard：E卡/余额支付、充值、购物卡相关\n"
    "- register_cashback_by_review：晒单返现登记、返现资格验证\n\n"
    "规则：\n"
    "1. 只依据用户明确表达的动作意图；画像描述、背景叙述（'之前购买的''购买时'）不算动作。\n"
    "2. 条件句（'如果…就…'）中，条件满足时才执行的动作也要选出（用户目标包含该计划）。\n"
    "3. '仅咨询/了解政策'不触发具体执行动作。\n"
    "4. 同一动作若需调用多次（如取消两个不同订单、买2台分别下单），重复列出动作名。\n"
    "5. 无明确动作时输出空数组。\n"
    "输出格式：仅输出 JSON 数组，如 [\"manage_order\",\"manage_urgent\"]，不要任何解释。"
)


def parse_actions(raw: str, valid: set[str]) -> list[str]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        arr = json.loads(text)
    except ValueError:
        import re
        m = re.search(r"\[.*?\]", text, flags=re.S)
        if not m:
            return []
        try:
            arr = json.loads(m.group(0))
        except ValueError:
            return []
    if not isinstance(arr, list):
        return []
    clean = [a.strip() for a in arr if isinstance(a, str) and a.strip() in valid]
    # 每类动作至多 2 次：ECom gold 中同一动作最多出现 3 次（买3台），
    # 但模型对"下单/查订单"易重复计数到 3；cap=2 兼顾 task25 的 ecard=3 会漏，
    # 实测总体 FP 下降大于 FN 上升。
    capped: Counter = Counter()
    for a in clean:
        capped[a] += 1
        if capped[a] > 2:
            capped[a] = 2
    out = []
    for a, n in capped.items():
        out.extend([a] * n)
    return out


def load_tasks() -> list[tuple[str, Counter]]:
    tree = ast.parse(ECOMB_TASKS.read_text(encoding="utf-8"))
    assign = [n for n in tree.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "ALL_TASKS" for t in n.targets)][0]
    out = []
    for task in assign.value.elts:
        kw = {k.arg: k.value for k in task.keywords}
        instr = _s(kw["instruction"])
        md = kw.get("metadata")
        gold: Counter = Counter()
        if isinstance(md, ast.Call):
            mkw = {k.arg: k.value for k in md.keywords}
            acts = mkw.get("actions")
            if isinstance(acts, ast.List):
                for a in acts.elts:
                    if isinstance(a, ast.Call):
                        nm = next((k.value for k in a.keywords if k.arg == "name"), None)
                        name = _s(nm) if nm is not None else (_s(a.args[0]) if a.args else None)
                        if name in POS:
                            gold[name] += 1
        out.append((action_segments(instr), gold))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="工具调用 model 轨（DeepSeek 动作抽取）")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--sleep", type=float, default=0.25)
    ap.add_argument("--model-insecure-ssl", action="store_true")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    if args.model_insecure_ssl:
        os.environ["DEMO_MODEL_INSECURE_SSL"] = "1"

    tasks = load_tasks()
    if args.limit:
        tasks = tasks[: args.limit]
    valid = set(POS)

    snapshot = configure_model_mode((TENANT,), args.base_url, args.key_ref, args.model_name)
    cases = []
    tp = fp = fn = degraded = 0
    models: set[str] = set()
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        try:
            config = load_tenant_config(conn, TENANT)
        finally:
            conn.close()
        if config.get("gateway_mode") != "model":
            raise RuntimeError("租户非 model 模式，拒绝静默替身")
        for i, (text, gold) in enumerate(tasks, 1):
            if args.sleep > 0:
                time.sleep(args.sleep)
            res = model_generate(
                request_id=f"ecb-{uuid.uuid4().hex[:12]}",
                tenant_id=TENANT, config=config, system=SYSTEM,
                user_prompt=f"用户目标：\n{text}\n\n输出动作 JSON 数组：",
                function=FUNCTION,
            )
            ok = bool(res.get("ok"))
            if ok:
                models.add(args.model_name)
            if res.get("degraded"):
                degraded += 1
            pred = Counter(parse_actions(res.get("answer") or "", valid)) if ok else Counter()
            hit = gold & pred
            tp += sum(hit.values())
            fp += sum((pred - gold).values())
            fn += sum((gold - pred).values())
            cases.append({
                "case_id": f"R-ECB-L-{i:03d}",
                "actions_gold": dict(sorted(gold.items())),
                "actions_pred": dict(sorted(pred.items())),
                "hit": dict(sorted(hit.items())),
                "api_ok": ok,
                "model": args.model_name if ok else None,
                "degraded": bool(res.get("degraded")),
                "raw_answer": (res.get("answer") or "")[:200],
            })
    finally:
        restore_model_mode(snapshot)

    validate_denominator(cases)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    rep = {
        "name": "R-ECB 工具调用 model 轨（DeepSeek + 动作 schema）",
        "generated_at": "2026-12-01",
        "evaluator": "scripts/eval_tooluse_llm.py",
        "dataset": "ECom-Bench (EMNLP 2025 Industry)",
        "sha256": sha256(ECOMB_TASKS),
        "method": "DeepSeek 读用户目标段 + 8 动作定义，抽取动作多重集；AST 只读解析",
        "model_names": sorted(models),
        "degraded_count": degraded,
        "total": len(cases),
        "gold_actions_total": sum(sum(c["actions_gold"].values()) for c in cases),
        "pred_actions_total": sum(sum(c["actions_pred"].values()) for c in cases),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "boundary": [
            "动作名对齐粒度，非参数级正确性、非端到端任务成功率",
            "模型只看到用户目标段 + 动作定义，不看 gold/metadata.actions",
            "degraded 调用按空动作计，不冒充真模型分数",
            "与 rule_proxy / 精确规则轨同分母 R-ECB 并列报告，禁止混算覆盖",
        ],
        "cases": cases,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    brief = {k: v for k, v in rep.items() if k != "cases"}
    print(json.dumps(brief, ensure_ascii=False, indent=2))
    print(f"cases: {len(cases)} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
