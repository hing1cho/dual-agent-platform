#!/usr/bin/env python3
"""中英跨语言意图识别对照实验：中文模型答英文题会不会掉点。

问题：Bitext 27K 是英文题，DeepSeek 是中文模型。如果用中文 prompt 让模型
判英文题的意图，会不会比英文 prompt 差？中文用户真实提问又如何？

实验设计（三条件，同题对照）：
  A. 英文题 + 英文指令（EN-EN）：基线
  B. 英文题 + 中文指令（EN-ZH）：中文模型处理英文题
  C. 中文题 + 中文指令（ZH-ZH）：中文用户真实场景
     C 用规则把英文题翻成中文问法（保留意图关键词），近似中文问法；
     不做机器翻译以免引入不可控变量。

采样：27 意图 × 3 题 = 81 题，固定 seed 可复现。
判据：模型输出的意图标签 == 数据集标注，题目级 accuracy。
口径隔离：与 TF-IDF+NB 的 98.55% 不同（那是分类器，这是 LLM 零样本），
并列报告，禁止混算。

用法：python3 scripts/eval_crosslingual_intent.py [--limit N] [--sleep 0.1]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import sqlite3
import sys
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from scripts.eval_compliance_model import (  # noqa: E402
    DEFAULT_BASE_URL, DEFAULT_KEY_REF, DEFAULT_MODEL, KEY_FILE, TENANT, load_key,
)
from scripts.eval_external_e2e import (  # noqa: E402
    PLATFORM_DB, configure_model_mode, restore_model_mode,
)

DATA = ROOT / "data/public_sources/bitext_openset/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
OUT = ROOT / "reports/crosslingual_intent.json"
SEED = 42

# 意图英文标识 → 中文名称（用于中文 prompt 的候选列表）
ZH_NAMES = {
    "cancel_order": "取消订单", "change_order": "修改订单",
    "change_shipping_address": "修改收货地址", "check_cancellation_fee": "查询取消费用",
    "check_invoice": "查询发票", "check_payment_methods": "查询支付方式",
    "check_refund_policy": "查询退款政策", "complaint": "投诉",
    "contact_customer_service": "联系客服", "contact_human_agent": "联系人工客服",
    "create_account": "创建账号", "delete_account": "注销账号",
    "delivery_options": "配送方式", "delivery_period": "配送时效",
    "edit_account": "修改账号资料", "get_invoice": "获取发票",
    "get_refund": "申请退款", "newsletter_subscription": "订阅资讯",
    "payment_issue": "支付问题", "place_order": "下单",
    "recover_password": "找回密码", "registration_problems": "注册问题",
    "review": "评价晒单", "set_up_shipping_address": "设置收货地址",
    "switch_account": "切换账号", "track_order": "查询物流",
    "track_refund": "查询退款进度",
}

# 英文问法 → 中文问法（规则模板，按意图映射，保留关键动作）
ZH_TEMPLATE = {
    "cancel_order": "我想取消订单 {n}", "change_order": "我要修改订单里的商品 {n}",
    "change_shipping_address": "收货地址填错了，想改地址 {n}",
    "check_cancellation_fee": "取消订单要扣多少钱 {n}",
    "check_invoice": "查一下发票 {n}", "check_payment_methods": "支持哪些支付方式 {n}",
    "check_refund_policy": "退款政策是什么 {n}", "complaint": "我要投诉 {n}",
    "contact_customer_service": "怎么联系客服 {n}", "contact_human_agent": "转人工客服 {n}",
    "create_account": "我要注册账号 {n}", "delete_account": "我要注销账号 {n}",
    "delivery_options": "有哪些配送方式 {n}", "delivery_period": "几天能送到 {n}",
    "edit_account": "我要修改账号资料 {n}", "get_invoice": "帮我开发票 {n}",
    "get_refund": "我要申请退款 {n}", "newsletter_subscription": "我要订阅资讯 {n}",
    "payment_issue": "付不了款 {n}", "place_order": "我要下单 {n}",
    "recover_password": "忘记密码了 {n}", "registration_problems": "注册失败 {n}",
    "review": "我要写评价 {n}", "set_up_shipping_address": "我要设置收货地址 {n}",
    "switch_account": "我要切换账号 {n}", "track_order": "查一下物流到哪了 {n}",
    "track_refund": "退款到哪一步了 {n}",
}


def load_sample(per_intent: int = 3) -> list[dict]:
    rows = list(csv.DictReader(open(DATA, encoding="utf-8")))
    by = defaultdict(list)
    for r in rows:
        by[r["intent"]].append(r["instruction"])
    rng = random.Random(SEED)
    out = []
    for intent in sorted(by):
        # 去 ±50% 长度波动取 3 个多样化问法
        items = sorted(set(by[intent]), key=lambda x: len(x))
        step = max(1, len(items) // (per_intent + 1))
        picks = [items[step * (i + 1)] for i in range(per_intent) if step * (i + 1) < len(items)]
        while len(picks) < per_intent:
            picks.append(rng.choice(items))
        for q in picks:
            out.append({"intent": intent, "question_en": q,
                        "question_zh": ZH_TEMPLATE[intent].format(n="")})
    return out


def prompts(q: dict, cond: str, labels: list[str]) -> tuple[str, str]:
    if cond == "EN-EN":
        sys_p = ("Classify the customer support intent. Reply with ONE intent label from the list, "
                 "nothing else.\nLabels: " + ", ".join(labels))
        return sys_p, f"Customer message: {q['question_en']}"
    if cond == "EN-ZH":
        sys_p = ("你是电商客服意图分类器。只输出下面列表中的一个英文意图标签，不要输出其他内容。\n"
                 "可选标签：" + ", ".join(labels))
        return sys_p, f"用户消息（英文）：{q['question_en']}\n请输出意图标签："
    sys_p = ("你是电商客服意图分类器。只输出下面列表中的一个英文意图标签，不要输出其他内容。\n"
             "可选标签：" + ", ".join(labels))
    return sys_p, f"用户消息：{q['question_zh']}\n请输出意图标签："


def parse_label(ans: str, labels: list[str]) -> str | None:
    text = (ans or "").strip()
    for lab in labels:
        if re.search(rf"\b{re.escape(lab)}\b", text):
            return lab
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="中英跨语言意图对照")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--sleep", type=float, default=0.08)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    sample = load_sample()
    if args.limit:
        sample = sample[: args.limit]
    labels = sorted(ZH_NAMES)

    snapshot = configure_model_mode(
        (TENANT,), args.base_url, args.key_ref, args.model_name)
    results = []
    degraded = 0
    models: set[str] = set()
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        try:
            cfg = load_tenant_config(conn, TENANT)
        finally:
            conn.close()
        if cfg.get("gateway_mode") != "model":
            raise RuntimeError("租户非 model 模式，拒绝静默替身")
        for i, q in enumerate(sample, 1):
            row = {"intent": q["intent"], "question_en": q["question_en"],
                   "question_zh": q["question_zh"], "conditions": {}}
            for cond in ("EN-EN", "EN-ZH", "ZH-ZH"):
                if args.sleep:
                    time.sleep(args.sleep)
                sp, up = prompts(q, cond, labels)
                res = model_generate(
                    request_id=f"xl-{i}-{cond}-{uuid.uuid4().hex[:6]}",
                    tenant_id=TENANT, config=cfg, system=sp, user_prompt=up,
                    function="crosslingual_intent",
                )
                if not res.get("ok"):
                    degraded += 1
                    pred, raw = None, f"DEGRADED {res.get('degrade_reason')}"
                else:
                    raw = res.get("answer") or ""
                    pred = parse_label(raw, labels)
                if res.get("model_name"):
                    models.add(str(res["model_name"]))
                row["conditions"][cond] = {
                    "pred": pred, "raw": raw[:200],
                    "correct": pred == q["intent"],
                }
            results.append(row)
    finally:
        restore_model_mode(snapshot)

    summary = {}
    for cond in ("EN-EN", "EN-ZH", "ZH-ZH"):
        ok = sum(1 for r in results if r["conditions"][cond]["correct"])
        none = sum(1 for r in results if r["conditions"][cond]["pred"] is None)
        summary[cond] = {"correct": ok, "total": len(results),
                         "accuracy": round(ok / len(results), 4) if results else 0,
                         "no_label": none}

    rep = {
        "name": "中英跨语言意图识别对照（DeepSeek 答英文/中文题）",
        "sample_per_intent": 3, "total": len(results),
        "seed": SEED, "degraded_count": degraded,
        "model_names": sorted(models),
        "summary": summary,
        "results": results,
        "boundary": [
            "三类条件同题对照（C 为中文规则模板问法，非真人翻译），只测意图标签抽取。",
            "与 TF-IDF+NB 分类器 98.55% 口径不同（LLM 零样本），并列报告禁止混算。",
            "no_label=模型输出不在 27 类标签内，计为错误。",
            "degraded 不计入正确率。",
        ],
    }
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("summary:", json.dumps(summary, ensure_ascii=False))
    print("degraded", degraded, "models", sorted(models))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
