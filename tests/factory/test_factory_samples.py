"""T03 冻结样本集测试（specs/a-m2-knowledge S3/design §5；TDD 先写先红）。

- 确定性：seed=20261119 两次运行逐字节 diff=0（reportlab invariant=1）；
  入库冻结集与重新生成逐字节一致（可复现=生成器随 demo）。
- 计数：30 份 PDF × 7 字段真值=210 分母；三版式各 n=10（kv/table/drawing）。
- 零件号 TK-2026-xxx 形态；ADR-004 ①a 子串碰撞教训形态对抗样本 ≥1
  （零件号含子串恰为另一字段数量值）。
- 合成标注全覆盖（铁律 1）：PDF 文本层含「合成演示数据」+truth/manifest 字段。
- manifest 字段：seed/total/layouts/synthetic（仅数量/种子/版式计数）。
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pdfplumber
import pytest

REPO = Path(__file__).resolve().parents[2]
GEN = REPO / "scripts" / "gen_factory_parse_samples.py"
SAMPLES = REPO / "data" / "factory" / "parse_samples"

FIELDS = ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]
LAYOUTS = {"kv": 10, "table": 10, "drawing": 10}


def _run_gen(out: Path) -> None:
    subprocess.run([sys.executable, str(GEN), "--out", str(out)],
                   cwd=REPO, capture_output=True, text=True, check=True)


def _digest_dir(d: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(d.iterdir()) if p.is_file()}


def test_two_runs_byte_identical(tmp_path):
    """S3：两次运行 diff=0（逐字节，含 PDF 二进制）。"""
    d1, d2 = tmp_path / "r1", tmp_path / "r2"
    _run_gen(d1)
    _run_gen(d2)
    assert _digest_dir(d1) == _digest_dir(d2)


def test_committed_samples_match_regeneration(tmp_path):
    """S3：冻结集可复现——重新生成与入库冻结集逐字节一致。"""
    fresh = tmp_path / "fresh"
    _run_gen(fresh)
    assert _digest_dir(fresh) == _digest_dir(SAMPLES)


def test_counts_30_docs_x_7_fields_210_total():
    """S3：30 份×7 字段=210 真值分母；真值无空值（不猜值的对偶面）。"""
    pdfs = sorted(SAMPLES.glob("*.pdf"))
    assert len(pdfs) == 30
    truth = json.loads((SAMPLES / "truth.json").read_text(encoding="utf-8"))
    assert len(truth) == 30
    assert sum(len(v) for v in truth.values()) == 210
    for name, fields in truth.items():
        assert set(fields) == set(FIELDS), name
        for k, v in fields.items():
            assert isinstance(v, str) and v.strip(), f"{name}.{k} 空真值"


def test_layouts_10_each_and_filename_form():
    """S3：三版式各 n=10；文件名=版式_序号.pdf。"""
    truth = json.loads((SAMPLES / "truth.json").read_text(encoding="utf-8"))
    counts = Counter(name.split("_")[0] for name in truth)
    assert dict(counts) == LAYOUTS
    for name in truth:
        assert re.fullmatch(r"(kv|table|drawing)_\d{2}", Path(name).stem), name


def test_part_no_form_and_collision_adversarial_sample():
    """S3：零件号 TK-2026-xxx 形态；ADR-004 ①a 子串碰撞教训形态 ≥1 例。"""
    truth = json.loads((SAMPLES / "truth.json").read_text(encoding="utf-8"))
    for fields in truth.values():
        assert re.fullmatch(r"TK-2026-\d{3,4}", fields["零件号"])
    collisions = [f for f in truth.values()
                  if f["数量"].rstrip("件") and f["数量"].rstrip("件") in f["零件号"]]
    assert len(collisions) >= 1, "缺 ADR-004 ①a 子串碰撞对抗样本"


def test_synthetic_annotation_in_pdf_text_layer():
    """铁律 1：每份 PDF 文本层含「合成演示数据」标注；manifest 承载标注字段
    （truth.json=design 形状纯字段映射 {文件名:{字段:值}}，标注由 manifest
    synthetic/标注 字段+PDF 文本层承载——S3 口径）。"""
    for pdf_path in sorted(SAMPLES.glob("*.pdf")):
        with pdfplumber.open(str(pdf_path)) as pdf:
            text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        assert "合成演示数据" in text, f"{pdf_path.name} 文本层缺合成标注"
    manifest_raw = (SAMPLES / "manifest.json").read_text(encoding="utf-8")
    assert "合成演示数据" in manifest_raw
    manifest = json.loads(manifest_raw)
    assert manifest["synthetic"] is True and "标注" in manifest


def test_manifest_fields_seed_counts_layouts():
    """S3：manifest 仅数量/种子/版式计数+synthetic:true。"""
    manifest = json.loads((SAMPLES / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["seed"] == 20261119
    assert manifest["total"] == 30
    assert manifest["layouts"] == LAYOUTS
    assert manifest["synthetic"] is True
    assert manifest["fields_per_doc"] == 7
