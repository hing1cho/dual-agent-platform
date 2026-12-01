#!/usr/bin/env python3
"""A 侧客服能力矩阵评测：三个公开数据集各自一个能力维度（零网络、只读、纯函数）。

三个数据集 = 三个不同能力维度，口径隔离、分母独立、绝不混算：
- bitext  : Bitext Customer Support 27K —— 意图识别维度（26,872 条，27 意图）
            基线方法：关键词规则意图分类器（intent token 命中），对照标注算准确率。
- ecomb   : ECom-Bench (EMNLP 2025) —— 工具调用维度（53 任务 / 115 动作）
            基线方法：动作名词面归一化 + instruction 关键词触发，对照 gold 动作算精确/召回/F1。
- mixecom : Mix-ECom (arXiv 2509.23836) —— 中文客服答案维度（299 题：售后91/售中100/物流108）
            基线方法：key_answer 关键片段在 database_gt 中的可定位率（检索可答性代理）。

诚实边界（写进每份报告，不可删）：
- 全部为公开数据集派生的离线基线（rule_proxy），不调用任何模型、不联网、不写生产库。
- 分数是"基线可达上界/检索可答性"诊断，不等于真模型准确率，更不等于生产流量准确率。
- case_id 用 R- 前缀与 S-/G- 分母隔离；三个维度分母彼此独立，禁止合并平均。
- 原始数据文件 sha256 全程登记；本脚本不改原始文件。

用法：
  python scripts/eval_service_capability_matrix.py --dataset bitext
  python scripts/eval_service_capability_matrix.py --dataset ecomb
  python scripts/eval_service_capability_matrix.py --dataset mixecom
"""
import argparse
import ast
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from base.eval.rag_metrics import validate_denominator  # noqa: E402

BITEXT_CSV = "data/public_sources/bitext_openset/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
ECOMB_TASKS = "data/public_sources/ecom_bench_apache2/envs_story_tasks.py"
MIXECOM = {
    "售后": "data/public_sources/mixecom_ccby4/eval_eval_gt_a.json",
    "售中": "data/public_sources/mixecom_ccby4/eval_eval_gt_d.json",
    "物流": "data/public_sources/mixecom_ccby4/eval_eval_gt_l.json",
}

BOUNDARY = (
    "公开数据集派生的离线基线（rule_proxy）：零网络、不调用模型、不写生产库。"
    "分数为基线可达性/检索可答性诊断，非真模型准确率，非生产流量准确率。"
    "R- 分母隔离，三个维度分母彼此独立，禁止合并平均。"
)


