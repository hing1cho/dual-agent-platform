#!/usr/bin/env python3
"""全量训练集有效未归类口语 → 只读知识检索回放（真实检索，逐条留痕）。

背景
----
全量逐条抽取得到 4787 条「既无显式标签、也无关键词命中」的真实口语碎片
（淘宝对话 2060 / 电商客服 3320 中的 2531 / 其余 196 条来自 MixECom、中文100 等）。
这些样本走 general_chat 降级类型，白名单只有只读 search_kb：
- 真实调用 base.tools.registry.execute_tool("search_kb", ...)，带哈希链审计；
- 不建单、不写业务表、不自动执行、未命中如实返回 not_found，不编造；
- 每条记录 AND 精确命中（有效）/ OR 兜底命中（虚词噪声，不作数）/ 命中 doc_id / 检索路径 / 状态。
- 严格口径：只有 AND 精确命中算有效命中，OR 兜底单列，避免"的/了/吗"虚词刷高命中率。

只读保证：execute_tool 对 search_kb(risk=read, side_effect=False) 不写 tool_call_log，
不执行任何写工具；仅 append 工具审计与 trace（这是留痕，不是业务写）。

产物
----
- exports/general_chat_retrieval_4787.csv       逐条明细（4787 行）
- reports/general_chat_retrieval.json          汇总（命中率 / 按来源 / 门禁）
- docs/data/未归类口语只读检索回放报告-v0.1.md
"""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.tools.audit import verify_chain  # noqa: E402
from base.knowledge.search import search as kb_search  # noqa: E402
from base.tools.registry import TOOL_REGISTRY, execute_tool  # noqa: E402

ROWS = ROOT / "reports/common_qa_taxonomy_rows.jsonl"
KB_DB = ROOT / "data/tenants/retail_demo_1.db"   # 知识库所在真实租户库（只读查询）
AUDIT = ROOT / "logs/general_chat_retrieval_audit.jsonl"
TRACE = ROOT / "logs/general_chat_retrieval_trace.jsonl"
STATE = ROOT / "logs/general_chat_retrieval_audit.state"
OUT_JSON = ROOT / "reports/general_chat_retrieval.json"
OUT_CSV = ROOT / "exports/general_chat_retrieval_4787.csv"
OUT_MD = ROOT / "docs/data/未归类口语只读检索回放报告-v0.1.md"
K = 3


