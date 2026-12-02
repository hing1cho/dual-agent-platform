#!/usr/bin/env python3
"""中文问答 100 题全链路明细表：问/答/工具调用/RAG来源/判定。

从 R-ECOM200 随机抽 100 题（seed=42），每题：
1. 工具调用 = search_kb（FTS5 检索），记录检索 Query 与命中文档；
2. RAG 上下文 = top-k 命中文档（真实检索，不编造）；
3. DeepSeek 按 RAG 上下文生成中文答案；
4. LLM judge 判语义等价。

知识库 = ecom_qa_clean.json 2798 条真实中文客服问答（内存 FTS5）。
默认入库不分词（历史口径，可复现 21% 命中）；--index-tokenized 按生产
base/knowledge/store.py:109 分词入库，修复 unicode61 整段中文零命中问题。

输出：
- reports/chinese_qa_table_100.json（原始明细）
- /Users/zuxing-mac/WorkBuddy/2026-11-30-10-23-00/中文问答100题明细表.xlsx

用法：python3 scripts/export_chinese_qa_table.py [--limit 100] [--sleep 0.05]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sqlite3
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.gateway.gateway import load_tenant_config, model_generate  # noqa: E402
from base.knowledge.search import search  # noqa: E402
from base.knowledge.store import tokenize  # noqa: E402
from scripts.eval_compliance_model import (  # noqa: E402
    DEFAULT_BASE_URL, DEFAULT_KEY_REF, DEFAULT_MODEL, KEY_FILE, TENANT, load_key,
)
from scripts.eval_external_e2e import (  # noqa: E402
    PLATFORM_DB, configure_model_mode, restore_model_mode,
)

EVAL = ROOT / "data/eval/real_ecom_eval.json"
KB = ROOT / "data/datasets/ecom_qa_clean.json"
OUT_JSON = ROOT / "reports/chinese_qa_table_100.json"
OUT_XLSX = Path("/Users/zuxing-mac/WorkBuddy/2026-11-30-10-23-00/中文问答100题明细表.xlsx")
SEED = 42

GEN_SYSTEM = (
    "你是一名电商客服。根据提供的【知识库参考】用简洁中文回答用户问题。\n"
    "规则：优先使用知识库参考里的信息；若参考与问题直接相关就照实回答；"
    "若参考无关或没有，明确说'知识库未覆盖此问题'。不要编造。\n"
    "直接给答案正文，不要角色标签。"
)
JUDGE_SYSTEM = (
    "你是中文客服答案判分员。只输出 JSON：{\"ok\":0或1,\"reason\":\"一句话\"}。\n"
    "判定：候选答案与参考答案语义等价即 ok=1（措辞不同、同义词、语气词都算对）；"
    "关键信息错误、答非所问、编造信息、语义相反则 ok=0。"
)


def parse_judge(raw: str) -> tuple[int, str]:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        d = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            return 0, f"judge 非 JSON: {text[:80]}"
        d = json.loads(m.group(0))
    return int(bool(d.get("ok", 0))), str(d.get("reason", ""))[:200]


def build_memory_db(rows: list[dict]) -> sqlite3.Connection:
    """从中文客服问答在内存建 FTS5 索引，复用生产 search() SQL。"""
    mem = sqlite3.connect(":memory:")
    mem.execute("CREATE VIRTUAL TABLE knowledge_fts USING fts5(text, chunk_id UNINDEXED)")
    mem.execute("CREATE TABLE knowledge_chunks("
                "chunk_id TEXT PRIMARY KEY, doc_id TEXT, version INTEGER, seq INTEGER,"
                " text TEXT, injection_flag INTEGER, pii_flag INTEGER, metadata TEXT)")
    mem.execute("CREATE TABLE knowledge_docs("
                "id TEXT PRIMARY KEY, title TEXT, status TEXT, current_version INTEGER)")
    for i, r in enumerate(rows, 1):
        cid = str(i)
        doc_id = f"CNQA-{i:04d}"
        text = f"用户：{r['user']}\n客服：{r['assistant']}"
        mem.execute("INSERT INTO knowledge_docs(id,title,status,current_version)"
                    " VALUES(?,?,?,?)", (doc_id, f"中文客服对话 {i:04d}", "published", 1))
        mem.execute("INSERT INTO knowledge_fts(text, chunk_id) VALUES(?,?)", (text, cid))
        mem.execute("INSERT INTO knowledge_chunks(chunk_id,doc_id,version,seq,text,"
                    "injection_flag,pii_flag,metadata) VALUES(?,?,?,?,?,?,?,?)",
                    (cid, doc_id, 1, 1, text, 0, 0, "{}"))
    mem.commit()
    return mem


def retrieval_query(question: str) -> str:
    """从问题抽检索词：优先编号（订单号/商品号/纯数字），否则用 jieba 分词结果。

    tokenize() 返回的是已空格分隔的词串，直接传给 search()（它内部再分词并拼 MATCH）。
    """
    nums = re.findall(r"\d{6,}", question)
    if nums:
        return " ".join(nums[:3])
    # search() 内部会 tokenize，直接传原问题避免二次分词失真
    return question[:100]


def main() -> int:
    ap = argparse.ArgumentParser(description="中文问答100题明细表")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--sleep", type=float, default=0.05)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--model-name", default=DEFAULT_MODEL)
    ap.add_argument("--key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--key-file", default=str(KEY_FILE))
    ap.add_argument("--out-json", default=str(OUT_JSON))
    ap.add_argument("--out-xlsx", default=str(OUT_XLSX))
    ap.add_argument("--index-tokenized", action="store_true",
                    help="按生产 store.py 方式分词后入库 FTS5（修复 unicode61 整段中文问题）")
    args = ap.parse_args()

    load_key(Path(args.key_file), args.key_ref)
    cases = json.loads(EVAL.read_text(encoding="utf-8"))["cases"]
    rng = random.Random(SEED)
    sample = rng.sample(cases, min(args.limit, len(cases)))
    kb_rows = json.loads(KB.read_text(encoding="utf-8"))
    mem = build_memory_db(kb_rows)
    if args.index_tokenized:
        # 生产 base/knowledge/store.py:109 的入库方式：jieba 预分词后入 FTS5。
        # 不分词时 unicode61 把整段中文当一个 token，中文词零命中（仅数字串偶然命中）。
        mem.execute("DELETE FROM knowledge_fts")
        mem.executemany(
            "INSERT INTO knowledge_fts(text, chunk_id) VALUES(?,?)",
            [(tokenize(f"用户：{r['user']}\n客服：{r['assistant']}"), str(i))
             for i, r in enumerate(kb_rows, 1)],
        )
        mem.commit()

    snapshot = configure_model_mode(
        (TENANT,), args.base_url, args.key_ref, args.model_name)
    results = []
    degraded = 0
    try:
        conn = sqlite3.connect(str(PLATFORM_DB))
        try:
            cfg = load_tenant_config(conn, TENANT)
        finally:
            conn.close()
        if cfg.get("gateway_mode") != "model":
            raise RuntimeError("租户非 model 模式，拒绝静默替身")
        for i, c in enumerate(sample, 1):
            q = c["question"]
            rq = retrieval_query(q)
            hits = search(mem, rq, k=3) or []
            rag_refs = []
            for h in hits:
                rag_refs.append({
                    "doc_id": str(h.get("doc_id", "")),
                    "title": str(h.get("doc_title", "")),
                    "content": str(h.get("text", ""))[:300],
                    "score": h.get("score"),
                })
            rag_text = "\n".join(f"[{r['doc_id']}] {r['content']}" for r in rag_refs) or "（无命中）"

            if args.sleep:
                time.sleep(args.sleep)
            gen = model_generate(
                request_id=f"zhqa-tbl-{uuid.uuid4().hex[:10]}",
                tenant_id=TENANT, config=cfg, system=GEN_SYSTEM,
                user_prompt=f"用户问题：{q}\n\n【知识库参考】\n{rag_text}\n\n请回答：",
                function="chinese_qa_rag_gen",
            )
            if not gen.get("ok"):
                degraded += 1
                ans, jok, reason = f"DEGRADED {gen.get('degrade_reason')}", 0, "gen degraded"
            else:
                ans = (gen.get("answer") or "")[:600]
                if args.sleep:
                    time.sleep(args.sleep)
                jr = model_generate(
                    request_id=f"zhqa-tblj-{uuid.uuid4().hex[:10]}",
                    tenant_id=TENANT, config=cfg, system=JUDGE_SYSTEM,
                    user_prompt=(f"用户问题：{q}\n参考答案：{c['reference_answer']}\n"
                                 f"候选答案：{ans}\n请判定并输出 JSON。"),
                    function="chinese_qa_rag_judge",
                )
                if not jr.get("ok"):
                    degraded += 1
                    jok, reason = 0, "judge degraded"
                else:
                    jok, reason = parse_judge(jr.get("answer") or "")
            results.append({
                "case_id": c["case_id"], "question": q,
                "reference": c["reference_answer"],
                "tool_call": f"search_kb(query={rq}, k=3)",
                "retrieval_query": rq,
                "rag_hits": len(rag_refs),
                "rag_refs": rag_refs,
                "answer": ans, "ok": jok, "reason": reason,
            })
    finally:
        restore_model_mode(snapshot)
    mem.close()

    correct = sum(r["ok"] for r in results)
    with_hit = sum(1 for r in results if r["rag_hits"] > 0)
    rep = {
        "name": "中文问答100题全链路明细（RAG检索+生成+判定）",
        "seed": SEED, "total": len(results), "correct": correct,
        "accuracy": round(correct / len(results), 4) if results else 0,
        "rag_hit_cases": with_hit, "degraded_count": degraded,
        "kb_source": "ecom_qa_clean.json 2798 条真实中文客服问答（内存 FTS5）",
        "results": results,
    }
    Path(args.out_json).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    # 写 Excel
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    wb = Workbook(); ws = wb.active; ws.title = "中文问答100题明细"
    headers = ["序号", "案例ID", "问题", "参考答案", "模型回答", "判定", "判定理由",
               "工具调用", "检索Query", "RAG命中数", "RAG文档ID", "RAG文档标题", "RAG参考内容", "来源数据集"]
    ws.append(headers)
    for i, r in enumerate(results, 1):
        ws.append([
            i, r["case_id"], r["question"], r["reference"], r["answer"],
            "correct" if r["ok"] else "wrong", r["reason"],
            r["tool_call"], r["retrieval_query"], r["rag_hits"],
            " | ".join(x["doc_id"] for x in r["rag_refs"]),
            " | ".join(x["title"] for x in r["rag_refs"]),
            "\n".join(f"[{x['doc_id']}] {x['content']}" for x in r["rag_refs"]) or "（无命中）",
            "ModelScope E_commerce_Customer_Service（公开中文客服问答）",
        ])
    # 样式
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4472C4")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    widths = [6, 16, 38, 32, 42, 10, 34, 34, 24, 10, 20, 30, 60, 40]
    from openpyxl.utils import get_column_letter
    for col, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = w
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"
    Path(args.out_xlsx).parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out_xlsx)

    print(f"total={len(results)} correct={correct} accuracy={rep['accuracy']} "
          f"rag_hit={with_hit} degraded={degraded}")
    print(f"xlsx={args.out_xlsx}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
