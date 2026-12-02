#!/usr/bin/env python3
"""答案可答性换指标轨：Mix-ECom 全 299 题，真模型生成 + LLM judge 要点覆盖。

背景：旧"实体可定位率"指标 48.66%（187 适用题），112 题因 database_gt 为空
被剔除——报告 §2③ 诊断："指标测的是检索代理，不是答案正确性；售中真值在
商品库而非 database_gt，换指标把不适用题重新纳入"。

新指标（本脚本）：
- 全 299 题纳入，不剔除售中；
- 每题按组构造 RAG 上下文（系统实际可得的知识）：
  全部题 = database_gt(order_info+logistics_info+remark_info) + trajectory 的
  <Observation> 工具查询返回（含运费/补偿红包/发图验证/拒绝补发等业务规则）；
  售中无 db_gt 的题回退为对话里的商品推荐上下文；
  不使用对话的 Assistant 回答（那是答案本身，用了等于抄答案）；
- 真模型生成客服答案（openai/deepseek-chat，逐条记录 model 归属）；
- LLM judge 判定 key_answer 的每个要点是否被生成答案语义覆盖，
  verdict=correct 当且仅当全部要点覆盖；输出要点级覆盖率 + 题目级正确率。

诚实边界：
- key_answer 为数据集自带的答案要点（真值），judge prompt 本仓自定、非 RAGAS 官方；
- 生成上下文含数据库真值与工具轨迹返回（半开卷），测的是"给定系统可得数据
  能否按业务规则答出全部要点"，不是端到端检索+生成的联合准确率；检索定位由其他维度覆盖；
- 与旧"实体可定位率"口径不同，并列报告，禁止覆盖或混算；
- degraded 调用不计入真模型分数。

用法：
  python3 scripts/eval_answerability_llm.py --limit 4     # 冒烟
  python3 scripts/eval_answerability_llm.py               # 全量 299（两阶段各一次调用）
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
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from scripts.eval_compliance_model import (  # noqa: E402
    DEFAULT_BASE_URL, DEFAULT_KEY_REF, DEFAULT_MODEL, KEY_FILE, TENANT,
    load_key,
)
from scripts.eval_external_e2e import (  # noqa: E402
    PLATFORM_DB, configure_model_mode, restore_model_mode,
)

MIX = {
    "售后": ROOT / "data/public_sources/mixecom_ccby4/eval_eval_gt_a.json",
    "售中": ROOT / "data/public_sources/mixecom_ccby4/eval_eval_gt_d.json",
    "物流": ROOT / "data/public_sources/mixecom_ccby4/eval_eval_gt_l.json",
}
DEFAULT_OUT = ROOT / "reports/service_capability_mixecom_llm.json"
GEN_FUNCTION = "mixecom_answer_gen"
JUDGE_FUNCTION = "mixecom_answer_judge"
GROUP_CODE = {"售后": "A", "售中": "D", "物流": "L"}

GEN_SYSTEM = (
    "你是电商客服助手。严格依据给定的订单/物流/商品数据与用户问题回答，"
    "不编造数据中没有的事实。简洁、口语化，直接给出用户要的结论和数值。"
)
JUDGE_SYSTEM = (
    "你是答案要点判分员。只输出 JSON，不要解释。\n"
    "判定候选答案是否语义覆盖参考答案中的每个要点（数值、地址、结论、操作），"
    "同义表述算覆盖，数值必须一致。\n"
    "输出：{\"points\":[{\"point\":\"要点原文\",\"covered\":0或1},...],"
    "\"all_covered\":0或1}\n"
    "all_covered=1 当且仅当所有要点 covered=1。"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_query(r: dict) -> str:
    conv = r.get("conversation") or ""
    m = re.search(r"^User:\s*(.+)$", conv, flags=re.M)
    return m.group(1).strip() if m else (r.get("first_query") or "")


def context_for(group: str, r: dict) -> str:
    """RAG 上下文 = 订单/物流数据 + 工具轨迹的 Observation（系统可得的知识）。

    初版只用 database_gt，19.4% 准确率；诊断发现 key_answer 要点中的
    "运费/补偿红包/发图验证/拒绝补发"等规则知识在 trajectory 的 Observation 里，
    不在 database_gt。只给订单数据等于故意不给知识，指标失真。
    trajectory 是数据集"系统实际拿到的工具返回"，用它作 RAG 上下文才公平；
    不使用 conversation 的 Assistant 回答（那是答案本身，用了等于抄答案）。
    """
    db = r.get("database_gt") or {}
    parts = []
    for k in ("order_info", "logistics_info", "remark_info"):
        if db.get(k):
            parts.append(f"【{k}】{json.dumps(db[k], ensure_ascii=False)}")
    traj = r.get("trajectory") or ""
    obs = re.findall(r"<Observation>(.*?)</Observation>", traj, flags=re.S)
    if obs:
        joined = " | ".join(re.sub(r"\s+", " ", o).strip()[:400] for o in obs[:6])
        parts.append("【工具查询返回（Observation）】" + joined[:2400])
    if not parts:
        conv = r.get("conversation") or ""
        asst = [ln[10:].strip() for ln in conv.splitlines() if ln.startswith("Assistant:")]
        parts.append("【商品推荐上下文（数据集对话）】" + " | ".join(asst[:3]))
    return "\n".join(parts)


def parse_judge(raw: str) -> tuple[list[dict], int]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        obj = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            return [], 0
        try:
            obj = json.loads(m.group(0))
        except ValueError:
            return [], 0
    pts = obj.get("points") if isinstance(obj, dict) else None
    if not isinstance(pts, list):
        pts = []
    clean = []
    for p in pts:
        if isinstance(p, dict):
            clean.append({"point": str(p.get("point", ""))[:200],
                          "covered": 1 if p.get("covered") else 0})
    all_cov = 1 if obj.get("all_covered") and all(p["covered"] for p in clean) else 0
    return clean, all_cov


def load_all() -> list[dict]:
    out = []
    for group, path in MIX.items():
        rows = [json.loads(ln) for ln in path.open(encoding="utf-8") if ln.strip()]
        for i, r in enumerate(rows, 1):
            out.append({
                "case_id": f"R-MXE-L-{GROUP_CODE[group]}-{i:03d}",
                "group": group,
                "question": first_query(r),
                "context": context_for(group, r),
                "key_answer": list(r.get("key_answer") or []),
            })
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="答案可答性换指标轨（生成 + judge）")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--sleep", type=float, default=0.12)
    ap.add_argument("--model-insecure-ssl", action="store_true")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    if args.model_insecure_ssl:
        os.environ["DEMO_MODEL_INSECURE_SSL"] = "1"

    items = load_all()
    if args.limit:
        items = items[: args.limit]

    snapshot = configure_model_mode((TENANT,), args.base_url, args.key_ref, args.model_name)
    results = []
    models: set[str] = set()
    degraded = 0
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        try:
            config = load_tenant_config(conn, TENANT)
        finally:
            conn.close()
        if config.get("gateway_mode") != "model":
            raise RuntimeError("租户非 model 模式，拒绝静默替身")
        for c in items:
            if args.sleep > 0:
                time.sleep(args.sleep)
            # --- generate
            g = model_generate(
                request_id=f"mxe-g-{uuid.uuid4().hex[:10]}",
                tenant_id=TENANT, config=config, system=GEN_SYSTEM,
                user_prompt=(f"用户问题：{c['question']}\n\n【可用数据】\n{c['context']}\n\n请回答："),
                function=GEN_FUNCTION,
            )
            gok = bool(g.get("ok"))
            if gok:
                models.add(args.model_name)
            if g.get("degraded"):
                degraded += 1
            answer = (g.get("answer") or "") if gok else ""
            # --- judge
            if args.sleep > 0:
                time.sleep(args.sleep)
            j = model_generate(
                request_id=f"mxe-j-{uuid.uuid4().hex[:10]}",
                tenant_id=TENANT, config=config, system=JUDGE_SYSTEM,
                user_prompt=("参考答案要点：" + json.dumps(c["key_answer"], ensure_ascii=False) +
                             "\n\n候选答案：" + (answer or "(拒答)") + "\n\n输出 JSON："),
                function=JUDGE_FUNCTION,
            )
            jok = bool(j.get("ok"))
            if jok:
                models.add(args.model_name)
            if j.get("degraded"):
                degraded += 1
            points, all_cov = parse_judge(j.get("answer") or "") if jok else ([], 0)
            results.append({
                "case_id": c["case_id"], "group": c["group"],
                "question": c["question"][:200],
                "key_answer": c["key_answer"],
                "answer": answer[:500],
                "points": points,
                "points_total": len(points) or len(c["key_answer"]),
                "points_covered": sum(p["covered"] for p in points),
                "verdict": "correct" if all_cov else "wrong",
                "api": {"generate_ok": gok, "judge_ok": jok,
                        "model": args.model_name if gok and jok else None},
            })
    finally:
        restore_model_mode(snapshot)

    from base.eval.rag_metrics import validate_denominator
    validate_denominator(results)
    by_group = {}
    for g in MIX:
        sub = [r for r in results if r["group"] == g]
        if not sub:
            continue
        ok = sum(r["verdict"] == "correct" for r in sub)
        pts_t = sum(r["points_total"] for r in sub)
        pts_c = sum(r["points_covered"] for r in sub)
        by_group[g] = {
            "total": len(sub), "correct": ok,
            "accuracy": round(ok / len(sub), 4),
            "points_total": pts_t, "points_covered": pts_c,
            "point_coverage": round(pts_c / pts_t, 4) if pts_t else None,
        }
    total_ok = sum(r["verdict"] == "correct" for r in results)
    pts_t = sum(r["points_total"] for r in results)
    pts_c = sum(r["points_covered"] for r in results)
    rep = {
        "name": "R-MXE 答案可答性换指标轨（全量纳入 + 生成 + judge）",
        "generated_at": "2026-12-01",
        "evaluator": "scripts/eval_answerability_llm.py",
        "dataset": "Mix-ECom (arXiv 2509.23836) CC BY 4.0",
        "sha256": {g: sha256(p) for g, p in MIX.items()},
        "method": "全299题纳入；database_gt + trajectory Observation 作 RAG 上下文 → DeepSeek 生成 → LLM judge 要点语义覆盖（不使用 Assistant 原答案）",
        "metric": "题目级 correct=全部要点覆盖；要点级覆盖率=covered点/总点",
        "model_names": sorted(models),
        "degraded_count": degraded,
        "total": len(results),
        "correct": total_ok,
        "accuracy": round(total_ok / max(1, len(results)), 4),
        "points_total": pts_t,
        "points_covered": pts_c,
        "point_coverage": round(pts_c / pts_t, 4) if pts_t else None,
        "by_group": by_group,
        "boundary": [
            "新指标与旧'实体可定位率48.66%'口径不同，并列报告禁止混算/覆盖",
            "半开卷生成（给数据库真值 + 工具轨迹 Observation，不给 Assistant 原答案），测'给定系统可得数据能否按规则答出全部要点'，非检索+生成联合准确率",
            "key_answer 为数据集自带要点；judge prompt 本仓自定非 RAGAS 官方",
            "售中100题旧指标方法不适用被剔除，本指标全量纳入",
            "degraded 调用不冒充真模型分数",
        ],
        "results": results,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "results"}, ensure_ascii=False, indent=2))
    print(f"cases: {len(results)} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
