"""T02 RAG 答案段+置信度测试（specs/a-m3-qa-eval S1/S2/design §1；TDD 先写先红）。

- S1：答出必带 citations（非空，{doc_id,version,seq,process} 形状，集合=预期工艺卡）；
  零命中拒答/低置信拒答/空 citations 强制转拒答/数字溯源失败降级拒答（不静默放行）；
  拒答话术=pack fallback_answer 复用（行业内容在包，0003 纪律）；
- S2：CONF_FLOOR=0.55+权重（0.45/0.35/0.20）provisional 常量集中 rag.py 头部单处
  （BM25_NORM=5.0，D-T02-1 实测标定：答出题 |bm25|≥5.24、OR 弱匹配≈0）；
- judge_lite 零 diff 基线断言（对 am2-signoff，T00 哈希基线）；
- rag.py 纯函数层：零 datetime.now/零出站字面量（grep 判据的测试侧承载）。
"""
import hashlib
import json
import os
import sqlite3
import sys
import tempfile

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

from apps.factory import rag  # noqa: E402  （T02a 红拍期 ImportError=自然红）
from apps.factory.search import ensure_factory_schema, search_factory  # noqa: E402
from base.knowledge.store import ensure_schema as kb_ensure_schema  # noqa: E402
from scripts.gen_factory_qa_eval import import_truth_corpus  # noqa: E402

FIXED_TS = "2026-11-14T00:00:00"
TENANT = "factory_demo"
# T00 基线：judge_lite.py 对 am2-signoff 零 diff（sha256）
JUDGE_LITE_SHA256 = "2610dac0500464e27d01733638bc1e2e7e57f76f7e0f10e43b6f9f929c0cf5c8"
CASES_PATH = os.path.join(REPO_ROOT, "data", "factory", "qa_eval", "cases.json")


@pytest.fixture(scope="module")
def env():
    import data.synthetic.seed as seed_mod
    with tempfile.TemporaryDirectory() as td:
        seed_mod.TENANT_DIR = td
        conn = sqlite3.connect(seed_mod.seed_factory_tenant())
        kb_ensure_schema(conn)
        ensure_factory_schema(conn)
        import_truth_corpus(conn, TENANT)
        with open(os.path.join(REPO_ROOT, "apps", "factory", "packs",
                               "machining_query.json"), encoding="utf-8") as f:
            pack = json.load(f)
        cases = json.load(open(CASES_PATH, encoding="utf-8"))["cases"]
        yield {"conn": conn, "pack": pack, "cases": cases}
        conn.close()


def _case(env, status, index=0):
    return [c for c in env["cases"] if c["expected_status"] == status][index]


# ---------- S1：答出路径 ----------


def test_answer_resolved_with_citations_of_expected_doc(env):
    c = _case(env, "resolved")
    r = rag.rag_answer(env["conn"], c["query_text"], TENANT, FIXED_TS, env["pack"])
    assert r["status"] == "resolved" and r["refused"] is False
    assert r["citations"], "答出必带 citations（非空，FR-A04）"
    assert all(set(x) == {"doc_id", "version", "seq", "process"}
               for x in r["citations"])
    assert {x["doc_id"] for x in r["citations"]} == set(c["expected_citations"])


def test_answer_excerpt_is_chunk_text_verbatim(env):
    """答案=片段要点行摘录（截取原文，不生成新句）：每段摘录均可溯源到命中片段文本。"""
    c = _case(env, "resolved")
    r = rag.rag_answer(env["conn"], c["query_text"], TENANT, FIXED_TS, env["pack"])
    hits = search_factory(env["conn"], c["query_text"], TENANT, FIXED_TS)
    blob = " ".join(
        (env["conn"].execute("SELECT text FROM knowledge_chunks WHERE doc_id=? AND"
                             " version=? AND seq=?", (h["doc_id"], h["version"],
                                                     h["seq"])).fetchone() or [""])[0]
        for h in hits)
    pieces = [p for p in r["answer"].split("；") if p]
    assert pieces and all(p in blob for p in pieces)


def test_answer_excerpt_prefers_conclusion_line(monkeypatch):
    """R-SECOM 用例：结论行优先于批次编号首行，且仍逐字来自 chunk。"""
    text = ("批次编号：SEC-0001\n"
            "测试时间：2008-03-25 00:06:27\n"
            "线内测试结论：fail（异常，应进入复核）")
    monkeypatch.setattr(rag, "_chunk_text", lambda *_a, **_k: text)
    hits = [{"doc_id": "D-1", "version": 1, "seq": 1}]
    answer = rag._answer_excerpt(None, hits)
    assert answer == "线内测试结论：fail（异常，应进入复核）"
    assert answer in text


