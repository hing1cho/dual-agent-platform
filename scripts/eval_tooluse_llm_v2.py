#!/usr/bin/env python3
"""工具调用真模型轨 v2：强化 E 卡/支付动作触发的 prompt（不改数据与判据）。

v1 问题（reports/service_capability_ecomb_llm_v2.json，F1=0.7737）：
FN 集中在 manage_ecard(17)。逐条分析 ECom-Bench 训练样本发现：用户目标段里
"用京东E卡支付""咨询E卡使用说明""退款退到E卡余额"均属 manage_ecard 的 gold，
v1 的"仅咨询不触发"规则让模型把这些当咨询漏掉。

v2 改动（仅 prompt，从训练样本语义派生，不读 test gold）：
- manage_ecard 定义明确：E 卡/余额/购物卡/充值的"咨询说明、用于支付、退款入账"
  均算动作；
- 保留负向：仅咨询"退货政策"这类不涉及具体动作的仍不触发。

与 v1 / 规则轨 / 融合轨并列，禁止混算覆盖。
"""
from __future__ import annotations

import argparse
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
from scripts.eval_tooluse_llm import ECOMB_TASKS, POS, load_tasks, parse_actions  # noqa: E402

DEFAULT_OUT = ROOT / "reports/service_capability_ecomb_llm_v2_prompt.json"
FUNCTION = "tooluse_action_extract_v2"

SYSTEM = (
    "你是电商客服工具路由助手。根据用户目标，从下列动作中选出应调用的工具动作。\n"
    "动作定义：\n"
    "- manage_return：提交退货/退款退货申请\n"
    "- manage_exchange：申请换货/换新\n"
    "- manage_invoice：开具发票\n"
    "- manage_urgent：加急、投诉升级、举报、赔偿、价保申请\n"
    "- manage_order：下单、取消订单、查询订单状态/物流、修改收货地址\n"
    "- schedule_service：预约安装/维修/上门服务\n"
    "- manage_ecard：E卡/京东E卡/ecard/余额/购物卡/充值相关。注意：只要用户提到"
    "用E卡支付、咨询E卡使用说明、退款退到E卡余额、E卡余额不足，都算 manage_ecard 动作，"
    "即使只是'咨询说明'也算。\n"
    "- register_cashback_by_review：晒单返现登记、返现资格验证\n\n"
    "规则：\n"
    "1. 只依据用户目标段明确表达的信息；画像描述不算动作；"
    "但括号里'禁止向客服透露'的数字/ID 仍是用户目标事实，算动作依据。\n"
    "2. 条件句（'如果…就…'）中满足条件时执行的动作也要选出。\n"
    "3. '仅咨询退货/换货政策'不触发执行动作；但'E卡咨询'按上述定义始终触发 manage_ecard。\n"
    "4. 同一动作在用户明确要求多次执行时（'买2台''取消两个订单''退所有商品'）"
    "重复列出；否则每类只列一次。\n"
    "5. 无明确动作时输出空数组。\n"
    "输出格式：仅输出 JSON 数组，如 [\"manage_order\",\"manage_ecard\"]，不要任何解释。"
)


def main() -> int:
    ap = argparse.ArgumentParser(description="工具调用真模型轨 v2（强化 E卡触发）")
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
                request_id=f"ecb-v2-{uuid.uuid4().hex[:12]}",
                tenant_id=TENANT, config=config, system=SYSTEM,
                user_prompt=f"用户目标：\n{text}\n\n输出动作 JSON 数组：",
                function=FUNCTION,
            )
            ok = bool(res.get("ok"))
            degraded += bool(res.get("degraded"))
            pred = Counter(parse_actions(res.get("answer") or "", valid)) if ok else Counter()
            hit = gold & pred
            tp += sum(hit.values())
            fp += sum((pred - gold).values())
            fn += sum((gold - pred).values())
            cases.append({
                "case_id": f"R-ECB-V2-{i:03d}",
                "actions_gold": dict(sorted(gold.items())),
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
        "name": "R-ECB 工具调用真模型轨 v2（强化 E卡/支付动作 prompt）",
        "generated_at": "2026-12-02",
        "evaluator": "scripts/eval_tooluse_llm_v2.py",
        "dataset": "ECom-Bench (EMNLP 2025 Industry)",
        "sha256": sha256(ECOMB_TASKS),
        "method": "DeepSeek 读用户目标段 + 8 动作定义（E卡触发强化），抽取动作多重集",
        "model_names": sorted({c["model"] for c in cases if c["model"]}),
        "degraded_count": degraded,
        "total": len(cases),
        "gold_actions_total": sum(sum(c["actions_gold"].values()) for c in cases),
        "pred_actions_total": sum(sum(c["actions_pred"].values()) for c in cases),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
        "boundary": [
            "模型只看到用户目标段 + 8 动作定义，不看 gold/metadata.actions",
            "prompt 改动从训练样本语义派生，不读 test gold",
            "动作名对齐粒度，非参数级/端到端成功率；degraded 计空动作",
            "与 v1/规则轨/融合轨并列，禁止混算覆盖",
        ],
        "cases": cases,
    }
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"F1={f1:.4f} P={precision:.4f} R={recall:.4f} tp={tp} fp={fp} fn={fn} "
          f"cases={len(cases)} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
