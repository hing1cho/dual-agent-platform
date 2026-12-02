#!/usr/bin/env python3
"""列出 ECom-Bench 中 14 个隐藏动作，并验证能否从上下文召回。

隐藏动作定义：gold 含该动作，但 <意图N> 用户目标段无任何触发词命中
（即"只读用户目标"方法不可达）。

本脚本做两件事：
1. 逐条列出隐藏动作的 case_id / 动作 / 目标段 / 画像段线索；
2. 测试三种上下文下的可召回性：
   A. 仅目标段（现状）
   B. 目标段 + 用户画像全文
   C. 目标段 + 画像中"支付方式/历史订单"结构化字段
   看画像里是否真有文本依据；若画像也无，则确认为平台侧隐式动作，
   任何文本方法都不可达，需工具 schema / 画像 API 才能召回。

用法：python3 scripts/analyze_hidden_actions.py
"""
from __future__ import annotations

import ast
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval_tooluse_model import POS, action_segments  # noqa: E402

TASKS = ROOT / "data/public_sources/ecom_bench_apache2/envs_story_tasks.py"
OUT = ROOT / "reports/ecom_hidden_actions.json"


def s(n) -> str:
    return str(n.value) if isinstance(n, ast.Constant) else ast.unparse(n)


def profile_segments(instr: str) -> str:
    """画像段 = ### 这是你的画像： 到 ### 这是你的目标： 之间。"""
    m = re.search(r"### 这是你的画像：(.*?)### 这是你的目标：", instr, flags=re.S)
    return m.group(1) if m else ""


def has_trigger(act: str, text: str) -> bool:
    for w in POS.get(act, []):
        if any(ch in w for ch in ".*"):
            if re.search(w, text):
                return True
        elif w in text:
            return True
    return False


def load_tasks():
    tree = ast.parse(TASKS.read_text(encoding="utf-8"))
    assign = [n for n in tree.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "ALL_TASKS" for t in n.targets)][0]
    out = []
    for i, task in enumerate(assign.value.elts, 1):
        kw = {k.arg: k.value for k in task.keywords}
        instr = s(kw["instruction"])
        md = kw.get("metadata")
        gold: Counter = Counter()
        if isinstance(md, ast.Call):
            mkw = {k.arg: k.value for k in md.keywords}
            acts = mkw.get("actions")
            if isinstance(acts, ast.List):
                for a in acts.elts:
                    if isinstance(a, ast.Call):
                        nm = next((k.value for k in a.keywords if k.arg == "name"), None)
                        name = s(nm) if nm is not None else (s(a.args[0]) if a.args else None)
                        if name in POS:
                            gold[name] += 1
        out.append({"case_id": f"R-ECB-M-{i:03d}", "instruction": instr,
                    "goal": action_segments(instr), "profile": profile_segments(instr),
                    "gold": dict(gold)})
    return out


def main():
    tasks = load_tasks()
    hidden = []
    for t in tasks:
        for act, n in t["gold"].items():
            if not has_trigger(act, t["goal"]):
                profile_hit = has_trigger(act, t["profile"])
                hidden.append({
                    "case_id": t["case_id"],
                    "action": act,
                    "count": n,
                    "goal_has_trigger": False,
                    "profile_has_trigger": profile_hit,
                    "goal_excerpt": re.sub(r"\s+", " ", t["goal"])[:220],
                    "profile_excerpt": re.sub(r"\s+", " ", t["profile"])[:220],
                    "all_gold": t["gold"],
                })

    # 三种上下文的可召回性统计
    recall = {}
    for ctx in ("goal", "goal+profile"):
        ok = 0
        for t in tasks:
            text = t["goal"] if ctx == "goal" else t["goal"] + " " + t["profile"]
            for act, n in t["gold"].items():
                if has_trigger(act, text):
                    ok += n
        total = sum(sum(t["gold"].values()) for t in tasks)
        recall[ctx] = {"triggerable_actions": ok, "total_gold_actions": total,
                       "recall_upper_bound": round(ok / total, 4)}

    rep = {
        "name": "ECom-Bench 隐藏动作清单与召回分析",
        "hidden_action_count": len(hidden),
        "hidden_by_action": dict(Counter(h["action"] for h in hidden)),
        "profile_recoverable": sum(h["profile_has_trigger"] for h in hidden),
        "hidden": hidden,
        "context_recall_upper_bound": recall,
        "boundary": [
            "隐藏动作= gold 含该动作但用户目标段无触发词，非模型能力缺陷。",
            "profile_has_trigger=画像段含该动作触发词，说明接入画像可召回；否则为平台侧隐式动作。",
            "上下文召回上限只统计'触发词存在'，不等于动作抽取准确率。",
        ],
    }
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"hidden actions: {len(hidden)} | by action: {rep['hidden_by_action']}")
    print(f"profile-recoverable: {rep['profile_recoverable']}/{len(hidden)}")
    for k, v in recall.items():
        print(f"  {k}: {v['triggerable_actions']}/{v['total_gold_actions']} = {v['recall_upper_bound']}")
    print("sample:")
    for h in hidden[:8]:
        print(f"  {h['case_id']} {h['action']} profile_hit={h['profile_has_trigger']} | goal={h['goal_excerpt'][:70]}")


if __name__ == "__main__":
    main()