def _sha(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def _tok(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


# ---------------------------------------------------------------- bitext
def eval_bitext() -> dict:
    """意图识别维度：intent token 关键词规则分类器，对照标注算准确率。"""
    path = os.path.join(ROOT, BITEXT_CSV)
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # 每个 intent 的可触发关键词 = 标签分词 + 人工同义词（固定、可复算）
    intent_kw = {}
    for r in rows:
        it = r["intent"]
        if it not in intent_kw:
            intent_kw[it] = set(re.split(r"[_-]", it))
    syn = {
        "cancel_order": {"cancel", "cancell", "cancelation", "cancelation"},
        "track_order": {"track", "where", "status", "delivery"},
        "get_refund": {"refund", "money", "back"},
        "check_refund_policy": {"refund", "policy", "return"},
        "contact_human_agent": {"human", "agent", "person", "representative"},
        "recover_password": {"password", "forgot", "reset"},
        "delivery_period": {"delivery", "when", "arrive", "long"},
        "get_invoice": {"invoice", "receipt"},
    }
    for k, v in syn.items():
        if k in intent_kw:
            intent_kw[k] |= v

    correct = 0
    per_intent = Counter()
    per_intent_n = Counter()
    cases = []
    for i, r in enumerate(rows, 1):
        qtok = _tok(r["instruction"])
        scores = {}
        for it, kws in intent_kw.items():
            hit = qtok & kws
            scores[it] = len(hit)
        best = max(scores.values()) if scores else 0
        # 并列或零命中时不猜（not_attempted），避免虚高
        winners = [it for it, s in scores.items() if s == best]
        pred = winners[0] if best > 0 and len(winners) == 1 else None
        gold = r["intent"]
        per_intent_n[gold] += 1
        if pred is None:
            verdict = "not_attempted"
        elif pred == gold:
            verdict = "correct"
            correct += 1
            per_intent[gold] += 1
        else:
            verdict = "wrong"
        cases.append({
            "case_id": f"R-BTX-{i:05d}",
            "intent_gold": gold,
            "intent_pred": pred,
            "verdict": verdict,
        })
    validate_denominator(cases)
    attempted = sum(1 for c in cases if c["verdict"] != "not_attempted")
    return {
        "dimension": "意图识别（intent recognition）",
        "dataset": "Bitext Customer Support 27K",
        "source": "https://github.com/bitext/customer-support-llm-chatbot-training-dataset",
        "license": "Bitext 自有条款（非标准开源，见 LICENSE.txt）",
        "sha256": _sha(path),
        "method": "intent token 关键词规则分类器；零命中/并列则 not_attempted（不猜）",
        "total": len(cases),
        "correct": correct,
        "not_attempted": sum(1 for c in cases if c["verdict"] == "not_attempted"),
        "accuracy_all": round(correct / len(cases), 4),
        "accuracy_on_attempted": round(correct / attempted, 4) if attempted else None,
        "intent_count": len(intent_kw),
        "per_intent": [
            {"intent": it, "n": per_intent_n[it], "correct": per_intent[it],
             "recall": round(per_intent[it] / per_intent_n[it], 4)}
            for it in sorted(per_intent_n)
        ],
        "boundary": BOUNDARY,
        "cases": cases,
    }


# ---------------------------------------------------------------- ecomb
def _ast_str(node) -> str:
    """从 AST 常量节点安全取字符串，不执行代码。"""
    if isinstance(node, ast.Constant):
        return str(node.value)
    return ast.unparse(node)


def eval_ecomb() -> dict:
    """工具调用维度：从 Task.metadata.actions 提取 gold 动作，词面规则预测动作集。"""
    path = os.path.join(ROOT, ECOMB_TASKS)
    tree = ast.parse(open(path, encoding="utf-8").read())
    assign = [n for n in tree.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "ALL_TASKS" for t in n.targets)][0]

    # 动作触发词（中文 instruction → 动作名），固定可复算
    trigger = {
        "manage_return": {"退货", "退回", "退款退货", "退掉"},
        "manage_exchange": {"换货", "换新", "调换"},
        "manage_invoice": {"发票", "开票"},
        "manage_urgent": {"加急", "催", "投诉", "举报", "核实", "赔偿"},
        "manage_order": {"取消订单", "订单状态", "查询订单", "下单", "改地址"},
        "schedule_service": {"安装", "预约", "维修", "上门", "服务"},
        "manage_ecard": {"充值", "礼品卡", "购物卡", "余额", "卡"},
        "register_cashback_by_review": {"返现", "评价", "晒图", "验证"},
    }
    all_actions = set(trigger)

    cases = []
    tp = fp = fn = 0
    for i, task in enumerate(assign.value.elts, 1):
        kw = {k.arg: k.value for k in task.keywords}
        instr = _ast_str(kw["instruction"])
        md = kw.get("metadata")
        # 多重集（Counter）：同任务内同一动作可能调用多次（如取消两个订单）。
        # 多步工具调用里"调用几次"是关键语义，禁止用 set 去重丢掉重复动作。
        gold = Counter()
        if isinstance(md, ast.Call):
            mkw = {k.arg: k.value for k in md.keywords}
            acts = mkw.get("actions")
            if isinstance(acts, ast.List):
                for a in acts.elts:
                    if isinstance(a, ast.Call):
                        # Action(name='manage_return', arguments={...}) —— name 为关键字
                        name_node = next((k.value for k in a.keywords if k.arg == "name"), None)
                        nm = _ast_str(name_node) if name_node is not None else (
                            _ast_str(a.args[0]) if a.args else None)
                        if nm in all_actions:
                            gold[nm] += 1
        # 预测端按触发词命中给出动作类型（每类型至多一次）——
        # 基线天然无法预测重复调用，重复部分会如实落入 FN，作为能力缺口暴露。
        pred = Counter({a: 1 for a, words in trigger.items()
                        if any(w in instr for w in words)})
        hit = gold & pred  # Counter 交集按较小重数计
        tp += sum(hit.values())
        fp += sum((pred - gold).values())
        fn += sum((gold - pred).values())
        cases.append({
            "case_id": f"R-ECB-{i:03d}",
            "instruction_len": len(instr),
            "actions_gold": dict(sorted(gold.items())),
            "actions_pred": dict(sorted(pred.items())),
            "hit": dict(sorted(hit.items())),
            "gold_repeat_extra": sum(v - 1 for v in gold.values() if v > 1),
        })
    validate_denominator(cases)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "dimension": "工具调用（tool-use / multi-step task）",
        "dataset": "ECom-Bench (EMNLP 2025 Industry)",
        "source": "https://github.com/XiaoduoAILab/ECom-Bench",
        "license": "Apache-2.0（见 LICENSE）",
        "sha256": _sha(path),
        "method": "动作名固定触发词表从 instruction 预测工具动作多重集，对照 gold 多重集算 P/R/F1；AST 只读解析不执行源码",
        "total": len(cases),
        "gold_actions_total": sum(sum(c["actions_gold"].values()) for c in cases),
        "pred_actions_total": sum(sum(c["actions_pred"].values()) for c in cases),
        "gold_repeat_extra": sum(c["gold_repeat_extra"] for c in cases),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "note": "任务级多步工具调用评测；动作口径为平台 API（jd/shop_id/order_id），与 RAG 问答判据不同，禁止混算。多重集口径保留重复调用；基线每类动作至多预测一次，重复调用落入 FN，是已量化的能力缺口。",
        "boundary": BOUNDARY,
        "cases": cases,
    }