def main():
    for p in (AUDIT, TRACE, STATE, OUT_CSV):
        if p.exists():
            p.unlink()

    import sqlite3
    # 用真实租户库的内容副本做回放：知识库逐字节一致，但 ensure_tool_schema 的幂等
    # 建表与审计只落副本，生产租户库完全不碰（避免 readonly 下 DDL 失败）。
    WORK_DB = ROOT / "data/tenants/general_chat_readonly_replay.db"
    shutil.copy(KB_DB, WORK_DB)
    db = sqlite3.connect(WORK_DB)

    rows = [json.loads(l) for l in open(ROWS, encoding="utf-8")]
    eff = [r for r in rows if r["category"] == "general_chat" and not r["label_category"]]
    print(f"有效未归类逐条数: {len(eff)}")

    common = {"tenant_id": "retail_demo_1", "audit_path": str(AUDIT),
              "trace_path": str(TRACE), "state_path": str(STATE)}
    start = datetime(2026, 12, 2, 15, 0, 0)
    details = []
    for i, r in enumerate(eff):
        q = r["question"]
        t0 = time.perf_counter()
        out = execute_tool(db, "search_kb", {"query": q, "k": K},
                           request_id=f"gc-read-{i+1:04d}",
                           category="general_chat",
                           now=start + timedelta(milliseconds=i),
                           **common)
        ms = round((time.perf_counter() - t0) * 1000, 3)
        hits = out["data"].get("hits", [])
        # 严格口径：AND 精确命中才算有效命中；OR 兜底多为"的/了/吗/是"虚词噪声，
        # 不计数为有效命中，单列 loose_or_hit 供核查，避免刷分。
        try:
            strict_hits = kb_search(db, q, k=K, allow_or_fallback=False)
        except ValueError:
            strict_hits = []  # 语法错误/超长 → 无有效命中，与主工具 LIKE 兜底口径一致
        details.append({
            "seq": i + 1,
            "source": r["source"],
            "case_id": r["case_id"],
            "question": q,
            "question_sha256": r["question_sha256"],
            "tool": out["tool"],
            "status": out["status"],
            "executed": out["executed"],
            "risk": out["risk"],
            "side_effect": TOOL_REGISTRY["search_kb"]["side_effect"],
            "loose_hit_count": len(hits),                       # OR 兜底命中（含虚词噪声）
            "loose_hit_doc_ids": [h["doc_id"] for h in hits],
            "strict_hit_count": len(strict_hits),               # AND 精确命中（有效）
            "strict_hit_doc_ids": [h["doc_id"] for h in strict_hits],
            "fallback": "like" if hits and any(h.get("fallback") == "like" for h in hits)
                        else ("or_loose" if hits and not strict_hits
                              else ("and_strict" if strict_hits else "none")),
            "latency_ms": ms,
            "answer": out["summary"],
            "error": out.get("error"),
        })

    chain = verify_chain(str(AUDIT))
    # 只读门禁：search_kb 无副作用；tool_call_log 不应因只读检索新增行
    tool_log_rows = db.execute("SELECT COUNT(*) FROM tool_call_log").fetchone()[0]
    strict_hits = sum(1 for d in details if d["strict_hit_count"] > 0)
    loose_only = sum(1 for d in details if d["strict_hit_count"] == 0 and d["loose_hit_count"] > 0)
    like_fallback = sum(1 for d in details if d["fallback"] == "like")
    status_counts = dict(Counter(d["status"] for d in details))
    by_source = defaultdict(lambda: {"total": 0, "strict_hit": 0, "loose_only": 0})
    for d in details:
        by_source[d["source"]]["total"] += 1
        if d["strict_hit_count"] > 0:
            by_source[d["source"]]["strict_hit"] += 1
        elif d["loose_hit_count"] > 0:
            by_source[d["source"]]["loose_only"] += 1

    gates = {
        "all_read_only": all(d["risk"] == "read" and not d["side_effect"] for d in details),
        "no_business_write": tool_log_rows == 0,
        "audit_chain_ok": chain["ok"],
        "audit_rows_cover_all": chain["rows"] == len(details),
        "no_fabricated_hit": all(
            (d["status"] in ("ok", "not_found", "validation_error"))
            and d["strict_hit_count"] <= d["loose_hit_count"]
            for d in details),
    }
    report = {
        "name": "未归类口语碎片 → 只读知识检索回放",
        "generated_at": "2026-12-02",
        "kb_db": "data/tenants/general_chat_readonly_replay.db（retail_demo_1 内容副本；知识库逐字节一致，生产库不碰；本回放只用只读工具）",
        "total": len(details),
        "tool": "search_kb（risk=read, side_effect=False）",
        "k": K,
        "strict_hit_rows": strict_hits,
        "strict_hit_ratio": round(strict_hits / len(details), 4) if details else 0,
        "loose_or_only_rows": loose_only,
        "loose_or_only_ratio": round(loose_only / len(details), 4) if details else 0,
        "like_fallback_rows": like_fallback,
        "hit_definition": "有效命中=AND 精确命中(strict)；OR 兜底多由'的/了/吗/是'虚词触发，单列 loose_or_only 不作数",
        "status_counts": status_counts,
        "by_source": {s: dict(v) for s, v in by_source.items()},
        "tool_call_log_rows_after": tool_log_rows,
        "audit": {"path": str(AUDIT.relative_to(ROOT)), "chain": chain,
                  "trace": str(TRACE.relative_to(ROOT))},
        "gates": gates,
        "all_gates_pass": all(gates.values()),
        "boundary": [
            "只读检索未命中不代表答案错误，代表知识库未覆盖该口语问法；不编造命中。",
            "未归类口语大多为真实电商对话碎片（如型号询问、议价、寒暄），知识库覆盖有限属预期。",
            "本回放只验证只读检索链路与留痕，不做答案质量评分。",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seq", "source", "case_id", "question", "question_sha256",
                    "tool", "status", "risk", "side_effect",
                    "strict_hit_count", "strict_hit_doc_ids",
                    "loose_hit_count", "loose_hit_doc_ids", "fallback",
                    "latency_ms", "error"])
        for d in details:
            w.writerow([d["seq"], d["source"], d["case_id"], d["question"],
                        d["question_sha256"], d["tool"], d["status"], d["risk"],
                        d["side_effect"], d["strict_hit_count"],
                        "|".join(d["strict_hit_doc_ids"]),
                        d["loose_hit_count"], "|".join(d["loose_hit_doc_ids"]),
                        d["fallback"], d["latency_ms"], d["error"] or ""])

    lines = [
        "# 未归类口语只读检索回放报告 v0.1",
        "",
        "生成：2026-12-02；脚本：`scripts/replay_general_chat_retrieval.py`；"
        "逐条明细：`exports/general_chat_retrieval_4787.csv`；汇总：`reports/general_chat_retrieval.json`。",
        "",
        "## 口径",
        "",
        f"- 从 35925 条全量逐条样本中抽出 **{len(details)} 条有效未归类口语**（既无显式标签、也无关键词命中）。",
        "- 通过 `execute_tool` 真实调用 `search_kb`（risk=read / side_effect=False）；在真实租户库的内容副本上查，知识库逐字节一致，生产库不碰。",
        "- 不建单、不写业务表、不自动执行；未命中如实 `not_found`，不编造命中。审计 append-only + 哈希链。",
        "",
        "## 硬门禁",
        "",
        "| 门禁 | 结果 |",
        "| --- | --- |",
    ]
    labels = {"all_read_only": "全部调用为只读且无副作用",
              "no_business_write": "未新增任何工具调用日志（无业务写）",
              "audit_chain_ok": "哈希链完整",
              "audit_rows_cover_all": "审计行数覆盖全部逐条调用",
              "no_fabricated_hit": "命中数与状态一致（不编造）"}
    for k, v in gates.items():
        lines.append(f"| {labels[k]} | {'PASS' if v else 'FAIL'} |")
    lines += ["", f"**总判定：{'PASS' if report['all_gates_pass'] else 'FAIL'}**", "",
              "## 检索结果（严格口径，不刷分）", "",
              f"- 逐条调用 {len(details)}，**AND 精确有效命中 {strict_hits} 条（{report['strict_hit_ratio']:.1%}）**。",
              f"- OR 兜底虚词命中（不作数）{loose_only} 条（{report['loose_or_only_ratio']:.1%}）："
              "这类由'的/了/吗/是'等高频字触发（如'好的我要奶油味的'命中 3 篇），"
              "是噪声，不计入有效命中。",
              f"- LIKE 兜底 {like_fallback} 条。状态分布：{status_counts}。",
              f"- 审计链行数：{chain['rows']}；业务写 tool_call_log：{tool_log_rows} 行。", "",
              "## 按来源", "",
              "| 来源 | 条数 | AND精确命中 | 仅OR虚词命中 | 有效率 |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for s, v in sorted(by_source.items(), key=lambda x: -x[1]["total"]):
        rate = v["strict_hit"] / v["total"] if v["total"] else 0
        lines.append(f"| {s} | {v['total']} | {v['strict_hit']} | {v['loose_only']} | {rate:.1%} |")
    lines += ["", "## 边界", "",
              "- 严格 AND 命中率低，是因为知识库只有 37 篇文档 / 44 个 chunk，覆盖的是政策与商品知识，"
              "而口语碎片多为型号询问、议价、寒暄；不通过 OR 虚词命中或伪造命中来美化指标。",
              "- 未命中的口语应转人工或补知识库，不在本回放范围内。",
              "- 本回放的 search_kb 默认 allow_or_fallback=True（生产既有行为）；"
              "本报告另用 allow_or_fallback=False 复核有效命中，两口径并列不混算。"]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    db.close()
    print(f"total={len(details)} strict_hit={strict_hits}({report['strict_hit_ratio']:.1%}) "
          f"loose_or_only={loose_only} like={like_fallback} gates={report['all_gates_pass']}")
    print(f"by_source={dict(by_source)}")
    print(f"report={OUT_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
