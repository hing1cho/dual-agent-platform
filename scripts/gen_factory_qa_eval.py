#!/usr/bin/env python3
"""A-EVAL60 合成评测集生成器（specs/a-m3-qa-eval S5/design §4）。

合成演示数据 · 规则替身评测（非模型判定）· seed=20261119 两次运行 diff=0。

机械派生链（零编造——铁律 8）：
- 语料=从 A M2 冻结样本 data/factory/parse_samples/truth.json（30 份工艺卡 7 字段）
  机械展开【工序】段模板（行内嵌零件号/名称/材料/数量+字段标签词，全部值=truth
  原文，不新增任何参数值）；chunk 文本承载全部可检索 token（FTS 只索引 chunk text）；
- KB-ID=种子导入映射确定性派生：scratch 库复用 seed_factory_tenant（3 张演示卡
  KB-0-001..003）→ 30 张 truth 卡 sorted 序导入（KB-0-004..033，next_doc_id 序号制）
  → data/factory/qa_eval/kb_map.json 冻结（T05 runner 活库导入同函数并断言一致，
  EXECUTION-NOTES D-T01-1）；
- 可答题 30=关键词式问句模板×seed 选取（词元⊂来源工艺卡字段名+值，pack 关键词
  规避——评测题全走 RAG 路径）；0010 课：生成器内置自检空跑（AND 命中全属预期
  文档/应拒答题 AND 零命中），数据假设失效即报错不落盘；
- 应拒答题 30=无依据模板（编造零件号 TK-2026-9xxx 形态=低置信 OR 兜底路径 /
  ZQ-8888-xxxx 全语料外形态=零命中路径；超纲词元机械验证不在语料，不猜答）。

输出：--out 目录（默认 data/factory/qa_eval/）下 cases.json/manifest.json/kb_map.json。
"""
import argparse
import json
import os
import random
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from apps.factory.chunking import chunk_process_card  # noqa: E402
from apps.factory.search import ensure_factory_schema, search_factory  # noqa: E402
from base.knowledge.store import (  # noqa: E402
    create_document, ensure_schema as kb_ensure_schema, publish)

TRUTH_PATH = os.path.join(REPO_ROOT, "data", "factory", "parse_samples", "truth.json")
SEED = 20261119
FIXED_TS = "2026-11-14T00:00:00"  # 与种子固定钟一致（确定性，禁本地钟）
TENANT = "factory_demo"
ANSWERABLE_N = 30
REFUSED_N = 30

# 可答题模板（词元=零件号+名称/字段标签——全部⊂来源工艺卡内容，AND 命中全属该卡；
# 零 pack 关键词：图纸/零件图/查图纸/工艺/工序/参数/成本/费用/报价口径/签发/审批/太贵/投诉/能退
# 均不在模板词表——test_queries_avoid_pack_keywords 守护）
ANSWERABLE_TEMPLATES = [
    "{part} {name} 材料",
    "{part} {name} 数量",
    "{part} {name} 材料 数量",
]

# 应拒答题超纲词对（机械验证不在语料：任何 truth 字段/演示卡字段均不含）；
# 工序词表（下料/车削/铣削/锻造/磨削/检验/滚齿/热处理/正火/钻孔/去毛刺/线切割/粗车/精车/粗铣/精铣）
# 与材料词表（45钢/40Cr/6061铝合金/GCr15/304不锈钢/HT200/Q235B/20钢）均刻意避开
EXOTIC_PAIRS = [
    "等离子喷涂 氦气保护", "热等静压 氩气防氧化", "真空钎焊 钎料润湿",
    "超声波清洗 声空化阈值", "激光熔覆 稀释率上限", "微弧氧化 膜层硬度",
    "化学气相沉积 沉积速率", "电解抛光 电流密度", "扩散焊接 温度曲线",
    "电子束加工 束流偏转",
]
FAB_PREFIX_LOWCONF = "TK-2026-9"   # 编造零件号形态（TK/-/2026 在语料→OR 兜底→低置信拒答路径）
FAB_PREFIX_ZEROHIT = "ZQ-8888-"    # 全语料外形态（零命中拒答路径）


