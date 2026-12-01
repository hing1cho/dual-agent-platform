"""行业数据接入层测试（opt-in，不碰受保护文件，默认路径零改动）。"""
import csv
import json
import os
import sqlite3
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from base.knowledge.store import ensure_schema  # noqa: E402
from scripts import import_industry_data as imp  # noqa: E402
from scripts import real_eval, badcase_to_eval  # noqa: E402


def _row(doc_id="PUB-FAQ-001", title="退款多久到账", content="Q: 退款多久到账\nA: 3 个工作日",
         src_type="public", **over):
    source = {"type": src_type, "name": "公开售后政策", "url": "https://example.org/policy",
              "transcribed_at": "2026-12-01", "sha256": "a" * 64,
              "note": "公开数据集派生，合成 QA"}
    row = {"doc_id": doc_id, "title": title, "content": content,
           "doc_type": "faq", "source": source}
    row.update(over)
    return row


def _db(tmp_path):
    path = str(tmp_path / "t.db")
    conn = sqlite3.connect(path)
    ensure_schema(conn)
    conn.close()
    return path


def test_dry_run_does_not_write(tmp_path):
    path = _db(tmp_path)
    report = imp.import_rows([_row()], side="service", tenant="t", db_path=path,
                             apply=False, mark_real=False)
    assert report["errors"] == []
    assert report["map"][0]["source_type"] == "public"
    assert "kb_id" not in report["map"][0]
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0] == 0
    conn.close()


def test_public_source_requires_url_and_sha(tmp_path):
    bad = _row()
    del bad["source"]["sha256"]
    report = imp.import_rows([bad], side="service", tenant="t", db_path=_db(tmp_path),
                             apply=False, mark_real=False)
    assert report["errors"] and "sha256" in report["errors"][0]


def test_pii_rejected(tmp_path):
    bad = _row(title="张三 13800138000 的退款")
    report = imp.import_rows([bad], side="service", tenant="t", db_path=_db(tmp_path),
                             apply=False, mark_real=False)
    assert report["errors"] and "PII" in report["errors"][0]


def test_apply_writes_and_marks_real_only_when_asked(tmp_path):
    path = _db(tmp_path)
    report = imp.import_rows([_row()], side="service", tenant="t", db_path=path,
                             apply=True, mark_real=False)
    assert report["errors"] == []
    conn = sqlite3.connect(path)
    kb_id = report["map"][0]["kb_id"]
    assert conn.execute("SELECT synthetic FROM knowledge_docs WHERE id=?",
                        (kb_id,)).fetchone()[0] == 1
    conn.close()
    report2 = imp.import_rows([_row(doc_id="PUB-FAQ-002")], side="service", tenant="t",
                              db_path=path, apply=True, mark_real=True)
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT synthetic FROM knowledge_docs WHERE id=?",
                        (report2["map"][0]["kb_id"],)).fetchone()[0] == 0
    conn.close()


def test_factory_requires_version(tmp_path):
    bad = _row(doc_type="policy", version="")
    report = imp.import_rows([bad], side="factory", tenant="t", db_path=_db(tmp_path),
                             apply=False, mark_real=False)
    assert report["errors"] and "version" in report["errors"][0]


def test_factory_chunks_keep_clause_boundaries():
    text = "第1条 材料费按 BOM 计\n第2条 工时按费率卡计"
    chunks = imp._factory_chunks(text)
    assert len(chunks) == 2
    assert "第1条" in chunks[0]["text"]


def test_kappa_perfect_and_threshold():
    a = {"R-B-001": "resolved", "R-B-002": "escalated", "R-B-003": "unresolved"}
    b = dict(a)
    result = real_eval.kappa(a, b)
    assert result["kappa"] == 1.0 and result["kappa_target_0_8"]
    assert result["agree"] == 3 and result["n"] == 3
    b["R-B-003"] = "resolved"
    partial = real_eval.kappa(a, b)
    assert partial["kappa"] < 1.0


def test_kappa_rejects_non_real_prefix(tmp_path):
    p = tmp_path / "a.csv"
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "tri_state"])
        w.writeheader()
        w.writerow({"id": "S-B-001", "tri_state": "resolved"})
    with pytest.raises(ValueError, match="R-"):
        real_eval._read(str(p), "tri_state")


def test_badcase_real_only_export(tmp_path, monkeypatch):
    monkeypatch.setattr(badcase_to_eval, "DB_PATH", str(tmp_path / "bc.db"))
    monkeypatch.setattr(badcase_to_eval, "OUT_PATH", str(tmp_path / "out.json"))
    conn = sqlite3.connect(badcase_to_eval.DB_PATH)
    conn.execute("CREATE TABLE badcases(id TEXT PRIMARY KEY, case_id TEXT, request_id TEXT,"
                 " attribution TEXT, evidence TEXT, created_at TEXT, synthetic INTEGER)")
    conn.execute("INSERT INTO badcases VALUES('x','R-BC-001','REQ-1','判定错','真实证据',"
                 "'2026-12-01',0)")
    conn.execute("INSERT INTO badcases VALUES('y','S-B-001','REQ-2','判定错','合成证据',"
                 "'2026-12-01',1)")
    conn.commit()
    conn.close()
    assert badcase_to_eval.export() == 0
    out = json.load(open(badcase_to_eval.OUT_PATH, encoding="utf-8"))
    assert out["count"] == 1 and out["cases"][0]["case_id"] == "R-BC-001"


def test_badcase_rejects_bad_prefix(tmp_path, monkeypatch):
    monkeypatch.setattr(badcase_to_eval, "DB_PATH", str(tmp_path / "bc2.db"))
    assert badcase_to_eval.add("S-BC-001", "判定错", "证据", "REQ") == 2
