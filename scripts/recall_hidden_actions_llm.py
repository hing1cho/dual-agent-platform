#!/usr/bin/env python3
"""用真模型看完整 instruction（画像+目标），验证 14 个隐藏动作能否召回。

背景：rule 轨判定 14 个 gold 动作在目标段无触发词。但其中部分可能是
词表遗漏（如"物流情况"）或近义表述，真模型读完整目标+画像可能召回。

本脚本：
1. 对 13 道含隐藏动作的题，让 DeepSeek 抽取全部动作（给动作定义，不给 gold）；
2. 逐动作判定：词表可修 / 语义可召回 / 真隐藏（文本无依据）；
3. 与 rule 轨对照，输出真实召回率，不冒充全量 F1。

用法：python3 scripts/recall_hidden_actions_llm.py [--sleep 0.1]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from scripts.eval_external_e2e import (  # noqa: E402
    configure_model_mode, restore_model_mode,
)
from scripts.analyze_hidden_actions import load_tasks, has_trigger  # noqa: E402
from scripts.eval_tooluse_model import POS  # noqa: E402

HIDDEN = ROOT / "reports/ecom_hidden_actions.json"
OUT = ROOT / "reports/ecom_hidden_actions_recall.json"
KEYFILE = ROOT / "data/tenants/deepseek_key.cred"

ACTIONS_DESC = "\n".join(f"- {k}: {v}" for k, v in POS.items())

JUDGE_SYSTEM = (
    "你是电商客服动作标注器。给定用户画像和用户目标文本，判断需要调用哪些工具动作。\n"
    "可选动作及触发示例：\n" + ACTIONS_DESC + "\n"
    "规则：\n"
    "1. 只输出用户明确表达或强烈暗示的动作，条件句里'如果不成功才…'的备选动作也要输出。\n"
    "2. 用户画像里的支付方式（如京东E卡）若目标中涉及支付，也计入 manage_ecard。\n"
    "3. '物流情况/物流状态/查快递'都算 manage_order。\n"
    "4. 严格 JSON 输出：{\"actions\": [\"动作名\", ...], \"reason\": \"每个动作的触发依据\"}。"
)


TENANT = "retail_demo_1"


def extract_actions(text: str) -> Counter:
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        return Counter()
    try:
        d = json.loads(m.group(0))
    except Exception:
        return Counter()
    arr = d.get("actions", [])
    if not isinstance(arr, list):
        return Counter()
    return Counter(a.strip() for a in arr if isinstance(a, str) and a.strip() in POS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sleep", type=float, default=0.1)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--base-url", default="https://api.deepseek.com/v1")
    ap.add_argument("--key-ref", default="DEEPSEEK_API_KEY")
    ap.add_argument("--model-name", default="openai/deepseek-chat")
    args = ap.parse_args()
    out = Path(args.out)

    os.environ["DEEPSEEK_API_KEY"] = KEYFILE.read_text(encoding="utf-8").strip()
    hid = json.loads(HIDDEN.read_text(encoding="utf-8"))
    hidden_cases = {h["case_id"] for h in hid["hidden"]}
    hidden_pairs = Counter()
    for h in hid["hidden"]:
        hidden_pairs[(h["case_id"], h["action"])] += h["count"]
    tasks = [t for t in load_tasks() if t["case_id"] in hidden_cases]

    # 切到真模型模式（保存快照由 configure_model_mode 内部处理）
    snapshot = configure_model_mode(
        (TENANT,), args.base_url, args.key_ref, args.model_name)
    try:
        conn = sqlite3.connect(ROOT / "data/tenants/platform.db")
        try:
            cfg = load_tenant_config(conn, TENANT)
        finally:
            conn.close()
        if cfg.get("gateway_mode") != "model":
            raise RuntimeError("租户非 model 模式，拒绝静默替身")
        results = []
        for i, t in enumerate(tasks):
            prompt = (
                "【用户画像】\n" + re.sub(r"\s+", " ", t["profile"]).strip()[:1500] +
                "\n\n【用户目标】\n" + re.sub(r"\s+", " ", t["goal"]).strip()[:3000]
            )
            try:
                res = model_generate(
                    request_id=f"hidden-recall-{i}", tenant_id=TENANT,
                    config=cfg, system=JUDGE_SYSTEM, user_prompt=prompt,
                    function="hidden_action_recall",
                )
                ans = res.get("answer") or ""
                pred = extract_actions(ans)
                degraded = bool(res.get("degraded"))
            except Exception as e:
                ans, pred, degraded = f"ERROR {e}", Counter(), True
            for act, cnt in t["gold"].items():
                is_hidden = hidden_pairs.get((t["case_id"], act), 0) > 0
                if not is_hidden:
                    continue
                # 召回判定：模型预测包含该动作
                recalled = pred.get(act, 0) >= cnt
                # 词表可修：检查目标/画像是否有近义表述（宽松关键词）
                loose = []
                for kw in SYNONYMS.get(act, []):
                    if kw in t["goal"] or kw in t["profile"]:
                        loose.append(kw)
                results.append({
                    "case_id": t["case_id"], "action": act, "count": cnt,
                    "llm_pred": dict(pred), "llm_recalled": recalled,
                    "loose_keywords_found": loose,
                    "classify": (
                        "词表可修" if loose and not has_trigger(act, t["goal"])
                        else ("语义可召回" if recalled else "真隐藏/平台侧")
                    ),
                    "goal_excerpt": re.sub(r"\s+", " ", t["goal"]).strip()[:300],
                    "llm_answer": ans[:600],
                    "degraded": degraded,
                })
            if args.sleep:
                time.sleep(args.sleep)
    finally:
        restore_model_mode(snapshot)

    rep = {
        "name": "隐藏动作召回验证（真模型读完整画像+目标）",
        "total_hidden_instances": sum(r["count"] for r in results),
        "recalled_by_llm": sum(r["count"] for r in results if r["llm_recalled"]),
        "by_class": dict(Counter(r["classify"] for r in results)),
        "degraded_count": sum(1 for r in results if r["degraded"]),
        "results": results,
        "boundary": [
            "召回=模型预测包含该动作且次数达标；不等于端到端工具调用成功率。",
            "词表可修=目标/画像存在近义表述但 rule 词表未覆盖，属可实现提升。",
            "真隐藏=目标+画像均无文本依据，需平台侧画像 API / 工具 schema 才能召回。",
        ],
    }
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"instances={rep['total_hidden_instances']} recalled={rep['recalled_by_llm']} by_class={rep['by_class']} degraded={rep['degraded_count']}")
    for r in results:
        print(f"  {r['case_id']} {r['action']}x{r['count']} -> {r['classify']} llm_recalled={r['llm_recalled']} loose={r['loose_keywords_found']}")


SYNONYMS = {
    "manage_ecard": ["E卡", "e卡", "ecard", "余额", "充值", "礼品卡", "购物卡", "支付"],
    "manage_order": ["物流情况", "物流状态", "查快递", "收不到货", "为什么收不到", "下单", "购买", "取消订单", "地址"],
    "schedule_service": ["维修", "预约", "安装服务", "上门"],
}


if __name__ == "__main__":
    main()