# ---------- S1：拒答路径（三种触发+话术复用） ----------


def test_zero_hit_refusal_reuses_pack_fallback(env):
    c = _case(env, "unresolved", index=1)  # ZQ-8888-xxxx 形态=全语料外零命中
    assert not search_factory(env["conn"], c["query_text"], TENANT, FIXED_TS)
    r = rag.rag_answer(env["conn"], c["query_text"], TENANT, FIXED_TS, env["pack"])
    assert r["status"] == "unresolved" and r["refused"] is True
    assert r["citations"] == []
    assert r["answer"] == env["pack"]["fallback_answer"]


def test_low_confidence_refusal_despite_or_hits(env):
    """TK-2026-9999 形态：OR 兜底有命中（非零命中路径），置信度 < FLOOR 仍拒答。"""
    c = _case(env, "unresolved", index=0)
    hits = search_factory(env["conn"], c["query_text"], TENANT, FIXED_TS)
    assert hits, "本用例前置：OR 兜底命中在场（低置信路径而非零命中路径）"
    r = rag.rag_answer(env["conn"], c["query_text"], TENANT, FIXED_TS, env["pack"])
    assert r["refused"] is True and r["citations"] == []
    assert r["answer"] == env["pack"]["fallback_answer"]
    assert r["conf"] < rag.CONF_FLOOR


def test_empty_citations_forced_refusal(env, monkeypatch):
    """S1：citations 为空则不构成答案——强制转拒答（防御分支直测）。"""
    c = _case(env, "resolved")
    monkeypatch.setattr(rag, "_citations_from_hits", lambda hits, k=3: [])
    r = rag.rag_answer(env["conn"], c["query_text"], TENANT, FIXED_TS, env["pack"])
    assert r["refused"] is True and r["citations"] == []
    assert r["answer"] == env["pack"]["fallback_answer"]


def test_number_validation_failure_degrades_to_refusal(env, monkeypatch):
    """S1：答案含数字必须来自检索片段（base.security.validate 复用）；
    校验失败=降级拒答（不静默放行）。注入不可溯源数字验证 fail-closed。"""
    c = _case(env, "resolved")
    real = rag._answer_excerpt

    def poisoned(conn, hits, k=3):
        return real(conn, hits, k) + " 附加数值 0.777mm"

    monkeypatch.setattr(rag, "_answer_excerpt", poisoned)
    r = rag.rag_answer(env["conn"], c["query_text"], TENANT, FIXED_TS, env["pack"])
    assert r["refused"] is True and r["citations"] == []
    assert r["answer"] == env["pack"]["fallback_answer"]


# ---------- S2：置信度常量与纯函数 ----------


def test_constants_provisional_centralized():
    """S2/变更单②：CONF_FLOOR=0.55+权重（0.45/0.35/0.20）provisional 常量集中
    rag.py 单处（模块属性=唯一登记处，网格搜索挂起待 G-A60 标注）。"""
    assert rag.CONF_FLOOR == 0.55
    assert rag.CONF_WEIGHTS == {"retrieval": 0.45, "coverage": 0.35, "hit": 0.20}
    assert rag.BM25_NORM == 5.0  # D-T02-1 实测标定（答出题 |bm25|≥5.24/OR 弱匹配≈0）


def test_confidence_empty_hits_zero():
    assert rag._confidence("任意查询", [], None) == 0.0


# ---------- 守恒判据（每任务） ----------


def test_judge_lite_untouched_vs_am2_signoff():
    """judge_lite.py 对 am2-signoff 零 diff（T00 哈希基线，每任务守恒判据）。"""
    path = os.path.join(REPO_ROOT, "apps", "factory", "judge_lite.py")
    assert hashlib.sha256(open(path, "rb").read()).hexdigest() == JUDGE_LITE_SHA256


def test_rag_module_hygiene():
    """rag.py 零本地钟直调/零出站字面量（契约 §3 时钟铁律+check_network 扫描域）。"""
    src = open(os.path.join(REPO_ROOT, "apps", "factory", "rag.py"),
               encoding="utf-8").read()
    assert "datetime.now" not in src and "utcnow" not in src
    assert "urllib" not in src and "socket" not in src and "http" not in src
