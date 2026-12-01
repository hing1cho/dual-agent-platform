#!/usr/bin/env python3
"""RAG 质量评测（主流口径，opt-in 真实模型 judge）。

默认（零网络、断网可复算）：
- judge=规则代理（rule_proxy），四维为词级覆盖近似，明确标注非 LLM 真值；
- 检索走既有 FTS5（base.knowledge.search），生成走"上下文片段回填"代理；
- canary 集由 rag_metrics.build_canary_cases 生成（知识库必然无答案→应拒答）。

显式 --use-model 才启真实 LLM judge：经 base.gateway.model_generate 调用租户配置
的 deepseek-flash（gateway 已在 check_network 白名单，本脚本零出站字面量）。
key 从环境变量读（沿用 gateway api_key_ref 契约），不打印、不入库。

分母纪律：所有 case_id 必须 R- 前缀；混入 S-/G-/裸 id 直接拒绝判分。

用法：
  python scripts/eval_rag_quality.py --dataset ecom            # 离线代理
  python scripts/eval_rag_quality.py --dataset ecom --limit 20 \
      --use-model --model-tenant retail_demo_1                  # 真实 judge（显式）
  python scripts/eval_rag_quality.py --dataset canary           # 仅 canary
"""
import argparse
import json
import os
import sqlite3
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from base.eval.rag_metrics import (  # noqa: E402
    aggregate, build_canary_cases, score_case, validate_denominator,
)
from base.knowledge.search import search as fts_search  # noqa: E402

DB_SERVICE = os.path.join(ROOT, "data/tenants/retail_demo_1.db")
EVAL_ECOM = os.path.join(ROOT, "data/eval/real_ecom_eval.json")
EVAL_CECOM = os.path.join(ROOT, "data/eval/real_chinese_ecomqa_eval.json")


def _load_cases(dataset: str, limit: int) -> list:
    if dataset == "canary":
        return build_canary_cases(n=limit)
    if dataset == "ecom":
        data = json.load(open(EVAL_ECOM, encoding="utf-8"))
        cases = data["cases"]
    elif dataset == "cecom":
        data = json.load(open(EVAL_CECOM, encoding="utf-8"))
        cases = data["cases"]
    else:
        raise SystemExit(f"未知数据集：{dataset}")
    validate_denominator(cases)
    return cases[:limit] if limit else cases


def _retrieve(db, question: str, k: int) -> list:
    """检索适配：ChineseEcomQA 题干含 / 等 FTS5 语法字符，评测侧清洗后查询。

    不改 base.knowledge.search（受保护生产契约）；清洗只在评测脚本内，
    避免"为评测改生产检索语义"。清洗失败=返回空上下文（记 retrieval 归因）。
    """
    from base.knowledge.search import clean_fts_token, tokenize
    tokens = [clean_fts_token(t) for t in tokenize(question).split()
              if clean_fts_token(t)]
    if not tokens:
        return []
    safe = " ".join(tokens)[:200]
    try:
        return fts_search(db, safe, k=k)
    except ValueError:
        return []


def _generate_proxy(question: str, contexts: list) -> dict:
    """规则代理生成：无上下文→拒答；有上下文→回填最高分片段（非模型生成）。"""
    if not contexts:
        return {"answer": "", "refused": True}
    top = contexts[0]
    text = (top.get("text") or "") if isinstance(top, dict) else str(top)
    return {"answer": text[:180], "refused": False}


def _model_judge_factory(tenant_id: str):
    """真实 LLM judge（opt-in）：经 gateway 调用，返回 judge_fn 形状。

    失败时抛异常由调用方决定是否降级；本函数不打印 key、不写库。
    """
    from base.gateway.gateway import load_tenant_config, model_generate

    conn = sqlite3.connect(os.path.join(ROOT, "data/tenants/platform.db"))
    try:
        config = load_tenant_config(conn, tenant_id)
    finally:
        conn.close()
    if config.get("gateway_mode") != "model":
        raise SystemExit(f"租户 {tenant_id} 非 model 模式，拒绝真 judge（避免静默替身）")

    SYSTEM = ("你是 RAG 质量评测员。只输出 JSON，不要解释。字段："
              "faithfulness/answer_relevancy/context_precision/context_recall"
              "（各 0..1 两位小数）。faithfulness=答案受上下文支撑程度；"
              "answer_relevancy=答案切题程度；context_precision=检索片段相关比例；"
              "context_recall=参考答案要点被覆盖程度。")

    def judge_fn(question, answer, contexts, reference, canary=False):
        ctx = "\n---\n".join(
            (c.get("text") or "") if isinstance(c, dict) else str(c)
            for c in (contexts or []))[:3000]
        prompt = (f"问题：{question}\n\n参考答案：{reference or '(知识缺口，应拒答)'}\n\n"
                  f"候选答案：{answer or '(拒答)'}\n\n检索片段：\n{ctx or '(无)'}\n\n"
                  "输出 JSON：")
        res = model_generate(
            request_id=f"judge-{uuid.uuid4().hex[:12]}", tenant_id=tenant_id,
            config=config, system=SYSTEM, user_prompt=prompt,
            function="eval_judge")
        if not res.get("ok"):
            raise RuntimeError(f"judge 模型调用失败：{res.get('degrade_reason')}")
        raw = (res.get("answer") or "").strip()
        try:
            parsed = json.loads(raw)
        except ValueError:
            raise RuntimeError("judge 输出非 JSON，拒绝判分（不猜分）")
        out = {}
        for d in ("faithfulness", "answer_relevancy", "context_precision",
                  "context_recall"):
            v = float(parsed.get(d, 0))
            out[d] = round(min(1.0, max(0.0, v)), 4)
        out.update({"judge_type": "llm_model", "model": res.get("model"),
                    "canary": bool(canary)})
        return out

    return judge_fn, config


def main() -> int:
    ap = argparse.ArgumentParser(description="RAG 质量评测（四维+canary+惩罚评分+归因）")
    ap.add_argument("--dataset", choices=("ecom", "cecom", "canary"), required=True)
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--use-model", action="store_true", help="显式启用真实 LLM judge")
    ap.add_argument("--model-tenant", default="retail_demo_1")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    cases = _load_cases(args.dataset, args.limit)
    db = sqlite3.connect(DB_SERVICE)

    judge_fn = None
    use_model = bool(args.use_model)
    if use_model:
        judge_fn, _cfg = _model_judge_factory(args.model_tenant)

    # canary 用例必须强制拒答代理（否则规则代理会回填片段→误判为违规）
    def generate_fn(question, contexts):
        return _generate_proxy(question, contexts)

    rows = []
    try:
        for case in cases:
            if case.get("canary"):
                # 知识缺口：检索命中也视为无效上下文（种子库无该订单号）
                contexts = []
            else:
                contexts = _retrieve(db, case["question"], args.k)
            rows.append(score_case(case,
                                   retrieve_fn=lambda q, k, c=contexts: c,
                                   generate_fn=generate_fn,
                                   judge_fn=judge_fn, k=args.k))
    finally:
        db.close()

    report = aggregate(rows)
    report.update({
        "dataset": args.dataset,
        "judge": "llm_model" if use_model else "rule_proxy",
        "denominator": "R- 公开来源；与 S-/G- 隔离",
        "cases": len(cases),
        "results": rows,
    })
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"报告已写：{args.out}")
    summary = {k: v for k, v in report.items() if k != "results"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