# ---------------------------------------------------------------- mixecom
def _flat(obj) -> str:
    """把嵌套 dict/list 展平为可检索文本，不丢数值与 id。"""
    parts = []

    def rec(x):
        if isinstance(x, dict):
            for v in x.values():
                rec(v)
        elif isinstance(x, list):
            for v in x:
                rec(v)
        elif x is not None:
            parts.append(str(x))

    rec(obj)
    return " ".join(parts)


def eval_mixecom() -> dict:
    """中文客服答案维度：key_answer 关键片段在 database_gt 的可定位率（检索可答性代理）。"""
    cases = []
    per_group = Counter()
    per_group_n = Counter()
    locatable = 0
    group_code = {"售后": "A", "售中": "D", "物流": "L"}
    for group, rel in MIXECOM.items():
        path = os.path.join(ROOT, rel)
        rows = [json.loads(ln) for ln in open(path, encoding="utf-8") if ln.strip()]
        for i, r in enumerate(rows, 1):
            db_text = _flat(r.get("database_gt") or {})
            db_tok = _tok(db_text)
            # 方法适用性：database_gt 必须有实质内容（空 remark_info 不算）。
            # 售中推荐题的真值在商品库而非 database_gt，本基线不适用，
            # 不能把"方法不适用"报成"能力 0%"。
            applicable = bool(db_text.strip())
            # key_answer 中的关键证据：数值（含小数）与英文/数字 id；中文取 2-4 字实词
            ka = " ".join(r.get("key_answer") or [])
            nums = re.findall(r"\d+(?:\.\d+)?", ka)
            ids = re.findall(r"[A-Za-z0-9_-]{6,}", ka)
            zh = re.findall(r"[\u4e00-\u9fff]{2,4}", ka)
            evidence = nums + ids + zh
            hits = []
            for e in evidence:
                et = _tok(e) | ({e} if re.search(r"[\u4e00-\u9fff]", e) else set())
                if any((t in db_tok) or (t in db_text) for t in et):
                    hits.append(e)
            covered = bool(hits) if applicable else None  # 不适用者为 None，非 False
            if applicable:
                per_group_n[group] += 1
                if covered:
                    locatable += 1
                    per_group[group] += 1
            cases.append({
                "case_id": f"R-MXE-{group_code[group]}-{i:03d}",
                "group": group,
                "question_type": r.get("question_type") or [],
                "key_answer": ka[:200],
                "database_gt_present": applicable,
                "method_applicable": applicable,
                "evidence": evidence[:12],
                "evidence_hits": hits[:12],
                "locatable": covered,
            })
    validate_denominator(cases)
    applicable_total = sum(per_group_n.values())
    inapplicable = len(cases) - applicable_total
    # 售中推荐题替代指标：key_answer 是否给出具体商品（含商品名/型号词），
    # 只作"答案具体性"描述，不与 database_gt 可定位率混算。
    sale_concrete = sum(1 for c in cases
                        if c["group"] == "售中" and len(c["key_answer"]) >= 12)
    sale_total = sum(1 for c in cases if c["group"] == "售中")
    return {
        "dimension": "中文客服答案可答性（Chinese after-sales answerability）",
        "dataset": "Mix-ECom (arXiv 2509.23836)",
        "source": "https://huggingface.co/datasets/zhourax977/Mix-ECom",
        "license": "CC BY 4.0",
        "sha256": {g: _sha(os.path.join(ROOT, p)) for g, p in MIXECOM.items()},
        "method": "key_answer 中数值/id/中文实词能否在 database_gt 定位（检索可答性代理）；非答案正确性判定",
        "total": len(cases),
        "method_applicable": applicable_total,
        "method_inapplicable": inapplicable,
        "inapplicable_reason": "售中推荐题 database_gt 仅含空 remark_info，真值在商品库检索而非 database_gt；方法不适用，已从可定位率分母剔除，不报 0% 能力",
        "locatable": locatable,
        "locatability": round(locatable / applicable_total, 4) if applicable_total else None,
        "per_group": [
            {"group": g, "n": per_group_n[g], "locatable": per_group[g],
             "rate": round(per_group[g] / per_group_n[g], 4) if per_group_n[g] else None,
             "status": "applicable" if per_group_n[g] else "inapplicable(excluded)"}
            for g in MIXECOM
        ],
        "sale_recommendation_concreteness": {
            "total": sale_total, "concrete_answer": sale_concrete,
            "rate": round(sale_concrete / sale_total, 4) if sale_total else None,
            "note": "售中替代描述指标：key_answer 长度≥12 视为给出具体推荐；非正确性判定，不与可定位率合并",
        },
        "note": "工具调用+域规则遵循口径；label 字段并非三态判定（售中/物流为 None），未冒充 correct/wrong",
        "boundary": BOUNDARY,
        "cases": cases,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="A 侧客服能力矩阵评测（三维度、口径隔离）")
    ap.add_argument("--dataset", choices=("bitext", "ecomb", "mixecom"), required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    fn = {"bitext": eval_bitext, "ecomb": eval_ecomb, "mixecom": eval_mixecom}[args.dataset]
    rep = fn()
    text = json.dumps(rep, ensure_ascii=False, indent=2)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"报告已写：{args.out}")
    # 控制台只打摘要，完整 cases 落文件
    brief = {k: v for k, v in rep.items() if k != "cases"}
    print(json.dumps(brief, ensure_ascii=False, indent=2))
    print(f"cases: {len(rep['cases'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
