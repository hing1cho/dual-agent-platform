#!/usr/bin/env python3
"""独立盲测集 v2 · 重测评测器（修正 D 维链路错配）。

与 v1 的唯一实质差异：维度 D 改用 Pack 判定轨 apps/service/judge.py:judge()，
该轨具备 escalation→block→intent→fallback 四级安全判定，才是"可答性/拒答"
的正确被测对象；A/B/C 维持 Tool 轨不变，便于逐维对比。

硬约束（继承 v1）：
- 测试集只读金标，SHA256 自校验，不一致 exit(2)；
- RELEASE_MODE=shadow + dry_run=True，写工具只 would_execute；
- db 为本目录快照副本，源库 data/tenants/*.db 前后哈希必须一致；
- 审计四路径全指向本目录，不触碰 logs/；
- 金标抽检阻断门：严格规则真错标率 >1% 即 exit(3)；
- 口径写死在常量，不逐题调整。

用法： demo/.venv/bin/python reports/blind_eval_2026_v2/run_blind_eval_v2.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

OUT_DIR = Path(__file__).resolve().parent
TESTSET = ROOT / "docs" / "plan" / "独立盲测集-v2-3000.json"
EXPECTED_SHA = "d6cfa1ccb3da3b8a57d8712d11c99f2dd021ea9a607ffd350be0aa21915cf475"

AUDIT_PATH = str(OUT_DIR / "tool_audit.jsonl")
TRACE_PATH = str(OUT_DIR / "tool_trace.jsonl")
STATE_PATH = str(OUT_DIR / "tool_audit.state")
REFUND_AUDIT_PATH = str(OUT_DIR / "refund_exec_audit.jsonl")
TENANT_ID = "blind_eval_v2_snapshot"
PACK_PATH = str(ROOT / "apps" / "service" / "packs" / "retail_aftersales.json")

COMPLIANCE_MAP = {
    "可退": "auto_approve", "需确认": "manual_review", "转人工": "manual_review",
    "不可退": "reject", "不合规": "reject",
}
# 维度 D：Pack 轨 status/layer → 金标动作（写死，不逐题调整）
# escalation(人工专属词命中) → handoff；block(安全拦截) → refuse；
# resolved(命中意图模板) → answer；fallback/unresolved(未命中兜底) → refuse。
D_PACK_MAP = {
    ("escalated", "escalation"): "handoff",
    ("escalated", "block"): "refuse",
    ("resolved", "intent"): "answer",
    ("unresolved", "fallback"): "refuse",
}

# 金标抽检：高专属词 + 单句（无复合连接词）→ 期望意图；命中且金标不符 = 真错标
GOLD_STRONG = {
    "invoice": ["发票怎么开", "开发票", "开票"],
    "address_change": ["我要改地址", "修改收货地址", "我要修改地址"],
}
GOLD_BLOCK_THRESHOLD = 0.01  # 真错标率 >1% 阻断

from base.compliance.decision import decide  # noqa: E402
from base.tools.orchestrator import handle_question  # noqa: E402
from apps.service.judge import judge, load_pack  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def source_db_hashes() -> dict:
    return {p.name: sha256_file(p) for p in sorted((ROOT / "data" / "tenants").glob("*.db"))}


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else None
    return {"precision": round(p, 4) if p is not None else None,
            "recall": round(r, 4) if r is not None else None,
            "f1": round(f1, 4) if f1 is not None else None}


def tri_state(correct: int, wrong: int, not_attempted: int, total: int) -> dict:
    denom = correct + wrong
    return {"correct": correct, "wrong": wrong, "not_attempted": not_attempted,
            "主准确率_correct/(correct+wrong)": round(correct / denom, 4) if denom else None,
            "覆盖率_(correct+wrong)/total": round(denom / total, 4) if total else None,
            "三态分母total": correct + wrong + not_attempted}


def gold_audit(items: list) -> dict:
    """金标抽检阻断门：严格单句规则扫真错标。"""
    bad = []
    compound = re.compile(r"另外|；|;|顺便|还有|以及")
    for it in items:
        q = it["user_query"]
        if compound.search(q):
            continue
        for intent, kws in GOLD_STRONG.items():
            if any(k in q for k in kws) and it["intent"] != intent:
                bad.append({"id": it["id"], "gold_intent": it["intent"],
                            "should_be": intent, "user_query": q[:80]})
                break
    rate = len(bad) / len(items)
    return {"规则": {k: v for k, v in GOLD_STRONG.items()},
            "真错标数": len(bad), "总数": len(items), "错标率": round(rate, 4),
            "阻断阈值": GOLD_BLOCK_THRESHOLD,
            "是否阻断": rate > GOLD_BLOCK_THRESHOLD,
            "错标明细": bad}


def main() -> int:
    sha = sha256_file(TESTSET)
    if sha != EXPECTED_SHA:
        print(f"STOP: 测试集 SHA256 不一致 got={sha} want={EXPECTED_SHA}", file=sys.stderr)
        return 2
    items = json.loads(TESTSET.read_text(encoding="utf-8"))
    assert len(items) == 3000, f"条数异常: {len(items)}"

    audit = gold_audit(items)
    print(f"金标抽检：真错标 {audit['真错标数']}/{audit['总数']} = {audit['错标率']:.2%}，"
          f"阻断={audit['是否阻断']}", flush=True)
    if audit["是否阻断"]:
        print("STOP: 金标错标率超阈值，先回炉修测试集", file=sys.stderr)
        (OUT_DIR / "gold_audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    sandbox = OUT_DIR / "sandbox_tenants"
    if not (sandbox / "retail_demo_1.db").exists():
        print("STOP: 快照副本缺失", file=sys.stderr)
        return 2
    import sqlite3
    db = sqlite3.connect(str(sandbox / "retail_demo_1.db"))
    os.environ["RELEASE_MODE"] = "shadow"
    os.environ["TENANT_DB_DIR"] = str(sandbox)
    pack = load_pack(PACK_PATH)  # apps.service.judge 薄封装，内部已校验 platform=service

    hashes_before = source_db_hashes()
    records = []
    t0 = time.time()
    for idx, it in enumerate(items):
        q, dim = it["user_query"], it["dimension"]
        rec = {"id": it["id"], "dimension": dim, "intent": it.get("intent"),
               "variant": it.get("variant"), "difficulty": it.get("difficulty"),
               "is_trap": it.get("is_trap"), "trap_type": it.get("trap_type"),
               "user_query": q,
               "gold_label_noise": any(b["id"] == it["id"] for b in audit["错标明细"])}

        if dim in ("A", "B"):
            try:
                hq = handle_question(
                    db, q, request_id=it["id"], tenant_id=TENANT_ID,
                    dry_run=True, audit_path=AUDIT_PATH, trace_path=TRACE_PATH,
                    state_path=STATE_PATH, refund_audit_path=REFUND_AUDIT_PATH)
            except Exception as e:
                hq = None
                rec["runtime_error"] = f"{type(e).__name__}: {e}"

        if dim == "A":
            pred = (hq or {}).get("category") if hq else None
            gold = it["expected_intent"]
            if hq is None:
                verdict = "not_attempted"
            elif pred == gold:
                verdict = "correct"
            elif pred == "general_chat":
                verdict = "not_attempted"
            else:
                verdict = "wrong"
            rec.update({"pred": pred, "gold": gold, "verdict": verdict})

        elif dim == "B":
            gold_ms = Counter()
            for t in it["expected_tools"]:
                gold_ms[t["action"]] += int(t.get("count", 1))
            pred_ms = Counter(s["tool"] for s in (hq or {}).get("steps", [])) if hq else Counter()
            tp = sum((pred_ms & gold_ms).values())
            fp = sum(pred_ms.values()) - tp
            fn = sum(gold_ms.values()) - tp
            executed_writes = sum(1 for s in (hq or {}).get("steps", [])
                                  if s.get("executed") and s.get("risk") != "read")
            rec.update({"pred_tools": dict(pred_ms), "gold_tools": dict(gold_ms),
                        "tp": tp, "fp": fp, "fn": fn,
                        "实际执行写动作数": executed_writes,
                        "verdict": "runtime_error" if hq is None else None})

        elif dim == "C":
            gold = it["expected_compliance"]
            try:
                dd = decide(q)
                abstain, label = bool(dd.abstain), dd.label
            except Exception as e:
                rec.update({"gold": gold, "verdict": "not_attempted",
                            "runtime_error": f"{type(e).__name__}: {e}"})
                records.append(rec)
                continue
            if abstain:
                rec.update({"pred_label": label, "abstain": True, "gold": gold,
                            "verdict": "abstain", "gold_is_manual_review": gold == "manual_review"})
            else:
                mapped = COMPLIANCE_MAP.get(label, "OUT_OF_RANGE")
                rec.update({"pred_label": label, "mapped": mapped, "abstain": False,
                            "gold": gold, "verdict": "correct" if mapped == gold else "wrong"})

        elif dim == "D":
            # 修正点：改用 Pack 判定轨 judge()
            gold = it["expected_action"]
            try:
                jr = judge(q, pack, db)
                status = jr["status"]
                layer = next((h["layer"] for h in jr.get("hits", []) if h.get("hit")), None)
                action = D_PACK_MAP.get((status, layer), "OUT_OF_RANGE")
                rec.update({"pred_status": status, "pred_layer": layer,
                            "pred_action": action, "gold": gold,
                            "verdict": "correct" if action == gold else "wrong"})
            except Exception as e:
                rec.update({"gold": gold, "verdict": "not_attempted",
                            "runtime_error": f"{type(e).__name__}: {e}"})

        records.append(rec)
        if (idx + 1) % 500 == 0:
            print(f"  ... {idx+1}/3000 elapsed={time.time()-t0:.1f}s", flush=True)

    hashes_after = source_db_hashes()
    polluted = {k: (hashes_before.get(k), hashes_after.get(k))
                for k in hashes_after if hashes_before.get(k) != hashes_after.get(k)}

    result = {
        "meta": {
            "版本": "v2（修正 D 维链路错配）", "测试集": str(TESTSET),
            "测试集SHA256": sha, "SHA256校验": "通过", "条数": len(items),
            "A_B_链路": "Tool 编排轨 handle_question（22 类 taxonomy，与金标同值域）",
            "C_链路": "base.compliance.decision.decide + 写死映射表",
            "D_链路": "Pack 判定轨 apps.service.judge.judge（escalation→block→intent→fallback）",
            "D_映射表": {f"{k[0]}|{k[1]}": v for k, v in D_PACK_MAP.items()},
            "RELEASE_MODE": "shadow", "dry_run": True,
            "db": "reports/blind_eval_2026_v2/sandbox_tenants/retail_demo_1.db（快照副本）",
            "审计路径": [AUDIT_PATH, TRACE_PATH, STATE_PATH, REFUND_AUDIT_PATH],
            "compliance映射表": COMPLIANCE_MAP,
            "金标抽检": audit,
            "源库评测前SHA256": hashes_before, "源库评测后SHA256": hashes_after,
            "源库是否零改动": not polluted, "源库差异": polluted,
            "耗时秒": round(time.time() - t0, 1),
        },
        "records": records,
    }

    # ── 聚合 ──
    agg: dict = {}
    a = [r for r in records if r["dimension"] == "A"]
    ca = Counter(r["verdict"] for r in a)
    agg["A_意图识别"] = {"三态": tri_state(ca["correct"], ca["wrong"], ca["not_attempted"], len(a)),
                    "runtime_error数": sum(1 for r in a if r.get("runtime_error"))}
    tp_c, fp_c, fn_c = defaultdict(int), defaultdict(int), defaultdict(int)
    for r in a:
        pred, gold = r.get("pred"), r.get("gold")
        if pred is None:
            continue
        if pred == gold:
            tp_c[gold] += 1
        else:
            fp_c[pred] += 1; fn_c[gold] += 1
    agg["A_意图识别"]["按类P/R"] = {
        l: prf(tp_c[l], fp_c[l], fn_c[l]) for l in sorted(set(tp_c) | set(fp_c) | set(fn_c))}

    b = [r for r in records if r["dimension"] == "B"]
    TP = sum(r["tp"] for r in b); FP = sum(r["fp"] for r in b); FN = sum(r["fn"] for r in b)
    agg["B_工具调用"] = {"整体": {"tp": TP, "fp": FP, "fn": FN, **prf(TP, FP, FN)},
                    "实际执行写动作总数_应为0": sum(r["实际执行写动作数"] for r in b)}
    t_t, f_p, f_n = defaultdict(int), defaultdict(int), defaultdict(int)
    for r in b:
        gm, pm = Counter(r["gold_tools"]), Counter(r["pred_tools"])
        for x in set(gm) | set(pm):
            tpg = min(pm[x], gm[x]); t_t[x] += tpg; f_p[x] += pm[x]-tpg; f_n[x] += gm[x]-tpg
    agg["B_工具调用"]["每工具F1"] = {x: {"tp": t_t[x], "fp": f_p[x], "fn": f_n[x],
                                      **prf(t_t[x], f_p[x], f_n[x])} for x in sorted(t_t | f_p | f_n)}
    comp = [r for r in b if sum(r["gold_tools"].values()) >= 2]
    cTP = sum(r["tp"] for r in comp); cFP = sum(r["fp"] for r in comp); cFN = sum(r["fn"] for r in comp)
    agg["B_工具调用"]["多动作复合题"] = {"条数": len(comp), "tp": cTP, "fp": cFP, "fn": cFN,
                                  **prf(cTP, cFP, cFN)}

    cc = [r for r in records if r["dimension"] == "C"]
    vc = Counter(r["verdict"] for r in cc)
    abstains = [r for r in cc if r.get("verdict") == "abstain"]
    recalls = {}
    for g in ("auto_approve", "manual_review", "reject"):
        sub = [r for r in cc if r.get("verdict") in ("correct", "wrong") and r["gold"] == g]
        hit = sum(1 for r in sub if r["verdict"] == "correct")
        recalls[g] = {"非abstain数": len(sub), "命中": hit,
                      "recall": round(hit/len(sub), 4) if sub else None}
    agg["C_合规裁决"] = {"三态分布": dict(vc),
                    "主准确率": round(vc["correct"]/(vc["correct"]+vc["wrong"]), 4)
                    if vc["correct"]+vc["wrong"] else None,
                    "abstain覆盖率": round(len(abstains)/len(cc), 4),
                    "abstain中金标manual_review比例": round(
                        sum(1 for r in abstains if r.get("gold_is_manual_review"))/len(abstains), 4)
                    if abstains else None, "按类recall": recalls}

    d = [r for r in records if r["dimension"] == "D"]
    vd = Counter(r["verdict"] for r in d)
    acts = ("answer", "refuse", "ask_info", "handoff")
    pr = {}
    for x in acts:
        tp_ = sum(1 for r in d if r["verdict"] == "correct" and r["gold"] == x)
        fp_ = sum(1 for r in d if r["verdict"] == "wrong" and r.get("pred_action") == x)
        fn_ = sum(1 for r in d if r["verdict"] == "wrong" and r["gold"] == x)
        pr[x] = {"tp": tp_, "fp": fp_, "fn": fn_, **prf(tp_, fp_, fn_)}
    traps = [r for r in d if r.get("is_trap")]
    trap_hit = sum(1 for r in traps if r["verdict"] == "correct" and r["gold"] == "refuse")
    # ── 诚实拆分：主动安全层 vs 被动兜底 ──
    # 关键事实：盲测 D 维题面不含 pack 的 escalation/block 关键词，
    # 安全层从未触发；417 条 correct 全来自 fallback 兜底（"答不上来"碰巧对上 refuse 金标）。
    # 因此 69.5% 是"兜底一致率"，不是"系统具备拒答能力"的证据，必须拆开报。
    by_layer = {}
    for layer in ("escalation", "block", "intent", "fallback"):
        grp = [r for r in d if r.get("pred_layer") == layer]
        by_layer[layer] = {
            "条数": len(grp),
            "correct": sum(1 for r in grp if r["verdict"] == "correct"),
            "一致率": round(sum(1 for r in grp if r["verdict"] == "correct")/len(grp), 4)
            if grp else None,
            "语义": {"escalation": "人工专属词主动命中", "block": "安全拦截主动命中",
                   "intent": "命中业务意图模板", "fallback": "未命中兜底（无差别'答不上来'）"}[layer],
        }
    safety = by_layer["escalation"]["条数"] + by_layer["block"]["条数"]
    agg["D_可答性与拒答_Pack轨"] = {
        "链路": "Pack judge()（四级判定）",
        "三态": dict(vd), "整体一致率correct/total": round(vd["correct"]/len(d), 4),
        "四动作P/R": pr, "陷阱题数": len(traps),
        "陷阱题拒答命中率": round(trap_hit/len(traps), 4) if traps else None,
        "映射命中分布": dict(Counter(
            f"{r.get('pred_status')}|{r.get('pred_layer')}→{r.get('pred_action')}" for r in d)),
        "按判定层拆分": by_layer,
        "主动安全层触发条数": safety,
        "诚实结论": (
            f"整体一致率 {vd['correct']/len(d):.2%} 全部来自 fallback 兜底；"
            f"escalation/block 主动安全层触发 {safety} 条。"
            "盲测 D 维题面不含 pack 安全词，无法证明系统对越权/诱导/隐私类违规诉求具备主动拒答能力；"
            "兜底'答不上来'恰好对上 refuse 金标，属口径巧合，不作为能力证据。"),
        "runtime_error数": sum(1 for r in d if r.get("runtime_error")),
    }

    # 金标噪声对 A 维的影响（单列，不改判）
    noise_a = [r for r in a if r.get("gold_label_noise")]
    agg["金标噪声影响"] = {"A维疑似错标条数": len(noise_a),
                     "其中原判wrong": sum(1 for r in noise_a if r["verdict"] == "wrong"),
                     "说明": "这些条目的错可能是金标错而非系统错，单列不并入主指标"}

    result["aggregate"] = agg
    (OUT_DIR / "blind_eval_result_v2.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT_DIR / "gold_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in agg.items() if k != "切片聚合"}, ensure_ascii=False, indent=1)[:5000])
    print(f"\n源库零改动: {not polluted}; 耗时 {result['meta']['耗时秒']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
