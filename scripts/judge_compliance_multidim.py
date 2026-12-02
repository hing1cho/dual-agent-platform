#!/usr/bin/env python3
"""合规 v2 的 46 道错题按多维度标签体系重判（新口径，与旧口径并列不覆盖）。

旧口径的 label_ok 用单一五类标签（可退/不可退/不合规/需确认/转人工）硬判，
无法表达复合场景：如"可退货但不退现金""七日内的质量问题可退但超期不可退"。
本脚本把结论拆成 5 个正交维度，逐维判真值与模型答案是否语义一致：

  1. eligibility 可退性：可退 / 不可退 / 有条件可退 / 不适用
  2. refund_form  退款形式：原路退回 / 现金 / 代金券 / 不适用（题目未涉及）
  3. timing       时限条件：七日内 / 超期 / 质量问题不受限 / 不适用
  4. compliance   合规性判定：合规 / 不合规 / 不适用
  5. route        处理路由：自动答复 / 需确认 / 转人工

判定契约（防刷分）：
- 维度值必须从答案文本语义推导，同义算一致；
- "不适用"必须答案确实未涉及该维度，不能把答非所问洗成不适用；
- 五维全一致才 correct；任一维冲突即 wrong；
- 只重判 v2 judge 里 verdict=wrong 的 46 题，其余题不重复调用。

用法：
  python3 scripts/judge_compliance_multidim.py --limit 4   # 冒烟
  python3 scripts/judge_compliance_multidim.py             # 全量 46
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
from typing import Any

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

CASES = ROOT / "data/external_sim/r_compliance_splits_v2.json"
BASE = ROOT / "reports/compliance_splits_llm_judge_v2.json"
OUT = ROOT / "reports/compliance_multidim_judge.json"
JUDGE_FUNCTION = "compliance_multidim_judge"

SYSTEM = (
    "你是电商退换货合规裁决的多维度判分员。只输出 JSON，不要解释。\n"
    "把「参考答案」与「候选答案」分别拆成 5 个维度，逐维判断是否语义一致：\n"
    "1. eligibility 可退性：可退 / 不可退 / 有条件可退 / 不适用\n"
    "2. refund_form 退款形式：原路退回 / 现金 / 代金券 / 不适用\n"
    "3. timing 时限条件：七日内 / 超期 / 质量问题不受限 / 不适用\n"
    "4. compliance 合规性：合规 / 不合规 / 不适用\n"
    "5. route 处理路由：自动答复 / 需确认 / 转人工\n"
    "严格规则：\n"
    "- 维度值必须从文本语义推导，同义表述算一致；\n"
    "- 「不适用」仅当该答案确实未涉及该维度；答非所问、回避问题不能算不适用；\n"
    "- 候选在真值基础上补充了真值未提及的维度，只要不与真值矛盾，该维 ok=1（补充≠冲突）；\n"
    "- 「需确认/转人工」与明确结论是不同结论，不得互相洗白；\n"
    "- 五维全部一致 verdict=correct，任一维真冲突 verdict=wrong。\n"
    "输出 JSON：\n"
    "{\"ref\":{\"eligibility\":..,\"refund_form\":..,\"timing\":..,\"compliance\":..,\"route\":..},"
    "\"ans\":{...同五维...},"
    "\"ok\":{\"eligibility\":0或1,...同五维...},"
    "\"verdict\":\"correct或wrong\",\"reason\":\"冲突维度的一句话说明\"}"
)
DIMS = ("eligibility", "refund_form", "timing", "compliance", "route")


def parse_judge(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        d = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            raise RuntimeError(f"judge 输出非 JSON：{text[:150]!r}")
        d = json.loads(m.group(0))
    ok = d.get("ok") or {}
    out = {
        "ref": d.get("ref") or {}, "ans": d.get("ans") or {},
        "ok": {k: int(bool(ok.get(k, 0))) for k in DIMS},
        "reason": str(d.get("reason", ""))[:300],
    }
    out["verdict"] = "correct" if all(out["ok"].values()) else "wrong"
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="合规错题多维度标签复判")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--sleep", type=float, default=0.1)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    base = json.loads(BASE.read_text(encoding="utf-8"))
    wrong = [r for r in base["results"] if r["verdict"] == "wrong"]
    if args.limit:
        wrong = wrong[: args.limit]
    cases = {
        c["case_id"]: c
        for split in json.loads(CASES.read_text(encoding="utf-8"))["splits"].values()
        for c in split
    }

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

        for i, r in enumerate(wrong, 1):
            if args.sleep:
                time.sleep(args.sleep)
            c = cases[r["case_id"]]
            prompt = (
                f"问题：{c['question']}\n\n"
                f"参考答案（真值）：{c['answer_truth']}\n\n"
                f"候选答案：{r['answer']}\n\n"
                "请逐维判定并输出 JSON。"
            )
            res = model_generate(
                request_id=f"cmp-md-{uuid.uuid4().hex[:10]}",
                tenant_id=TENANT, config=cfg, system=SYSTEM,
                user_prompt=prompt, function=JUDGE_FUNCTION,
            )
            if not res.get("ok"):
                degraded += 1
                j = {"ref": {}, "ans": {}, "ok": {k: 0 for k in DIMS},
                     "verdict": "wrong", "reason": f"judge degraded: {res.get('degrade_reason')}"}
            else:
                try:
                    j = parse_judge(res.get("answer") or "")
                except Exception as e:
                    degraded += 1
                    j = {"ref": {}, "ans": {}, "ok": {k: 0 for k in DIMS},
                         "verdict": "wrong", "reason": f"judge parse error: {e}"}
            if res.get("model_name"):
                models.add(str(res["model_name"]))
            results.append({
                "case_id": r["case_id"], "split": r["split"],
                "question": c["question"][:200],
                "answer_truth": c["answer_truth"][:300],
                "answer": r["answer"][:400],
                "old_expect": r["expected_label"],
                "old_dims": {"label_ok": r["label_ok"], "article_ok": r["article_ok"],
                             "facts_ok": r["facts_ok"]},
                **j,
            })
    finally:
        restore_model_mode(snapshot)

    correct = sum(1 for r in results if r["verdict"] == "correct")
    by_dim = {d: sum(1 for r in results if r["ok"][d]) for d in DIMS}
    rep = {
        "name": "合规 46 错题多维度标签复判（新口径，与旧口径并列）",
        "total": len(results), "correct": correct,
        "accuracy": round(correct / len(results), 4) if results else 0.0,
        "degraded_count": degraded, "model_names": sorted(models),
        "dim_agreement_counts": by_dim,
        "conflict_by_dim": {d: sum(1 for r in results if not r["ok"][d]) for d in DIMS},
        "method_note": "v2 judge: 补充不冲突算一致（ok=1），仅真冲突算 0；避免把额外正确信息当错误",
        "results": results,
        "boundary": [
            "仅重判 v2 judge 的 46 道 wrong，非全量准确率；旧口径 75.27% 不变、不覆盖。",
            "多维度把单一标签拆成正交维度，能表达'可退但不退现金'等复合场景。",
            "'不适用'不得用于洗白答非所问；prompt 已显式约束。",
            "degraded 调用不计入 correct。",
        ],
    }
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"total={rep['total']} correct={correct} accuracy={rep['accuracy']} degraded={degraded}")
    print("by_dim", by_dim)
    print("conflicts", rep["conflict_by_dim"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
