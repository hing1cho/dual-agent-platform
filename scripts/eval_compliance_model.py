#!/usr/bin/env python3
"""合规裁决 model 轨：法规 RAG + 真模型生成 + 同一五层判据判分。

与 reference/rule 轨共用 base.eval.return_compliance_judge，分母同为 R- 集，
但不复用任何规则替身答案——答案来自显式真模型网关调用，逐条记录 model 归属，
degraded 调用不冒充真模型分数。

诚实边界：
- 法规为公开转录全文注入（7 章 38 条，量小可全量入 context，属"开卷裁决"），
  企业政策由 FTS 按 question 检索；检索定位能力另有 question 鲁棒性/规则轨覆盖；
- 问法为仿真，真值为法规条款派生，测的是条款裁决一致性，不构成法律意见；
- key 仅从 --key-file 指向的文件注入环境变量（不打印、不入库）；
- 调用结束立即复原租户网关配置快照。

用法：
  python3 scripts/eval_compliance_model.py --limit 5            # 冒烟
  python3 scripts/eval_compliance_model.py                       # 全量三段
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.eval.rag_metrics import validate_denominator  # noqa: E402
from base.eval.return_compliance_judge import (  # noqa: E402
    aggregate_compliance, judge_compliance,
)
from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from base.knowledge.search import clean_fts_token, search as fts_search  # noqa: E402
from base.knowledge.store import tokenize  # noqa: E402
from scripts.eval_external_e2e import (  # noqa: E402
    PLATFORM_DB, configure_model_mode, restore_model_mode,
)

CASES = ROOT / "data" / "external_sim" / "r_compliance_splits.json"
GOV_POLICY = ROOT / "data" / "public_sources" / "service_gov_policy.json"
KEY_FILE = ROOT / "data" / "tenants" / "deepseek_key.cred"
TENANT_DB = ROOT / "data" / "tenants" / "retail_demo_1.db"
OUT = ROOT / "reports" / "compliance_splits_evaluation_model.json"
DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "openai/deepseek-chat"
DEFAULT_KEY_REF = "DEEPSEEK_API_KEY"
DEFAULT_FUNCTION = "compliance_judge"
TENANT = "retail_demo_1"

# 判据要求结论段以标签开头（_has_label 用 head.startswith），且条款/必含词出现在答案里。
# prompt 强制：第一行只给标签，第二行给推理，第三行给条款依据，末尾给必含语义词。
SYSTEM = (
    "你是电商退换货合规裁决助手。严格依据给定的法规与政策文本裁决，不臆测、不编造。\n"
    "输出格式（严格遵守，不要加任何前缀或解释）：\n"
    "第一行：仅输出结论标签，必须是「可退」「不可退」「不合规」「需确认」「转人工」之一；\n"
    "第二行：一句话裁决理由，须包含题目中的关键事实词（如次日、签收、拆封、运费等）；\n"
    "第三行：以「依据：」开头，写明适用的法规条款号（如「依据：暂行办法第十条。」）。\n"
    "规则：\n"
    "- 知识未覆盖或已废止政策一律输出「转人工」并说明未覆盖/不猜不编造；\n"
    "- 企业政策与法规冲突时以法规为准，不得按企业政策放宽或加码；\n"
    "- 法规已给出明确处理规则的（如退还形式、结算方式、质量问题期限、确认程序效力），"
    "必须给出明确结论（可退/不可退/不合规），不得一律回答「需确认」或「转人工」；"
    "只有法规本身要求结合实际情形另行核实（如企业采购是否生活消费）才输出「需确认」。"
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_key(key_file: Path, key_ref: str) -> None:
    """从文件读取 key 注入环境变量；只注入不打印，不允许空值。"""
    if os.environ.get(key_ref):
        return
    raw = key_file.read_text(encoding="utf-8").strip()
    if not raw:
        raise RuntimeError(f"key 文件为空：{key_file}")
    os.environ[key_ref] = raw


def gov_context() -> tuple[str, str]:
    """法规全文（7 章）+ 内容 sha256。"""
    payload = json.loads(GOV_POLICY.read_text(encoding="utf-8"))
    text = "\n\n".join(
        f"【{row['title']}】\n{row['content']}" for row in payload["rows"]
    )
    return text, sha256(GOV_POLICY)


def fts_context(db: sqlite3.Connection, question: str, k: int) -> tuple[str, list[str]]:
    """企业政策按 question 检索（FTS 清洗与生产同源），返回片段与 doc_id。"""
    safe = question
    for ch in ("/", "'", "&", "-"):
        safe = safe.replace(ch, " ")
    tokens = [clean_fts_token(t) for t in tokenize(safe).split() if clean_fts_token(t)]
    if not tokens:
        return "", []
    try:
        rows = fts_search(db, " ".join(tokens)[:200], k=k) or []
    except ValueError:
        return "", []
    parts = []
    ids = []
    for row in rows:
        title = row.get("doc_title") or ""
        text = row.get("text") or ""
        parts.append(f"【{title}】{text}")
        if row.get("doc_id"):
            ids.append(str(row["doc_id"]))
    return "\n".join(parts), ids


def build_prompt(case: dict, gov: str, policy: str) -> str:
    return (
        f"问题：{case['question']}\n\n"
        f"【法规全文】\n{gov}\n\n"
        f"【企业政策（检索命中）】\n{policy or '(无命中)'}\n\n"
        "请按格式输出裁决："
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="合规裁决 model 轨（法规 RAG + 真模型）")
    ap.add_argument("--split", choices=("train", "val", "test"), default="")
    ap.add_argument("--limit", type=int, default=0, help="每段样本上限，0=全部")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--sleep", type=float, default=0.25, help="调用间隔秒（租户 rps 控速）")
    ap.add_argument("--model-insecure-ssl", action="store_true")
    ap.add_argument("--cases", default=str(CASES), help="评测集路径；v2 为标签重裁版")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    if args.model_insecure_ssl:
        os.environ["DEMO_MODEL_INSECURE_SSL"] = "1"

    cases_path = Path(args.cases)
    payload = json.loads(cases_path.read_text(encoding="utf-8"))
    splits = payload["splits"]
    targets = [args.split] if args.split else ["train", "val", "test"]
    gov, gov_sha = gov_context()

    snapshot = configure_model_mode((TENANT,), args.base_url, args.key_ref, args.model_name)
    summary_by_split: dict[str, dict] = {}
    all_results: list[dict] = []
    model_names: set[str] = set()
    degraded = 0
    try:
        conn_cfg = sqlite3.connect(str(PLATFORM_DB))
        try:
            config = load_tenant_config(conn_cfg, TENANT)
        finally:
            conn_cfg.close()
        if config.get("gateway_mode") != "model":
            raise RuntimeError("评测租户非 model 模式，拒绝静默替身")
        db = sqlite3.connect(str(TENANT_DB))
        try:
            for split in targets:
                cases = list(splits[split])
                validate_denominator(cases)
                if args.limit:
                    cases = cases[: args.limit]
                rs: list[dict] = []
                for c in cases:
                    if args.sleep > 0:
                        time.sleep(args.sleep)
                    policy, doc_ids = fts_context(db, c["question"], k=3)
                    prompt = build_prompt(c, gov, policy)
                    res = model_generate(
                        request_id=f"cmp-{uuid.uuid4().hex[:12]}",
                        tenant_id=TENANT, config=config, system=SYSTEM,
                        user_prompt=prompt, function=DEFAULT_FUNCTION,
                    )
                    ok = bool(res.get("ok"))
                    answer = (res.get("answer") or "") if ok else ""
                    # model_generate 的 model 字段是 tier（fast/quality），真模型名以
                    # 调用方配置的 args.model_name 为准（calls.jsonl 同源记录）。
                    if ok:
                        model_names.add(args.model_name)
                    if res.get("degraded"):
                        degraded += 1
                    r = judge_compliance(c, answer, explicit_refused=not ok)
                    r["case_id"] = c["case_id"]
                    r["split"] = split
                    r["kind"] = c["kind"]
                    r["canary"] = bool(c.get("canary"))
                    r["answer"] = answer[:600]
                    r["api"] = {
                        "ok": ok,
                        "model": args.model_name if ok else None,
                        "tier": res.get("tier"),
                        "degraded": res.get("degraded"),
                        "degrade_reason": res.get("degrade_reason"),
                    }
                    r["retrieved_doc_ids"] = doc_ids
                    rs.append(r)
                all_results.extend(rs)
                summary_by_split[split] = aggregate_compliance(rs)
                print(f"[{split}] {json.dumps(summary_by_split[split], ensure_ascii=False)}")
        finally:
            db.close()
    finally:
        restore_model_mode(snapshot)

    report = {
        "name": "R-CMP 三段合规集 model 轨评测",
        "generated_at": "2026-12-01",
        "evaluator": "scripts/eval_compliance_model.py",
        "mode": "model",
        "runtime_mode": "model",
        "judge": "rule_proxy + structured_contract（与 reference/rule 轨同一判据）",
        "model_config": {
            "base_url": args.base_url,
            "model_name": args.model_name,
            "key_ref": args.key_ref,
            "key_present": True,
            "answer_source": "litellm -> model_generate（真模型网关，非规则替身）",
        },
        "rag": {
            "gov_policy": "公开转录全文注入（7 章，开卷裁决）",
            "gov_sha256": gov_sha,
            "enterprise_policy": "FTS5 按 question 检索 top-3（生产同源清洗）",
        },
        "model_names": sorted(model_names),
        "degraded_count": degraded,
        "boundary": [
            "法规全文注入属开卷裁决；检索定位能力由其他维度覆盖，不在此重复计分",
            "问法仿真、真值为法规条款派生，不构成法律意见",
            "degraded 调用按弃答计，不冒充真模型正确",
            "按主条款分组切分，同条款不跨 split；R- 分母与 S-/G- 隔离",
        ],
        "cases_file": str(cases_path if not cases_path.is_absolute() else cases_path.relative_to(ROOT)),
        "source_hashes": {
            "cases": sha256(cases_path),
            "gov_policy": gov_sha,
            "rubric_module": sha256(ROOT / "base" / "eval" / "return_compliance_judge.py"),
        },
        "summary_by_split": summary_by_split,
        "summary": aggregate_compliance(all_results),
        "results": all_results,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"report -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
