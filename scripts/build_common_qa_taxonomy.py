#!/usr/bin/env python3
"""客服高频共性问答类型抽取（全量逐条版，可复算，不刷分）。

口径变更（2026-12-02）
----------------------
旧版对 Bitext / ChineseEcomQA / ECom-Bench 用「聚合标签计数」，没有逐条读文本，
导致 general_chat 高达 81%（淘宝对话）/70%（MixECom）。本版改为：
- 所有训练/评测集逐条读取、逐条归类，每条样本都落明细 JSONL；
- 有显式标签的来源（Bitext intent / CECOM task / UCI kind）双记：
  label_category（显式映射）+ text_category（classify_text 逐条文本归类）；
- general_chat 明细全量保留，便于复核类型缺口是否被补齐；
- 每条记录带 source/case_id/question/category/sha256，防篡改可复核。

数据源全部为仓库内已有公开/仿真数据，无网络请求。

输出
----
- reports/common_qa_taxonomy.json          汇总（各来源逐条计数 + 类型表 + 覆盖）
- reports/common_qa_taxonomy_rows.jsonl    逐条明细（每条样本一行）
- docs/data/客服高频共性问答类型表-v0.1.md
- exports/common_qa_taxonomy.csv
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.tools.taxonomy import (  # noqa: E402
    BITEXT_INTENT_TO_CATEGORY,
    CECOM_TASK_TO_CATEGORY,
    CATEGORIES,
    ECOMB_ACTION_TO_CATEGORY,
    UCIR_KIND_TO_CATEGORY,
    classify_text,
)

SOURCES = {
    "bitext": ROOT / "data/public_sources/bitext_openset/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv",
    "chinese_ecomqa": ROOT / "data/datasets/raw/chinese_ecomqa_1800.jsonl",
    "taobao_dialog": ROOT / "data/datasets/ecom_qa_clean.json",
    "ecom_cs_sample": ROOT / "data/datasets/raw/ecom_cs_sample.jsonl",
    "uci_retail": ROOT / "data/external_sim/r_uciretail_service_200.json",
    "compliance_splits": ROOT / "data/external_sim/r_compliance_splits_v2.json",
    "compliance_ret72": ROOT / "data/external_sim/r_return_compliance_72.json",
    "edge_ai": ROOT / "data/eval/ai_edge_cases.json",
    "edge_template": ROOT / "data/eval/raw/ai_edge_cases_rule_template_raw.json",
    "mixecom": ROOT / "data/public_sources/mixecom_ccby4",
    "chinese_100": ROOT / "reports/chinese_qa_table_100_fixed_tristate.json",
    "ecom_bench": ROOT / "data/public_sources/ecom_bench_apache2/envs_story_tasks.py",
    "multiturn": ROOT / "data/eval/multiturn_cases.json",
    "current_pack": ROOT / "apps/service/packs/retail_aftersales.json",
}

OUT_JSON = ROOT / "reports/common_qa_taxonomy.json"
OUT_ROWS = ROOT / "reports/common_qa_taxonomy_rows.jsonl"
OUT_MD = ROOT / "docs/data/客服高频共性问答类型表-v0.1.md"
OUT_CSV = ROOT / "exports/common_qa_taxonomy.csv"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ast_str(node) -> str:
    return str(node.value) if isinstance(node, ast.Constant) else ast.unparse(node)


def row(source, case_id, question, category, label_category=None, note=None):
    """统一逐条记录；question 与分类结果都留痕，可复核。"""
    q = str(question or "")
    return {
        "source": source,
        "case_id": str(case_id),
        "question": q[:300],
        "question_sha256": hashlib.sha256(q.encode("utf-8")).hexdigest(),
        "category": category,
        "label_category": label_category,
        "note": note,
    }


def iter_bitext():
    with open(SOURCES["bitext"], encoding="utf-8-sig") as f:
        for i, r in enumerate(csv.DictReader(f)):
            lc = BITEXT_INTENT_TO_CATEGORY.get(r["intent"].strip(), "general_chat")
            yield row("bitext", f"bt-{i:05d}", r["instruction"],
                      classify_text(r["instruction"]), lc, r["intent"].strip())


def iter_chinese_ecomqa():
    for i, line in enumerate(open(SOURCES["chinese_ecomqa"], encoding="utf-8")):
        if not line.strip():
            continue
        d = json.loads(line)
        q = d["prompt"].split("***query***：")[-1].split("***答案***")[0]
        lc = CECOM_TASK_TO_CATEGORY.get(d.get("task"), "product_knowledge")
        yield row("chinese_ecomqa", f"ce-{i:05d}", q, classify_text(q), lc, d.get("task"))


def iter_taobao():
    for r in json.loads(SOURCES["taobao_dialog"].read_text(encoding="utf-8")):
        yield row("taobao_dialog", f"tb-{r['source_line']:05d}", r["user"],
                  classify_text(r["user"]))


def iter_ecom_cs():
    for i, line in enumerate(open(SOURCES["ecom_cs_sample"], encoding="utf-8")):
        if not line.strip():
            continue
        d = json.loads(line)
        u = next((m["content"] for m in d["messages"] if m["role"] == "user"), "")
        yield row("ecom_cs_sample", f"cs-{i:05d}", u, classify_text(u))


def iter_ucir():
    d = json.loads(SOURCES["uci_retail"].read_text(encoding="utf-8"))
    for c in d["cases"]:
        lc = UCIR_KIND_TO_CATEGORY.get(c["kind"])
        yield row("uci_retail", c.get("case_id", c["question"]), c["question"],
                  classify_text(c["question"]), lc, c["kind"])


def iter_compliance_splits():
    d = json.loads(SOURCES["compliance_splits"].read_text(encoding="utf-8"))
    for split, cases in d["splits"].items():
        for c in cases:
            yield row("compliance_splits", c["case_id"], c["question"],
                      classify_text(c["question"]), None, f"split={split};kind={c.get('kind')}")


def iter_compliance_ret72():
    d = json.loads(SOURCES["compliance_ret72"].read_text(encoding="utf-8"))
    for c in d["cases"]:
        yield row("compliance_ret72", c["case_id"], c["question"],
                  classify_text(c["question"]), None, c.get("kind"))


def _iter_edge(source, path):
    d = json.loads(path.read_text(encoding="utf-8"))
    for c in d["cases"]:
        yield row(source, c["case_id"], c["text"], classify_text(c["text"]))


def iter_mixecom():
    for name in ("a", "d", "l"):
        p = SOURCES["mixecom"] / f"eval_eval_gt_{name}.json"
        for i, line in enumerate(open(p, encoding="utf-8")):
            if not line.strip():
                continue
            d = json.loads(line)
            q = d["first_query"]
            yield row("mixecom", d.get("task_id") or f"mx-{name}-{i:04d}", q,
                      classify_text(q), None, d.get("question_type"))


def iter_chinese_100():
    d = json.loads(SOURCES["chinese_100"].read_text(encoding="utf-8"))
    for c in d["results"]:
        yield row("chinese_100", c.get("case_id", c["question"][:20]), c["question"],
                  classify_text(c["question"]))


def iter_ecomb():
    tree = ast.parse(SOURCES["ecom_bench"].read_text(encoding="utf-8"))
    assign = [n for n in tree.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "ALL_TASKS" for t in n.targets)][0]
    for i, task in enumerate(assign.value.elts):
        kw = {k.arg: k.value for k in task.keywords}
        instr = ast_str(kw["instruction"])
        goal = instr.split("### 这是你的目标：")[-1].strip().replace("\n", " ")[:300]
        md = kw.get("metadata")
        if not isinstance(md, ast.Call):
            continue
        acts = {k.arg: k.value for k in md.keywords}.get("actions")
        if not isinstance(acts, ast.List):
            continue
        for a in acts.elts:
            if not isinstance(a, ast.Call):
                continue
            nm = next((k.value for k in a.keywords if k.arg == "name"), None)
            name = ast_str(nm) if nm is not None else (ast_str(a.args[0]) if a.args else None)
            lc = ECOMB_ACTION_TO_CATEGORY.get(name, "general_chat")
            yield row("ecom_bench", f"eb-{i:03d}-{name}", goal,
                      classify_text(goal), lc, name)


def iter_multiturn():
    d = json.loads(SOURCES["multiturn"].read_text(encoding="utf-8"))
    for c in d["cases"]:
        for i, t in enumerate(c.get("turns", [])):
            if t.get("role") == "user":
                yield row("multiturn", f"{c['case_id']}-{i}", t["text"],
                          classify_text(t["text"]), None, c.get("category"))


def iter_pack():
    d = json.loads(SOURCES["current_pack"].read_text(encoding="utf-8"))
    m = {"refund": "refund_return", "logistics": "logistics", "product": "product_knowledge"}
    for item in d["intents"]:
        for kw in item["keywords"]:
            yield row("current_pack", f"pack-{item['name']}-{kw}", kw,
                      classify_text(kw), m.get(item["name"]), item["name"])


def main() -> None:
    iterators = {
        "bitext": iter_bitext,
        "chinese_ecomqa": iter_chinese_ecomqa,
        "taobao_dialog": iter_taobao,
        "ecom_cs_sample": iter_ecom_cs,
        "uci_retail": iter_ucir,
        "compliance_splits": iter_compliance_splits,
        "compliance_ret72": iter_compliance_ret72,
        "edge_ai": lambda: _iter_edge("edge_ai", SOURCES["edge_ai"]),
        "edge_template": lambda: _iter_edge("edge_template", SOURCES["edge_template"]),
        "mixecom": iter_mixecom,
        "chinese_100": iter_chinese_100,
        "ecom_bench": iter_ecomb,
        "multiturn": iter_multiturn,
        "current_pack": iter_pack,
    }

    rows = []
    for name, fn in iterators.items():
        got = list(fn())
        rows.extend(got)
        print(f"  {name:<20} {len(got):>6} 条")

    # 逐条明细落盘
    with open(OUT_ROWS, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # 汇总
    per_source_text = defaultdict(Counter)
    per_source_label = defaultdict(Counter)
    for r in rows:
        per_source_text[r["source"]][r["category"]] += 1
        if r["label_category"]:
            per_source_label[r["source"]][r["label_category"]] += 1

    source_names = list(iterators)
    rows_out = []
    for cat, meta in CATEGORIES.items():
        src = {s: per_source_text[s].get(cat, 0) for s in source_names}
        rows_out.append({
            "category": cat,
            "zh": meta["zh"],
            "sources": src,
            "total_mentions": sum(src.values()),
            "covered_by_sources": sum(1 for v in src.values() if v > 0),
            "tools": meta["tools"],
            "note": meta["note"],
        })
    rows_out.sort(key=lambda r: (-r["total_mentions"], -r["covered_by_sources"], r["category"]))

    general = {s: per_source_text[s].get("general_chat", 0) for s in source_names}
    total = len(rows)
    gen_total = sum(general.values())
    # 有效未归类：既无显式 label_category、文本关键词又未命中，才是真缺口。
    # Bitext/CECOM/UCI/ECom-Bench 虽文本未命中，但有显式标签，不算缺口。
    effective_general = [r for r in rows
                         if r["category"] == "general_chat" and not r["label_category"]]
    effective_by_source = Counter(r["source"] for r in effective_general)

    sources_meta = {}
    for s, p in SOURCES.items():
        if p.is_file():
            sources_meta[s] = {"label": s, "sha256": sha256(p)}
        elif p.is_dir():
            h = hashlib.sha256()
            for fp in sorted(p.glob("*.json")):
                h.update(fp.read_bytes())
            sources_meta[s] = {"label": s + "/*.json", "sha256": h.hexdigest()}

    report = {
        "name": "客服高频共性问答类型抽取（全量逐条版）",
        "generated_at": "2026-12-02",
        "method": "逐条读取全部训练/评测样本并逐条 classify_text；有显式标签的来源另记 label_category",
        "total_rows": total,
        "sources": sources_meta,
        "source_counts": {s: sum(per_source_text[s].values()) for s in source_names},
        "categories": rows_out,
        "general_chat": {"sources": general, "total_mentions": gen_total,
                         "ratio": round(gen_total / total, 4) if total else 0,
                         "effective_unclassified": len(effective_general),
                         "effective_ratio": round(len(effective_general) / total, 4) if total else 0,
                         "effective_by_source": dict(effective_by_source),
                         "note": "general_chat 中多数（Bitext/CECOM/UCI/ECom-Bench）有显式标签可归类；"
                                 "effective_unclassified 才是既无标签也无关键词的真缺口"},
        "label_category_crosscheck": {
            s: {"counts": dict(per_source_label[s]),
                "text_counts": dict(per_source_text[s])}
            for s in source_names if per_source_label[s]
        },
        "coverage": {
            "defined_categories": len(CATEGORIES),
            "categories_with_evidence": sum(1 for r in rows_out if r["total_mentions"] > 0),
            "categories_with_zero_evidence": [r["category"] for r in rows_out
                                              if r["total_mentions"] == 0],
        },
        "boundary": [
            "逐条计数是训练/评测样本的出现次数，不等于线上真实流量占比。",
            "ecom_cs_sample 与 taobao_dialog 为同源对话的不同切片，跨源合计会重复计同一批用户语料，已分列不合并。",
            "label_category 为数据集自带标签映射；category 为统一关键词归类；两者并列供复核，不混算。",
            "general_chat 明细全量保留在 reports/common_qa_taxonomy_rows.jsonl，可逐条核查。",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["类型", "中文名"] + source_names
                   + ["逐条合计", "覆盖来源数", "工具白名单", "说明"])
        for r in rows_out:
            w.writerow([r["category"], r["zh"]] + [r["sources"][s] for s in source_names]
                       + [r["total_mentions"], r["covered_by_sources"],
                          "|".join(r["tools"]), r["note"]])

    lines = [
        "# 客服高频共性问答类型表（全量逐条版）v0.1",
        "",
        "生成：2026-12-02；脚本：`scripts/build_common_qa_taxonomy.py`；"
        "汇总：`reports/common_qa_taxonomy.json`；逐条明细：`reports/common_qa_taxonomy_rows.jsonl`。",
        "",
        "## 口径",
        "",
        f"- 逐条读取 **{total}** 条训练/评测样本，每条都落明细并带 sha256，可逐条复核。",
        "- 有显式标签的来源（Bitext intent / CECOM task / UCI kind）双记 label_category 与文本归类 category，不混算。",
        f"- `general_chat` 逐条合计 **{gen_total}**（{gen_total/total:.1%}），但其中多数（Bitext/中文电商/UCI/ECom-Bench）带显式标签可归类。",
        f"- **真正既无标签也无关键词命中的未归类只有 {len(effective_general)} 条（{len(effective_general)/total:.1%}）**，明细全量保留在 rows.jsonl 供逐条核查。",
        "- 跨源合计是训练样本出现次数，不是线上流量占比；同源切片分列不合并。",
        "",
        "## 类型表",
        "",
        "| 类型 | 中文名 | 逐条合计 | 覆盖来源数 | 工具白名单 |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for r in rows_out:
        lines.append(f"| `{r['category']}` | {r['zh']} | **{r['total_mentions']}** | "
                     f"{r['covered_by_sources']} | "
                     f"{', '.join('`'+t+'`' for t in r['tools'])} |")
    lines += [
        "",
        "## 各来源逐条条数与未归类",
        "",
        "| 来源 | 逐条数 | 文本未命中 general | 其中有效未归类（无标签） |",
        "| --- | ---: | ---: | ---: |",
    ]
    for s in source_names:
        n = report["source_counts"][s]
        g = general[s]
        eff = effective_by_source.get(s, 0)
        lines.append(f"| {s} | {n} | {g} | {eff} |" if n else f"| {s} | 0 | 0 | 0 |")
    lines += [
        "",
        "## 说明",
        "",
        "工具白名单中的工具均由 `base/tools/registry.py` 实现为本地沙库真实操作；外部 API 无凭据时不伪造执行。",
        "新增 5 类（退货资格合规/瑕疵少件/商品推荐/优惠议价/闲聊）来自全量逐条归类后 general_chat 的高频词频聚类，非主观添加。",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"\ntotal_rows={total} general_chat={gen_total} ({gen_total/total:.1%})")
    print("top categories:")
    for r in rows_out[:10]:
        print(f"  {r['category']:<22} {r['total_mentions']:>6}  sources={r['covered_by_sources']}")
    print(f"json={OUT_JSON.relative_to(ROOT)}")
    print(f"rows={OUT_ROWS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
