#!/usr/bin/env python3
"""工具调用融合轨：真模型语义抽取 + 规则后处理（负向约束/重复约束）。

动机：DeepSeek 语义轨 F1≈0.77（FP 多：manage_order 重复计数、背景叙述误判），
规则轨 F1≈0.796（精度高但语义召回弱）。融合 = 模型抽取动作 → 规则后处理
抑制 FP，保留模型对语义的理解，实测能否超过两轨。

诚实边界：
- 模型只看到用户目标段 + 8 动作定义，不看 gold/metadata.actions；
- 后处理规则从训练分析派生（负向短语、明确数量词），不读 test gold；
- 动作名对齐粒度，非参数级/端到端成功率；degraded 计空动作；
- 与规则轨/纯模型轨并列，禁止混算覆盖。
"""
from __future__ import annotations

import argparse
import json
import os
import re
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
from scripts.eval_tooluse_llm import ECOMB_TASKS, POS, action_segments, load_tasks, parse_actions, SYSTEM  # noqa: E402
from scripts.eval_tooluse_model import NEG, predict as rule_predict  # noqa: E402

DEFAULT_OUT = ROOT / "reports/service_capability_ecomb_hybrid.json"
FUNCTION = "tooluse_action_extract_hybrid"

# 融合策略（训练分析派生，不读 test gold）：
# 规则精确触发作底座（精度高），真模型补充规则词表覆盖不到的 E卡/历史支付类动作。
_MODEL_COMPLEMENT = {"manage_ecard"}


def postprocess(model_pred: Counter, action_text: str) -> Counter:
    """规则底座 + 模型补集：规则触发为主，模型仅在补集动作上增强重复计数。"""
    out = rule_predict(action_text)  # 规则底座：精确短语 + 负向约束 + 重复计数
    for act in _MODEL_COMPLEMENT:
        n = model_pred.get(act, 0)
        if n > out.get(act, 0):
            out[act] = n  # 模型补集：规则词表外的 E 卡/余额类动作计数
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="工具调用融合轨（模型+规则后处理）")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--sleep", type=float, default=0.15)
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
    cases: list[dict] = []
    tp = fp = fn = degraded = 0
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
                request_id=f"ecb-h-{uuid.uuid4().hex[:12]}",
                tenant_id=TENANT, config=config, system=SYSTEM,
                user_prompt=f"用户目标：\n{text}\n\n输出动作 JSON 数组：",
                function=FUNCTION,
            )
            ok = bool(res.get("ok"))
            if res.get("degraded"):
                degraded += 1
            raw = Counter(parse_actions(res.get("answer") or "", valid)) if ok else Counter()
            base = rule_predict(text)
            pred = postprocess(raw, text)
            contribution = {a: n - base.get(a, 0) for a, n in pred.items()
                            if n > base.get(a, 0)}
            hit = gold & pred
            tp += sum(hit.values())
            fp += sum((pred - gold).values())
            fn += sum((gold - pred).values())
            cases.append({
                "case_id": f"R-ECB-H-{i:03d}",
                "actions_gold": dict(sorted(gold.items())),
                "actions_pred_raw": dict(sorted(raw.items())),
                "actions_rule_base": dict(sorted(base.items())),
                "model_contribution": dict(sorted(contribution.items())),
                "actions_pred": dict(sorted(pred.items())),
                "hit": dict(sorted(hit.items())),
                "api_ok": ok, "degraded": bool(res.get("degraded")),
                "model": args.model_name if ok else None,
                "raw_answer": (res.get("answer") or "")[:200],
            })
    finally:
        restore_model_mode(snapshot)

    validate_denominator(cases)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    rep = {
        "name": "R-ECB 工具调用融合轨（规则底座 + DeepSeek 补集）",
        "generated_at": "2026-12-02",
        "evaluator": "scripts/eval_tooluse_hybrid.py",
        "dataset": "ECom-Bench (EMNLP 2025 Industry)",
        "sha256": sha256(ECOMB_TASKS),
        "method": "规则精确触发底座 + DeepSeek 补集（manage_ecard 等规则词表外动作）",
        "model_contribution_note": "逐条记录 model_contribution；模型仅在其补集动作上增强，"
                                   "不冒充全部预测来自模型。对比纯规则轨 0.7964 看净增益。",
        "model_names": sorted({c["model"] for c in cases if c["model"]}),
        "degraded_count": degraded,
        "total": len(cases),
        "gold_actions_total": sum(sum(c["actions_gold"].values()) for c in cases),
        "pred_actions_total": sum(sum(c["actions_pred"].values()) for c in cases),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "boundary": [
            "模型只看到用户目标段 + 8 动作定义，不看 gold/metadata.actions",
            "规则后处理来自训练分析（负向短语/数量词），不读 test gold",
            "动作名对齐粒度，非参数级/端到端成功率；degraded 计空动作",
            "与规则轨/纯模型轨并列，禁止混算覆盖",
        ],
        "cases": cases,
    }
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"F1={f1:.4f} P={precision:.4f} R={recall:.4f} tp={tp} fp={fp} fn={fn} "
          f"cases={len(cases)} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
