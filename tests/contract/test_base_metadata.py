"""底座 v1.1.0 metadata 槽位契约测试（CHANGE-PLAN-A2-BASE-v1 授权；specs/a-m2-knowledge S1）。

只加字段纪律（契约 §6 同款）：knowledge_chunks 表加 `metadata TEXT DEFAULT NULL`
列（JSON 槽位=行业 chunk 元数据承载：零件号/名称/版本/工序/效期止）；store 的
chunk 入库点（create_document/update_version）对含 `metadata` 键的 chunk dict
JSON 序列化透传入库；无 `metadata` 键/非 dict → 入库 NULL。
B 侧零影响义务（变更单）：B 调用点（base.knowledge.chunk.chunk_content 产物）
不传 metadata → 入库 NULL，B 调用点逐字不变，既有 B 测试零回归。
"""
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
import base  # noqa: E402
from base.knowledge.chunk import chunk_content  # noqa: E402
from base.knowledge.store import (  # noqa: E402
    create_document,
    ensure_schema,
    update_version,
)


def _conn(tmp_path):
    conn = sqlite3.connect(str(tmp_path / "kb.db"))
    ensure_schema(conn)
    return conn


def test_base_version_tracks_frozen_semver():
    assert base.__version__ == "1.3.0"  # A M4-2 T01（CHANGE-PLAN-A4-2-v1 ①；D-T01-2 本断言=T00 影响面盘点遗漏的同族版本字面，执行中补同步）


def test_schema_has_metadata_column_default_null(tmp_path):
    """S1：knowledge_chunks 含 metadata TEXT DEFAULT NULL 列。"""
    conn = _conn(tmp_path)
    try:
        cols = {r[1]: r for r in conn.execute("PRAGMA table_info(knowledge_chunks)")}
        assert "metadata" in cols, cols
        assert cols["metadata"][2].upper() == "TEXT"
        # DEFAULT NULL 的 PRAGMA dflt_value 字面形状='NULL'（SQLite 报告约定：无默认=None、
        # 字面默认如 '0' 报 '0'；T01a 首版判据误写 is None，按 PRAGMA 实测形状修正=更精确）
        assert cols["metadata"][4] == "NULL"
    finally:
        conn.close()


def test_b_side_chunks_without_metadata_stored_null(tmp_path):
    """S1：无 metadata 键 → 入库 NULL（B 调用点逐字不变——chunk_content 产物即 B 形态）。"""
    conn = _conn(tmp_path)
    try:
        chunks = chunk_content("faq", "退款标题", "Q: 怎么退款？\nA: 七天无理由。")
        doc = create_document(conn, "retail_demo_1", "faq", "退款政策",
                              "Q: 怎么退款？\nA: 七天无理由。", chunks)
        rows = conn.execute(
            "SELECT seq, metadata FROM knowledge_chunks WHERE doc_id=? ORDER BY seq",
            (doc["id"],)).fetchall()
        assert len(rows) == len(chunks)
        assert all(r[1] is None for r in rows)
    finally:
        conn.close()


def test_create_document_transmits_metadata_json(tmp_path):
    """S1：含 metadata 键的 chunk dict → JSON 序列化透传入库。"""
    conn = _conn(tmp_path)
    try:
        chunks = [{"seq": 1, "text": "下料工序段文本",
                   "metadata": {"part_no": "TK-2026-001", "process": "下料"}}]
        doc = create_document(conn, "factory_demo", "faq", "工艺卡",
                              "下料工序段文本", chunks)
        row = conn.execute(
            "SELECT metadata FROM knowledge_chunks WHERE doc_id=? AND seq=1",
            (doc["id"],)).fetchone()
        assert row[0] is not None
        assert json.loads(row[0]) == {"part_no": "TK-2026-001", "process": "下料"}
    finally:
        conn.close()


def test_metadata_non_dict_stored_null(tmp_path):
    """design §1：metadata 值非 dict → NULL（不猜值不转字符串）。"""
    conn = _conn(tmp_path)
    try:
        chunks = [{"seq": 1, "text": "文本", "metadata": "not-a-dict"}]
        doc = create_document(conn, "factory_demo", "faq", "工艺卡", "文本", chunks)
        row = conn.execute(
            "SELECT metadata FROM knowledge_chunks WHERE doc_id=? AND seq=1",
            (doc["id"],)).fetchone()
        assert row[0] is None
    finally:
        conn.close()


def test_update_version_transmits_metadata_old_rows_preserved(tmp_path):
    """S1/S5：新版本 chunks 重建 metadata 随版本走；旧版本行保留（版本链可回溯）。"""
    conn = _conn(tmp_path)
    try:
        v1 = [{"seq": 1, "text": "旧工序段", "metadata": {"process": "下料", "version": "A"}}]
        doc = create_document(conn, "factory_demo", "faq", "工艺卡", "旧工序段", v1)
        v2 = [{"seq": 1, "text": "新工序段", "metadata": {"process": "精车", "version": "B"}}]
        doc2 = update_version(conn, doc["id"], "新工序段", "工艺变更", v2)
        assert doc2["version"] == 2
        rows = dict(conn.execute(
            "SELECT version, metadata FROM knowledge_chunks WHERE doc_id=? AND seq=1",
            (doc["id"],)).fetchall())
        assert json.loads(rows[1]) == {"process": "下料", "version": "A"}
        assert json.loads(rows[2]) == {"process": "精车", "version": "B"}
    finally:
        conn.close()
