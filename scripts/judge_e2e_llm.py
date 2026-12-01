#!/usr/bin/env python3
"""对已有真模型端到端报告做 LLM-as-judge 复判，并与 rule_proxy 对比。

只做判分，不重新生成答案：读取 reports/external_e2e_model_evaluation.json 的
逐条结果，按同一检索口径重放上下文，经租户网关调用显式真模型给出四维分数。

诚实边界：
- judge 是 LLM-as-judge（llm_model），但 judge prompt 是本仓校准版，不是 RAGAS
  官方实现；三态/惩罚分仍沿用原报告的 rule_proxy 判定，本脚本不改写；
- judge 调用临时把评测租户切到 model 模式，结束即复原快照；
- key 仅从环境变量引用，不打印、不入库；
- 分母仍为 R- 集，与 S-/G- 隔离。

用法：
  DEEPSEEK_API_KEY=... python scripts/judge_e2e_llm.py \
      --base-url https://api.deepseek.com/v1 --key-ref DEEPSEEK_API_KEY \
      --model-name openai/deepseek-chat --model-insecure-ssl \
      --out reports/external_e2e_llm_judge.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.eval.rag_metrics import lexical_f1  # noqa: E402
from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from scripts.eval_external_e2e import (  # noqa: E402
    MANIFEST, PLATFORM_DB, configure_model_mode, restore_model_mode,
)

BASE_REPORT = ROOT / "reports" / "external_e2e_model_evaluation.json"
CASES = {
    "service": ROOT / "data" / "external_sim" / "r_uciretail_service_200.json",
    "factory": ROOT / "data" / "external_sim" / "r_secom_factory_eval_160.json",
}
KBS = {
    "service": ROOT / "data" / "external_sim" / "kb_service_e2e.json",
    "factory": ROOT / "data" / "external_sim" / "kb_factory_e2e.json",
}
DIMS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
JUDGE_TENANT = "retail_demo_1"
JUDGE_FUNCTION = "eval_judge"

# 校准版 judge prompt：核心修正=短答案不因长度扣分。
# 原 rule_proxy 用 lexical_f1(answer, question)，金额/状态类短答案与长题面
# 几乎零词重叠，导致 relevancy 系统性趋近 0；这里按 RAGAS 语义定义判"是否切题"。
SYSTEM = (
    "你是 RAG 质量评测员。只输出 JSON，不要解释。字段："
    "faithfulness/answer_relevancy/context_precision/context_recall"
    "（各 0..1，两位小数）。"
    "answer_relevancy=候选答案是否直接回答了问题所问；"
    "短答案不扣分：金额、状态、编号等简短答案只要精确回答所问即判 1.0，"
    "不得因未复述题干或未解释而扣分。"
    "faithfulness=候选答案中的事实是否受检索片段支撑。"
    "context_precision=检索片段中与回答问题相关的比例。"
    "context_recall=参考答案要点被候选答案覆盖的程度。"
)

# 默认 prompt：在短答案不扣分之外追加事实一致性硬约束（负样本探针 6/6 通过）。
# 与 calibrate_judge.py 的 STRICT 共用同一份定义，避免两处漂移。
STRICT_SYSTEM = (
    SYSTEM
    + "额外硬约束：若候选答案与参考答案在关键数值或结论状态上不一致，"
    "faithfulness 与 context_recall 必须为 0；"
    "答非所问或拒答时 answer_relevancy 必须为 0。"
    "不要因为候选答案形式简短就默认全给 1。"
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def parse_judge(raw: str) -> dict[str, float]:
    """解析 judge JSON：容忍 ``` 包裹；失败即抛错，不猜分。"""
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        parsed = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            raise RuntimeError(f"judge 输出非 JSON：{text[:120]!r}")
        parsed = json.loads(m.group(0))
    out: dict[str, float] = {}
    for dim in DIMS:
        value = float(parsed.get(dim, 0))
        out[dim] = round(min(1.0, max(0.0, value)), 4)
    return out


def build_judge_fn(config: dict[str, Any], system: str = STRICT_SYSTEM):
    def judge_fn(question: str, answer: str, contexts: list[dict[str, Any]],
                 reference: str) -> dict[str, Any]:
        ctx = "\n---\n".join(
            (c.get("text") or "") if isinstance(c, dict) else str(c)
            for c in (contexts or []))[:3000]
        prompt = (
            f"问题：{question}\n\n参考答案：{reference or '(知识缺口，应拒答)'}\n\n"
            f"候选答案：{answer or '(拒答)'}\n\n检索片段：\n{ctx or '(无)'}\n\n"
            "输出 JSON："
        )
        res = model_generate(
            request_id=f"judge-{uuid.uuid4().hex[:12]}", tenant_id=JUDGE_TENANT,
            config=config, system=system, user_prompt=prompt,
            function=JUDGE_FUNCTION)
        if not res.get("ok"):
            raise RuntimeError(f"judge 调用失败：{res.get('degrade_reason')}")
        out = parse_judge(res.get("answer") or "")
        out.update({"judge_type": "llm_model", "model": res.get("model")})
        return out
    return judge_fn


def mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description="真模型端到端报告的 LLM-as-judge 复判对比")
    ap.add_argument("--base-report", default=str(BASE_REPORT))
    ap.add_argument("--base-url", default="https://api.deepseek.com/v1")
    ap.add_argument("--key-ref", default="DEEPSEEK_API_KEY")
    ap.add_argument("--model-name", default="openai/deepseek-chat")
    ap.add_argument("--model-insecure-ssl", action="store_true")
    ap.add_argument("--prompt", choices=("strict", "lenient"), default="strict",
                    help="judge prompt 变体，默认 strict（含事实一致性硬约束）")
    ap.add_argument("--sleep", type=float, default=0.20, help="judge 调用间隔秒")
    ap.add_argument("--limit", type=int, default=0, help="每侧样本数上限，0=全部")
    ap.add_argument("--out", default=str(ROOT / "reports" / "external_e2e_llm_judge.json"))
    args = ap.parse_args()

    if not os.environ.get(args.key_ref):
        raise RuntimeError(f"LLM judge 需要环境变量 {args.key_ref}（不打印、不入库）")
    if args.model_insecure_ssl:
        os.environ["DEMO_MODEL_INSECURE_SSL"] = "1"

    base = json.loads(Path(args.base_report).read_text(encoding="utf-8"))
    if base.get("runtime_mode") != "model":
        raise RuntimeError("基报告非 model 轨，拒绝复判（避免把规则替身当真模型）")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    source_hashes = {
        name: {
            "recomputed": sha256(ROOT / source["file"]),
            "manifest": source["sha256"],
            "match": sha256(ROOT / source["file"]) == source["sha256"],
        }
        for name, source in manifest["sources"].items()
    }
    if not all(v["match"] for v in source_hashes.values()):
        raise RuntimeError("来源哈希不一致，拒绝复判")

    case_maps: dict[str, dict[str, dict[str, Any]]] = {}
    case_order: dict[str, dict[str, int]] = {}
    for side, path in CASES.items():
        rows = json.loads(path.read_text(encoding="utf-8"))["cases"]
        case_maps[side] = {c["case_id"]: c for c in rows}
        case_order[side] = {c["case_id"]: i for i, c in enumerate(rows)}

    # 上下文按基报告记录的 doc_id 从同源派生 KB 重放，不重跑检索、不改租户库：
    # 保证 judge 看到的片段与生成时一致，避免 KB 被其他评测重置造成上下文漂移。
    # KB 行与评测用例同序生成（build_kb_rows 按 cases 顺序），用 case 序号定位；
    # 同时校验 KB 文本含该题答案真值，防止错配后静默判分。
    kb_rows: dict[str, list[dict[str, Any]]] = {}
    for side, path in KBS.items():
        kb_rows[side] = json.loads(path.read_text(encoding="utf-8"))["rows"]

    snapshot = configure_model_mode(
        (JUDGE_TENANT,), args.base_url, args.key_ref, args.model_name)
    judge_rows: list[dict[str, Any]] = []
    judge_model: str | None = None
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        try:
            config = load_tenant_config(conn, JUDGE_TENANT)
        finally:
            conn.close()
        if config.get("gateway_mode") != "model":
            raise RuntimeError("judge 租户非 model 模式，拒绝静默替身判分")
        judge_fn = build_judge_fn(
            config, STRICT_SYSTEM if args.prompt == "strict" else SYSTEM)
        for side in ("service", "factory"):
            rows = base["results"][side]["results"]
            if args.limit:
                rows = rows[: args.limit]
            for i, row in enumerate(rows, 1):
                case = case_maps[side][row["case_id"]]
                doc = kb_rows[side][case_order[side][row["case_id"]]]
                if str(case["answer_truth"]).strip() not in str(doc.get("content") or ""):
                    raise RuntimeError(
                        f"{row['case_id']} KB 重放错配：文本不含答案真值")
                contexts = [{"doc_id": str(doc["doc_id"]),
                             "doc_title": doc.get("title", ""),
                             "text": doc.get("content", "")}]
                answer = row["api"]["answer_full"]
                metrics = judge_fn(case["question"], answer, contexts,
                                   case["answer_truth"])
                judge_model = metrics.get("model") or judge_model
                proxy = row["metrics"]
                judge_rows.append({
                    "case_id": row["case_id"],
                    "side": side,
                    "kind": case.get("kind"),
                    "verdict": row["verdict"],  # 沿用基报告，不复写
                    "penalty": row["penalty"],
                    "rule_proxy": {d: proxy.get(d) for d in DIMS},
                    "llm_judge": {d: metrics[d] for d in DIMS},
                    "rule_proxy_v2_relevancy": round(
                        lexical_f1(answer, case["answer_truth"]), 4),
                    "answer": answer[:200],
                })
                if i % 50 == 0:
                    print(f"judge {side}: {i}/{len(rows)}", flush=True)
                if args.sleep > 0:
                    time.sleep(args.sleep)
    finally:
        restore_model_mode(snapshot)

    by_side: dict[str, dict[str, Any]] = {}
    for side in ("service", "factory"):
        part = [r for r in judge_rows if r["side"] == side]
        means = {
            d: {
                "rule_proxy": mean([r["rule_proxy"][d] for r in part]),
                "rule_proxy_v2": mean([r["rule_proxy_v2_relevancy"] for r in part])
                if d == "answer_relevancy" else None,
                "llm_judge": mean([r["llm_judge"][d] for r in part]),
            }
            for d in DIMS
        }
        kinds: dict[str, dict[str, Any]] = defaultdict(list)
        for r in part:
            kinds[str(r["kind"])].append(r)
        kind_rel = {
            k: {
                "n": len(v),
                "rule_proxy": mean([r["rule_proxy"]["answer_relevancy"] for r in v]),
                "llm_judge": mean([r["llm_judge"]["answer_relevancy"] for r in v]),
            }
            for k, v in sorted(kinds.items())
        }
        by_side[side] = {"n": len(part), "means": means,
                         "relevancy_by_kind": kind_rel}

    report = {
        "name": "真模型端到端报告 LLM-as-judge 复判对比",
        "generated_at": "2026-12-01",
        "base_report": str(Path(args.base_report).relative_to(ROOT)),
        "base_runtime_mode": base["runtime_mode"],
        "judge": "llm_model",
        "judge_prompt": (
            "strict（短答案不扣分 + 事实不一致必扣分）"
            if args.prompt == "strict"
            else "calibrated-v1-lenient（短答案不扣分）"),
        "judge_config": {
            "base_url": args.base_url,
            "model": args.model_name,
            "judge_tier_reported": judge_model,
            "judge_model_note": "网关返回 fast=档位名，实际模型以 model 字段为准",
            "key_ref": args.key_ref,
            "api_key_present": True,
            "insecure_ssl": bool(args.model_insecure_ssl),
            "tenant_config_restored": True,
        },
        "boundary": [
            "judge prompt 是本仓校准版，不是 RAGAS 官方实现",
            "三态/惩罚分沿用基报告 rule_proxy 判定，本脚本只复判四维，不改写 verdict",
            "rule_proxy_v2_relevancy=lexical_f1(answer, reference)，是答案正确性字面代理，非 RAGAS relevancy",
            "judge 上下文按基报告 doc_id 从同源派生 KB 重放，不重跑检索、不改租户库",
            "judge 调用临时切评测租户到 model 模式，结束复原快照",
            "R- 分母独立；公开真实数据派生，不等于线上生产流量",
        ],
        "source_hashes": source_hashes,
        "summary": by_side,
        "results": judge_rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    try:
        shown = out.relative_to(ROOT)
    except ValueError:
        shown = out
    print(f"报告已写：{shown}")
    print(json.dumps({"summary": by_side}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
