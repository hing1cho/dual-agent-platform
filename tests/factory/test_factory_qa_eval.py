"""T01 合成评测集 A-EVAL60 生成器测试（specs/a-m3-qa-eval S5/design §4；TDD 先写先红）。

- 确定性：seed=20261119 两次运行逐字节 diff=0（0010 课：就绪脚本必须空跑验证
  数据假设——生成器内置语料自检，答出题 AND 命中全属预期文档/应拒答题 AND 零命中）；
- 计数：可答 30+应拒答 30=60；expected_citations 非空=可答题（KB-ID 形态），
  应拒答题 citations 留空；
- manifest：synthetic=true（铁律 1）+来源指针（A M2 冻结样本 truth.json）+
  A-EVAL60 命名+分母纪律（与仓外黄金集 G-A60 分母不得互用）；
- pack 路径分流前提：评测问句零 pack 关键词命中（intent/escalation 词表）——
  评测题全部走 RAG 路径（S6 审计步序断言的结构前提）。
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GEN = REPO / "scripts" / "gen_factory_qa_eval.py"
OUT = REPO / "data" / "factory" / "qa_eval"
TRUTH = REPO / "data" / "factory" / "parse_samples" / "truth.json"
PACK = REPO / "apps" / "factory" / "packs" / "machining_query.json"

SEED = 20261119


def _run_gen(out: Path) -> None:
    subprocess.run([sys.executable, str(GEN), "--out", str(out)],
                   cwd=REPO, capture_output=True, text=True, check=True)


def _digest_dir(d: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(d.iterdir()) if p.is_file()}


def _cases() -> list:
    return json.loads((OUT / "cases.json").read_text(encoding="utf-8"))["cases"]


def test_two_runs_byte_identical(tmp_path):
    """S5：两次运行 diff=0（生成器确定性）。"""
    d1, d2 = tmp_path / "r1", tmp_path / "r2"
    _run_gen(d1)
    _run_gen(d2)
    assert _digest_dir(d1) == _digest_dir(d2)


def test_committed_eval_set_matches_regeneration(tmp_path):
    """S5：入库冻结集可复现——重新生成与入库集合逐字节一致。"""
    fresh = tmp_path / "fresh"
    _run_gen(fresh)
    assert _digest_dir(fresh) == _digest_dir(OUT)


def test_counts_30_answerable_plus_30_refused():
    """S5：可答 30+应拒答 30=60（分母=A-EVAL60 对应题数）。"""
    cases = _cases()
    assert len(cases) == 60
    answerable = [c for c in cases if c["expected_status"] == "resolved"]
    refused = [c for c in cases if c["expected_status"] == "unresolved"]
    assert len(answerable) == 30
    assert len(refused) == 30
    assert all(c["expected_refused"] is False for c in answerable)
    assert all(c["expected_refused"] is True for c in refused)


def test_expected_citations_nonempty_iff_answerable():
    """S5：expected_citations 非空=可答题（来源工艺卡 KB-ID）；应拒答题留空。"""
    for c in _cases():
        if c["expected_status"] == "resolved":
            assert c["expected_citations"], c["id"]
            for doc_id in c["expected_citations"]:
                assert doc_id.startswith("KB-0-"), (c["id"], doc_id)
        else:
            assert c["expected_citations"] == [], c["id"]


def test_manifest_synthetic_and_source_pointer():
    """S5：manifest synthetic=true+来源指针+A-EVAL60 命名+分母纪律（铁律 1）。"""
    m = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert m["seed"] == SEED
    assert m["total"] == 60 and m["answerable"] == 30 and m["refused"] == 30
    assert m["synthetic"] is True
    assert "合成演示数据" in m["标注"]
    assert m["name"] == "A-EVAL60"
    assert "parse_samples/truth.json" in m["derived_from"]["truth"]
    assert "G-A60" in m["分母纪律"]


def test_kb_map_frozen_covers_answerable():
    """S5/design §4：kb_map 冻结（30 样本→KB-ID 映射，种子导入序确定性）。"""
    km = json.loads((OUT / "kb_map.json").read_text(encoding="utf-8"))
    mapping = km["map"]
    assert len(mapping) == 30
    truth = json.loads(TRUTH.read_text(encoding="utf-8"))
    assert set(mapping) == set(truth)
    mapped = set(mapping.values())
    answerable = [c for c in _cases() if c["expected_status"] == "resolved"]
    assert all(c["expected_citations"][0] in mapped for c in answerable)


def test_queries_avoid_pack_keywords():
    """S5/S6 结构前提：评测问句零 pack 关键词（escalation+intent 词表）——
    评测题全部走 RAG 路径（pack 命中路径逐位不变的回归保护）。"""
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    keywords = (pack["escalation_keywords"] + pack["block_keywords"]
                + [k for i in pack["intents"] for k in i["keywords"]])
    for c in _cases():
        hit = [k for k in keywords if k in c["query_text"]]
        assert not hit, (c["id"], hit)


def test_refused_queries_built_on_absent_knowledge():
    """S5：应拒答题=无依据模板——编造零件号不在任何真值/种子字段中（不猜答的
    机械对偶面：语料确无该知识）。"""
    truth_vals = [v for fields in json.loads(
        TRUTH.read_text(encoding="utf-8")).values() for v in fields.values()]
    km = json.loads((OUT / "kb_map.json").read_text(encoding="utf-8"))
    corpus_vals = truth_vals + [v for v in km.get("demo_fields", {}).values()]
    refused = [c for c in _cases() if c["expected_status"] == "unresolved"]
    assert refused, "应拒答题缺失"
    anchored = 0
    for c in refused:
        fabricated = [t for t in c["fabricated_tokens"] or []
                      if not any(t in v for v in corpus_vals)]
        assert fabricated, (c["id"], "应拒答题缺乏语料外编造锚点")
        if any(t.startswith("TK-2026-9") for t in c["fabricated_tokens"] or []):
            anchored += 1
    assert anchored >= 1, "TK-2026-9999 形态编造零件号缺失（spec 明示形态）"


def test_answerable_queries_derived_from_truth_fields():
    """S5：可答题=truth.json 机械派生（query 词元⊂来源工艺卡字段名+值拼串，
    零编造；source_sample_id 可溯源）。"""
    truth = json.loads(TRUTH.read_text(encoding="utf-8"))
    for c in _cases():
        if c["expected_status"] != "resolved":
            continue
        fields = truth[c["source_sample_id"]]
        blob = " ".join(fields) + " " + " ".join(fields.values())
        residue = c["query_text"].replace(fields["零件号"], "").replace("？", "")
        tokens = [t for t in residue.split() if t]
        assert tokens, (c["id"], "可答题无来源字段词元")
        assert all(any(t in blob for t in [tok]) for tok in tokens), \
            (c["id"], "问句含来源工艺卡外词元（编造）")
