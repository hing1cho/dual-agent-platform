#!/usr/bin/env python3
"""成本归因报表（F-02，B-S4 design §3）：仅标准库。

- 读 logs/calls.jsonl（specs.md S7 形状），按 租户/功能 聚合：调用数、token 数、成本分。
- 表头含"合成演示数据"标注（铁律 1）。
- 判据（F-02 阈值表 #12）：报表总额 vs calls.jsonl 重算总额误差 ≤5%（确定性实现下 0%）。
- 用法：python3 scripts/cost_report.py [--tenant retail_demo_1]；从仓库根执行。
"""
import argparse
import json
import os
import sys

CALLS_PATH = os.path.join("logs", "calls.jsonl")


def load_calls(path=CALLS_PATH):
    """读调用日志；文件不存在=无调用（空报表），坏行跳过（append-only 对账容忍半行）。"""
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                print(f"WARN 跳过坏行: {line[:60]!r}", file=sys.stderr)
    return rows


def aggregate(rows, tenant=None):
    """按 (tenant_id, function) 聚合：{key: {calls, prompt_tokens, completion_tokens, cost_cents}}。"""
    agg = {}
    for r in rows:
        if tenant and r.get("tenant_id") != tenant:
            continue
        key = (r.get("tenant_id"), r.get("function"))
        cell = agg.setdefault(key, {"calls": 0, "prompt_tokens": 0,
                                    "completion_tokens": 0, "cost_cents": 0})
        cell["calls"] += 1
        cell["prompt_tokens"] += r.get("prompt_tokens") or 0
        cell["completion_tokens"] += r.get("completion_tokens") or 0
        cell["cost_cents"] += r.get("cost_cents") or 0
    return agg


def main():
    ap = argparse.ArgumentParser(description="成本归因报表（合成演示数据）")
    ap.add_argument("--tenant", default=None, help="仅统计指定租户")
    args = ap.parse_args()

    rows = load_calls()
    agg = aggregate(rows, tenant=args.tenant)
    # 重算总额=逐行 cost_cents 直接求和（单价在调用时签发，此处不二次计价）
    total_recomputed = sum(r.get("cost_cents") or 0 for r in rows)

    print("=" * 60)
    print("成本归因报表（合成演示数据，mock 单价，非真实计费）")
    print("=" * 60)
    if args.tenant:
        print(f"租户过滤：{args.tenant}")
    print(f"{'租户':<16}{'功能':<8}{'调用数':>6}{'prompt_tok':>12}{'completion_tok':>15}{'成本(分)':>9}")
    total_calls = 0
    total_prompt = 0
    total_completion = 0
    total_cost = 0
    for (tid, func) in sorted(agg):
        c = agg[(tid, func)]
        total_calls += c["calls"]
        total_prompt += c["prompt_tokens"]
        total_completion += c["completion_tokens"]
        total_cost += c["cost_cents"]
        print(f"{tid:<16}{func:<8}{c['calls']:>6}{c['prompt_tokens']:>12}"
              f"{c['completion_tokens']:>15}{c['cost_cents']:>9}")
    print("-" * 60)
    print(f"{'合计':<24}{total_calls:>6}{total_prompt:>12}{total_completion:>15}{total_cost:>9}")
    # F-02 判据：报表总额 vs 调用日志重算总额误差 ≤5%
    if total_recomputed == 0 and total_cost == 0:
        error_pct = 0.0
    else:
        error_pct = abs(total_cost - total_recomputed) / max(total_recomputed, 1) * 100
    print(f"对账：报表总额={total_cost} 分 vs calls.jsonl 重算={total_recomputed} 分"
          f" 误差={error_pct:.2f}%（判据 ≤5%）")
    return 0 if error_pct <= 5.0 else 1


if __name__ == "__main__":
    sys.exit(main())