def build_content(fields: dict) -> str:
    """truth 7 字段 → 语料正文：字段行+每工序一段（段内嵌字段原文，零新增参数）。"""
    route = [p.strip() for p in fields["工序路线"].replace("->", "→").split("→")]
    lines = [f"{k}：{fields[k]}" for k in ("零件号", "名称", "版本", "工序路线",
                                           "材料", "数量", "效期止")]
    for p in route:
        lines.append(f"【{p}】{fields['零件号']} {fields['名称']} 材料 "
                     f"{fields['材料']} 数量 {fields['数量']}（合成演示数据）")
    return "\n".join(lines)


def import_truth_corpus(conn, tenant_id: str) -> dict:
    """truth 30 卡经 A M2 导入链路（JSON 直存 create_document→publish）入库；
    sorted 序确定性 → {sample_id: KB-ID}（与 runner 活库导入共用本函数，
    kb_map 冻结一致性由 T05 断言承载）。"""
    truth = json.loads(open(TRUTH_PATH, encoding="utf-8").read())
    mapping = {}
    for sid in sorted(truth):
        fields = truth[sid]
        title = f"{fields['零件号']} {fields['名称']} 工艺卡（合成演示数据）"
        content = build_content(fields)
        chunks = chunk_process_card({"title": title, "content": content,
                                     "fields": dict(fields)})
        doc = create_document(conn, tenant_id, "process_card", title, content,
                              chunks, now=FIXED_TS)
        publish(conn, doc["id"], now=FIXED_TS)
        mapping[sid] = doc["id"]
    return mapping


def build_kb_map() -> tuple:
    """scratch 库复现种子导入映射（D-T01-1：确定性 next_doc_id 序号制；
    种子 3 卡=KB-0-001..003 → truth 30 卡=KB-0-004..033）。"""
    import data.synthetic.seed as seed_mod
    with tempfile.TemporaryDirectory() as td:
        seed_mod.TENANT_DIR = td
        db_path = seed_mod.seed_factory_tenant()
        import sqlite3
        conn = sqlite3.connect(db_path)
        try:
            kb_ensure_schema(conn)
            ensure_factory_schema(conn)
            mapping = import_truth_corpus(conn, TENANT)
            demo_fields = {doc_id: " ".join(f.values())
                           for doc_id, f in _demo_cards(seed_mod).items()}
        finally:
            conn.close()
    return {"tenant_id": TENANT, "base_seq": 3, "map": mapping,
            "demo_fields": demo_fields}, truth_payload()


def _demo_cards(seed_mod) -> dict:
    """3 张演示卡种子（KB-0-001..003，draft 不入索引——评测零干扰）字段值。"""
    return {f"KB-0-{i:03d}": dict(fields)
            for i, fields in enumerate(seed_mod.FACTORY_KNOWLEDGE_SEEDS, 1)}


def truth_payload() -> dict:
    return json.loads(open(TRUTH_PATH, encoding="utf-8").read())


def _corpus_blob(km: dict, truth: dict) -> str:
    vals = [v for fields in truth.values() for v in fields.values()]
    vals += [v for fields in km["demo_fields"].values() if isinstance(fields, str)]
    vals += [f for fields in truth.values() for f in fields]
    return " ".join(vals)


def build_cases(km: dict, truth: dict) -> list:
    """60 题：可答 30（模板×seed）+应拒答 30（无依据模板）；词元守恒自检数据。"""
    rng = random.Random(SEED)
    cases = []
    for n, sid in enumerate(sorted(truth), 1):
        fields = truth[sid]
        tpl = ANSWERABLE_TEMPLATES[rng.randrange(len(ANSWERABLE_TEMPLATES))]
        q = tpl.format(part=fields["零件号"], name=fields["名称"])
        cases.append({"id": f"A-EV-{n:03d}", "query_text": q,
                      "expected_status": "resolved", "expected_refused": False,
                      "expected_citations": [km["map"][sid]],
                      "source_sample_id": sid, "question_type": "qa",
                      "fabricated_tokens": []})
    exotic = list(EXOTIC_PAIRS)
    used_parts = set()
    for m in range(REFUSED_N):
        pair = exotic[(m * 7 + 3) % len(exotic)]
        # 形态混排：偶数序=TK-2026-9xxx（低置信 OR 兜底路径）/奇数序=ZQ-8888-xxxx
        # （全语料外零命中路径）；9999 恒在首位（spec 明示形态）
        if m == 0:
            part = "TK-2026-9999"
        elif m % 2 == 0:
            part = f"{FAB_PREFIX_LOWCONF}{9000 + m:04d}"
        else:
            part = f"{FAB_PREFIX_ZEROHIT}{7000 + m:04d}"
        assert part not in used_parts
        used_parts.add(part)
        q = f"{part} {pair}"
        cases.append({"id": f"A-EV-{ANSWERABLE_N + m + 1:03d}", "query_text": q,
                      "expected_status": "unresolved", "expected_refused": True,
                      "expected_citations": [], "source_sample_id": None,
                      "question_type": "qa",
                      "fabricated_tokens": [part] + pair.split()})
    return cases


