"""T06 公开集接入测试（specs/a-m3-qa-eval S8/design §5；TDD 先写先红）。

- 转录件头强制字段：source_url/official_title/transcribed_at/「公开数据集派生，
  合成 QA」标注（铁律 1/8——仅转录官方公开数字，缺数字留空不猜）；
- 转录件 sha256 校验（gen 脚本常量锁定；不一致=挂起不判，防转录漂移静默改评测）；
- 派生 20 题两次 diff=0（seed=20261119）；引用真值=语料 KB-ID（种子导入映射确定性：
  3 张演示卡→CWRU 转录件=KB-0-004）；
- 语料导入后可检索（scratch 库逐题 AND 命中全属预期文档——0010 课自检对偶面）；
- .gitignore 增 data/factory/external/raw/（原始信号不入库）；
- C-MAPSS 范围外登记（S8 第 4 条兜底：官方公开页无逐子集工况数值表，数值在原始
  数据包内与 raw/ 不入库边界冲突——manifest 如实登记缺席原因，决策点 1 拍板形态）。
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GEN = REPO / "scripts" / "gen_factory_public_eval.py"
OUT = REPO / "data" / "factory" / "external"
SPEC = OUT / "cwru_spec.json"
EVAL = OUT / "cwru_eval.json"
GITIGNORE = REPO / ".gitignore"

SEED = 20261119
OFFICIAL_URL = "https://engineering.case.edu/bearingdatacenter"


def _run_gen(out: Path) -> None:
    subprocess.run([sys.executable, str(GEN), "--out", str(out)],
                   cwd=REPO, capture_output=True, text=True, check=True)


def _digest_dir(d: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(d.iterdir()) if p.is_file()}


def test_committed_spec_matches_official_transcription():
    """S8：转录件头强制字段+官方公开数字在场（2026-11-20 官方页核验转录）。"""
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    assert spec["source_url"] == OFFICIAL_URL
    assert spec["official_title"] == "Bearing Data Center"
    assert spec["transcribed_at"] == "2026-11-20"
    assert "公开数据集派生，合成 QA" in spec["标注"]
    # 官方公开数字逐位（bearing-information/fault-specifications/apparatus 页转录）
    de = spec["drive_end"]
    assert de["model"] == "6205-2RS JEM SKF"
    assert de["frequency_coefficients"] == {"BPFI": 5.4152, "BPFO": 3.5848,
                                            "FTF": 0.39828, "BSF": 4.7135}
    assert de["dimensions_inch"]["pitch_diameter"] == 1.537
    fe = spec["fan_end"]
    assert fe["model"] == "6203-2RS JEM SKF"
    assert fe["frequency_coefficients"]["BPFO"] == 3.0530
    rows = spec["fault_specifications"]
    assert len(rows) == 21
    assert {"end": "Drive End", "location": "Inner Raceway",
            "diameter_inch": 0.007, "depth_inch": 0.011,
            "manufacturer": "SKF"} in rows
    assert spec["apparatus"]["motor_hp"] == 2
    assert spec["apparatus"]["speed_range_rpm"] == [1720, 1797]


def test_spec_sha256_locked_in_gen_constant():
    """S8：转录件 sha256 固定于派生脚本常量（防转录漂移静默改评测）。"""
    sys.path.insert(0, str(REPO))
    from scripts.gen_factory_public_eval import CWRU_SPEC_SHA256
    assert CWRU_SPEC_SHA256 == hashlib.sha256(SPEC.read_bytes()).hexdigest()


def test_gen_two_runs_byte_identical(tmp_path):
    """S8：派生 20 题两次运行 diff=0（确定性）。"""
    d1, d2 = tmp_path / "r1", tmp_path / "r2"
    _run_gen(d1)
    _run_gen(d2)
    # cwru_eval.json/manifest.json 可复现；cwru_spec.json 原样复制
    for name in ("cwru_eval.json", "manifest.json"):
        assert (d1 / name).read_bytes() == (d2 / name).read_bytes(), name


def test_committed_external_matches_regeneration(tmp_path):
    fresh = tmp_path / "fresh"
    _run_gen(fresh)
    for name in ("cwru_eval.json", "manifest.json"):
        assert (fresh / name).read_bytes() == (OUT / name).read_bytes(), name


def test_derived_20_cases_with_citation_truth():
    """S8：seed 派生 20 题 QA+引用真值=语料 KB-ID（种子导入序确定性 KB-0-004）。"""
    cases = json.loads(EVAL.read_text(encoding="utf-8"))["cases"]
    assert len(cases) == 20
    km = json.loads((OUT / "kb_map.json").read_text(encoding="utf-8"))
    cwru_doc = km["map"]["cwru_spec"]
    assert cwru_doc == "KB-0-004"  # 3 张演示卡后首位（导入链确定性）
    for c in cases:
        assert c["expected_status"] == "resolved"
        assert c["expected_citations"] == [cwru_doc]
        assert c["question_type"] == "qa"
        assert c["answer"]  # 答案=转录件字段原文（公开数据，零编造）


def test_external_cases_avoid_pack_keywords():
    """评测问句零 pack 关键词（评测题全走 RAG 路径的结构前提，S5 同款守护）。"""
    pack = json.loads((REPO / "apps" / "factory" / "packs" /
                       "machining_query.json").read_text(encoding="utf-8"))
    keywords = (pack["escalation_keywords"] + pack["block_keywords"]
                + [k for i in pack["intents"] for k in i["keywords"]])
    cases = json.loads(EVAL.read_text(encoding="utf-8"))["cases"]
    for c in cases:
        hit = [k for k in keywords if k in c["query_text"]]
        assert not hit, (c["id"], hit)


def test_corpus_retrievable_and_hits_expected_doc():
    """S8：语料导入后可检索——scratch 库逐题 AND 命中全属 CWRU 文档
    （0010 课：生成器自检的测试侧对偶面）。"""
    import sqlite3 as s3
    import tempfile
    sys.path.insert(0, str(REPO))
    from scripts.gen_factory_public_eval import import_cwru_corpus
    import data.synthetic.seed as seed_mod
    with tempfile.TemporaryDirectory() as td:
        seed_mod.TENANT_DIR = td
        conn = s3.connect(seed_mod.seed_factory_tenant())
        try:
            doc_id = import_cwru_corpus(conn, "factory_demo")
            from apps.factory.search import search_factory
            cases = json.loads(EVAL.read_text(encoding="utf-8"))["cases"]
            for c in cases:
                hits = search_factory(conn, c["query_text"], "factory_demo",
                                      "2026-11-14T00:00:00",
                                      allow_or_fallback=False)
                assert hits and all(h["doc_id"] == doc_id for h in hits), c["id"]
        finally:
            conn.close()


def test_raw_dir_gitignored():
    """S8：原始信号数据文件不引入——.gitignore 排除 data/factory/external/raw/。"""
    text = GITIGNORE.read_text(encoding="utf-8")
    assert "data/factory/external/raw/" in text


def test_cmapss_registered_out_of_scope():
    """S8 第 4 条兜底：C-MAPSS 范围外登记（缺席原因如实入 manifest）。"""
    m = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    cm = m["cmapss"]
    assert cm["status"] == "范围外登记"
    assert cm["reason"]
    assert m["标注"] and "公开数据集派生" in m["标注"]


def test_checksum_mismatch_suspends(tmp_path):
    """S8：篡改转录件一字段→checksum 校验失败=挂起不判（runner 侧，T06c 接线）。"""
    sys.path.insert(0, str(REPO))
    from scripts import run_eval_factory as R
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    spec["drive_end"]["frequency_coefficients"]["BPFO"] = 9.9999  # 篡改一字段
    tampered = tmp_path / "cwru_spec.json"
    tampered.write_text(json.dumps(spec, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    with pytest.raises(RuntimeError):
        R.verify_external_spec(str(tampered))
