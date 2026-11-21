"""出厂审计报表测试（A M5 T02，specs/a-m5-privatization-poc specs.md S2/design §2）。

判据：字段齐（S2 五字段+标注）/seed 汇总（五 manifest+workorder 派生段）/
checksum（关键文件 sha256 对拍）/合成标注核对（逐 manifest synthetic:true，
反题=缺 synthetic 判 false）/两次 diff=0（FIXED_TS 注入钟，字节级）/导出标注
（文件头首键含"合成演示数据"——铁律 1 导出物全覆盖）。
全部注入钟+临时输出目录（零真实 reports/ 污染；CLI 面单测一次亲测）。
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

import base  # noqa: E402
from scripts.export_factory_manifest import (  # noqa: E402
    KEY_FILES,
    FIXED_TS,
    MANIFEST_PATHS,
    build_report,
    synthetic_label_check,
    write_report,
)

SEED_SPEC = importlib.util.spec_from_file_location(
    "a5_seed_ref", os.path.join(REPO_ROOT, "data", "synthetic", "seed.py"))
SEED_REF = importlib.util.module_from_spec(SEED_SPEC)
SEED_SPEC.loader.exec_module(SEED_REF)


def _tmp_export(tmpdir, now=FIXED_TS):
    out = os.path.join(str(tmpdir), "factory_manifest_test.json")
    write_report(out, now=now)
    with open(out, encoding="utf-8") as f:
        raw = f.read()
    return out, raw, json.loads(raw)


def test_fields_complete(tmp_path):
    """S2 五字段齐+标注+注入钟+base 版本（单一来源对拍）。"""
    _, raw, report = _tmp_export(tmp_path)
    assert set(report) == {"标注", "generated_at", "base_version",
                           "seed_manifests", "file_checksums",
                           "synthetic_label_check"}, sorted(report)
    assert "合成演示数据" in report["标注"]
    # 首键=文件头标注（插入序：标注 先于 generated_at 出现在原文）
    assert 0 <= raw.index("标注") < raw.index("generated_at")
    assert report["generated_at"] == FIXED_TS == SEED_REF.FIXED_TS  # 单一来源
    assert report["base_version"] == base.__version__


def test_seed_manifest_summary(tmp_path):
    """seed 清单=各生成器 manifest 汇总（schema/数量/seed）+workorder 派生段。"""
    _, _, report = _tmp_export(tmp_path)
    sm = report["seed_manifests"]
    for rel in MANIFEST_PATHS:
        assert rel in sm, rel
        assert sm[rel]["synthetic"] is True, rel
        assert isinstance(sm[rel]["manifest"], dict)
    seeds = {rel: sm[rel]["manifest"]["seed"] for rel in MANIFEST_PATHS}
    assert seeds == {
        "data/synthetic/knowledge_manifest.json": 20261114,
        "data/factory/qa_eval/manifest.json": 20261119,
        "data/factory/parse_samples/manifest.json": 20261119,
        "data/factory/cpq/manifest.json": 20261120,
        "data/factory/external/manifest.json": 20261119,
    }
    # 数量汇总非空（schema/数量承载于嵌入 manifest 本体）
    assert sm["data/synthetic/knowledge_manifest.json"]["manifest"]["schema"]
    assert sm["data/factory/qa_eval/manifest.json"]["manifest"]["total"] == 60
    # workorder 派生段（无 manifest 文件：WORKORDER_SEED 字面常量派生，design §2）
    wo = sm["workorder_seed"]
    assert wo["synthetic"] is True and wo["total"] == 15
    assert wo["status_counts"] == {"reported": 4, "diagnosed": 3,
                                   "fix_confirmed": 3, "closed": 5}
    assert "apps/factory/workorder_seed.py" in wo["source"]


def test_file_checksums(tmp_path):
    """checksum=关键文件 sha256 逐文件对拍（重算全等）。"""
    _, _, report = _tmp_export(tmp_path)
    fc = report["file_checksums"]
    for rel in KEY_FILES:
        assert rel in fc, rel
        with open(os.path.join(REPO_ROOT, rel), "rb") as f:
            assert fc[rel] == hashlib.sha256(f.read()).hexdigest(), rel


def test_synthetic_label_check(tmp_path):
    """合成标注核对=逐 manifest synthetic:true 断言；反题=缺 synthetic 判 False。"""
    _, _, report = _tmp_export(tmp_path)
    lc = report["synthetic_label_check"]
    for rel in MANIFEST_PATHS:
        assert lc[rel] is True, rel
    assert lc["all_pass"] is True
    bad = {"x/manifest.json": {"seed": 1}}  # 缺 synthetic 键
    assert synthetic_label_check(bad)["x/manifest.json"] is False


def test_two_runs_byte_identical(tmp_path):
    """两次运行 diff=0（FIXED_TS 注入钟）——字节级全等。"""
    _, raw1, _ = _tmp_export(tmp_path)
    _, raw2, _ = _tmp_export(tmp_path)
    assert raw1 == raw2


def test_cli_two_runs_diff_zero(tmp_path):
    """CLI 两次运行 diff=0 + 输出落 reports/ 命名规则（factory_manifest_<seed>.json）。"""
    outs = []
    for i in (1, 2):
        out_dir = tmp_path / f"cli{i}"
        out_dir.mkdir()
        r = subprocess.run(
            [sys.executable, "scripts/export_factory_manifest.py",
             "--out-dir", str(out_dir)],
            cwd=REPO_ROOT, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        produced = os.listdir(out_dir)
        assert len(produced) == 1 and produced[0].startswith(
            "factory_manifest_") and produced[0].endswith(".json"), produced
        outs.append(out_dir / produced[0])
    assert outs[0].read_bytes() == outs[1].read_bytes()
    report = json.loads(outs[0].read_text(encoding="utf-8"))
    assert report["generated_at"] == FIXED_TS  # CLI 缺省=注入钟（非系统取时）
    assert "合成演示数据" in report["标注"]