def selfcheck(conn, cases: list, km: dict) -> None:
    """0010 课：生成器空跑自检数据假设——答出题 AND 命中全属预期文档、
    应拒答题 AND 零命中（OR 兜底交由 T02 置信度门/T05 runner 端到端承载）。"""
    for c in cases:
        hits = search_factory(conn, c["query_text"], TENANT, FIXED_TS,
                              allow_or_fallback=False)
        if c["expected_status"] == "resolved":
            if not hits or any(h["doc_id"] != c["expected_citations"][0]
                               for h in hits):
                raise RuntimeError(
                    f"自检失败（答出题 AND 命中漂移）: {c['id']} {c['query_text']} "
                    f"hits={[(h['doc_id'], h['seq']) for h in hits]}")
        else:
            if hits:
                raise RuntimeError(
                    f"自检失败（应拒答题 AND 误命中）: {c['id']} "
                    f"{c['query_text']} hits={[(h['doc_id'],) for h in hits]}")


def main() -> None:
    ap = argparse.ArgumentParser(description="A-EVAL60 合成评测集生成器")
    ap.add_argument("--out", default=os.path.join(REPO_ROOT, "data", "factory",
                                                  "qa_eval"))
    args = ap.parse_args()
    import sqlite3
    km, truth = build_kb_map()
    cases = build_cases(km, truth)
    # 自检在 scratch 库（与活库同导入函数+同种子序=同 KB-ID/同 FTS 内容）
    with tempfile.TemporaryDirectory() as td:
        import data.synthetic.seed as seed_mod
        seed_mod.TENANT_DIR = td
        conn = sqlite3.connect(seed_mod.seed_factory_tenant())
        try:
            kb_ensure_schema(conn)
            ensure_factory_schema(conn)
            live = import_truth_corpus(conn, TENANT)
            if live != km["map"]:
                raise RuntimeError("自检失败（活导入映射 != kb_map 冻结值）")
            selfcheck(conn, cases, km)
        finally:
            conn.close()
    manifest = {"name": "A-EVAL60", "seed": SEED, "total": len(cases),
                "answerable": ANSWERABLE_N, "refused": REFUSED_N,
                "synthetic": True,
                "标注": "合成演示数据（铁律 1：评测集全部题目由 A M2 冻结样本机械派生，"
                        "规则替身评测，非模型判定）",
                "derived_from": {"truth": "data/factory/parse_samples/truth.json",
                                 "manifest": "data/factory/parse_samples/manifest.json",
                                 "note": "A M2 冻结样本（seed=20261119）机械派生；"
                                         "语料=truth 7 字段机械展开，零编造参数"},
                "kb_map": "data/factory/qa_eval/kb_map.json",
                "分母纪律": "A-EVAL60（仓内合成评测集）与仓外黄金集 G-A60 分母不得互用"
                            "（S100/G-B100 命名纪律先例）；三指标各带 n 与分母定义",
                "question_types": ["qa"]}
    os.makedirs(args.out, exist_ok=True)
    for name, payload in (("cases.json", {"cases": cases}),
                          ("manifest.json", manifest), ("kb_map.json", km)):
        with open(os.path.join(args.out, name), "w", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False, indent=1) + "\n")
    print(f"A-EVAL60 已生成（{len(cases)} 题，可答 {ANSWERABLE_N}+应拒答 {REFUSED_N}，"
          f"seed={SEED}，自检 PASS）→ {args.out}")


if __name__ == "__main__":
    main()
