"""P1 治本红测（CHANGE-PLAN-REFREEZE-P1-FIX-v1 §3a；选项3，改 rag.py）。

根因：G-A60 4 道"效期止"题（GA60-002/008/014/020）的答案字段存于
knowledge_chunks.metadata.valid_to（中文语义"效期止"，chunking 注入），原
rag._confidence 覆盖度只算 chunk.text（工序段），丢弃 title+metadata 语义
→ coverage=0.1、conf=0.43~0.46 < FLOOR 0.55 → 误拒。

治本（本文件承载）：覆盖度证据文本纳入 title + metadata 中文字段语义，
纯口径修复——CONF_FLOOR/CONF_WEIGHTS/BM25_NORM 常量零改动，答案组装/citations/
数字溯源/拒答话术语义零改动。守恒：A-EVAL60 应拒答题仍低置信拒答；常量不漂移。

Demo 口径/黄金集 n=48（G-A60）；合成演示数据 · 规则替身非模型判定（铁律 9）。
"""
import csv
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

from apps.factory import rag  # noqa: E402
from apps.factory.eval_golden import default_golden_path  # noqa: E402

# G-A60 黄金集=仓库外私藏（铁律 3）：CI 独立 clone 无旁挂时诚实跳过
pytestmark = pytest.mark.skipif(
    not os.path.exists(default_golden_path()), reason="G-A60 黄金集未旁挂（仓库外私藏）")
from apps.factory.search import search_factory  # noqa: E402
from base.knowledge.store import ensure_schema as kb_ensure_schema  # noqa: E402
from base.knowledge.store import tokenize  # noqa: E402
from scripts.gen_factory_qa_eval import import_truth_corpus  # noqa: E402

TENANT = "factory_demo"
NOW = datetime(2026, 11, 24)
EVIDENCE_IDS = ("GA60-002", "GA60-008", "GA60-014", "GA60-020")


@pytest.fixture(scope="module")
def env():
    import data.synthetic.seed as seed_mod
    with tempfile.TemporaryDirectory() as td:
        seed_mod.TENANT_DIR = td
        conn = sqlite3.connect(seed_mod.seed_factory_tenant())
        kb_ensure_schema(conn)
        import_truth_corpus(conn, TENANT)
        yield conn
        conn.close()


def _ga_rows():
    return [r for r in csv.DictReader(open(default_golden_path(), encoding="utf-8-sig"))
            if (r.get("question_type") or "").strip() == "qa"]


# ---------- 治本主断言：效期题 conf 达标（RED before fix） ----------


def test_evidence_query_confidence_reaches_floor(env):
    """4 道效期题覆盖度纳入 metadata 语义后 conf>=FLOOR（治本前 0.43~0.46 RED）。"""
    for r in _ga_rows():
        if r["id"] not in EVIDENCE_IDS:
            continue
        hits = search_factory(env, r["query_text"], TENANT, NOW, k=5)
        conf = rag._confidence(r["query_text"], hits, env)
        assert hits, f"{r['id']} 前置：检索命中在场"
        assert conf >= rag.CONF_FLOOR, (
            f"{r['id']} 效期题应达标（metadata '效期止' 语义须计入覆盖度），"
            f"实际 conf={conf} < FLOOR {rag.CONF_FLOOR}")


def test_evidence_text_function_exists_and_reads_metadata(env):
    """覆盖度证据文本入口 _coverage_text 存在且含 title + metadata 中文字段语义。"""
    assert hasattr(rag, "_coverage_text"), "治本须提供单一证据文本函数（网格同源复用）"
    # 自造合成 query（非黄金集题目文本，铁律 3）：同域命中 KB-0-005，
    # 经 _coverage_text 含工艺卡/效期止/壳体三类 token（亲测 conf=0.612）。
    hits = search_factory(env, "壳体工艺卡的效期止登记信息", TENANT, NOW, k=5)
    h = hits[0]
    text = rag._coverage_text(env, h["doc_id"], h["version"], h["seq"])
    for token in ("工艺卡", "效期止", "壳体"):
        assert token in text, f"证据文本须含 '{token}'（title/metadata 语义），实际={text!r}"


# ---------- 守恒：常量零改动 + A-EVAL60 低置信拒答不回退 ----------


def test_confidence_constants_unchanged():
    """治本=纯口径修复，置信度常量零改动（红线：最优=基线→零改常量）。"""
    assert rag.CONF_FLOOR == 0.55
    assert rag.CONF_WEIGHTS == {"retrieval": 0.45, "coverage": 0.35, "hit": 0.20}
    assert rag.BM25_NORM == 5.0


def test_a_eval_fabricated_still_low_confidence(env):
    """A-EVAL60 fabricated 题（超声波清洗/声空化阈值）仍 conf<FLOOR，不因治本回退。"""
    q = "TK-2026-9999 超声波清洗 声空化阈值"
    hits = search_factory(env, q, TENANT, NOW, k=5)
    conf = rag._confidence(q, hits, env)
    assert conf < rag.CONF_FLOOR, f"应拒答题不得因证据文本扩容而误放行，conf={conf}"


def test_grid_reuses_same_coverage_function():
    """网格重放逐字复用 rag._coverage_text（单一口径，不自造第二套）。"""
    import scripts.grid_search_conf as grid
    assert grid._chunk_text is rag._coverage_text, (
        "grid_search_conf 必须从 rag 导入同一覆盖度函数（D1 逐字复用纪律）")
