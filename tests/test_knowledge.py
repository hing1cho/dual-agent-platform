"""T02 知识存储与版本链测试（B-S5 specs.md S2 / design §1）。

状态机穷举：draft→publish→(PUT)→draft→publish→deprecate 全链；
非法迁移（draft→deprecate / deprecated→publish / 同版本重复发布 / 废止后再发布）
全拒；content_hash 稳定性；KB-ID 分配与不可复用；FTS 重建/移除挂点。
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.knowledge.store import (  # noqa: E402
    IllegalTransition,
    create_document,
    deprecate,
    ensure_schema,
    get_document,
    publish,
    update_version,
)


@pytest.fixture()
def db(tmp_path):
    conn = sqlite3.connect(os.path.join(str(tmp_path), "t.db"))
    ensure_schema(conn)
    yield conn
    conn.close()


def _chunks(texts):
    return [{"seq": i + 1, "text": t, "injection_flag": 0, "pii_flag": 0}
            for i, t in enumerate(texts)]


def test_ensure_schema_creates_four_tables(db):
    tables = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table','view')").fetchall()}
    assert {"knowledge_docs", "knowledge_versions", "knowledge_chunks",
            "knowledge_fts"} <= tables


def test_create_document_draft_v1_with_hash(db):
    doc = create_document(db, "retail_demo_1", "faq", "退货咨询", "Q: 怎么退货？\nA: 7 天内。",
                          _chunks(["Q: 怎么退货？\nA: 7 天内。"]))
    assert doc["id"] == "KB-1-001"
    assert doc["status"] == "draft"
    assert doc["version"] == 1
    assert len(doc["content_hash"]) == 16
    row = db.execute("SELECT status, current_version, content_hash FROM knowledge_docs"
                     " WHERE id=?", (doc["id"],)).fetchone()
    assert row[0] == "draft" and row[1] == 1 and row[2] == doc["content_hash"]


def test_content_hash_stable_for_same_content(db):
    d1 = create_document(db, "retail_demo_1", "faq", "t", "相同内容", _chunks(["相同内容"]))
    d2 = create_document(db, "retail_demo_1", "faq", "t2", "相同内容", _chunks(["相同内容"]))
    assert d1["content_hash"] == d2["content_hash"]
    d3 = create_document(db, "retail_demo_1", "faq", "t3", "不同内容", _chunks(["不同内容"]))
    assert d3["content_hash"] != d1["content_hash"]


def test_full_lifecycle_version_chain(db):
    doc = create_document(db, "retail_demo_1", "policy", "退换货政策",
                          "第一条 拆封不退。", _chunks(["第一条 拆封不退。"]))
    publish(db, doc["id"], now="2026-11-15T09:00:00")
    assert get_document(db, doc["id"])["status"] == "published"
    v2 = update_version(db, doc["id"], "第一条 拆封不退。\n第二条 超期不退。",
                        "增加超期条款", _chunks(["第一条 拆封不退。\n第二条 超期不退。"]),
                        now="2026-11-15T10:00:00")
    assert v2["version"] == 2
    after = get_document(db, doc["id"])
    assert after["status"] == "draft"  # 变更须重新发布
    # 版本链可回溯：旧版本行保留
    versions = [r[0] for r in db.execute(
        "SELECT version FROM knowledge_versions WHERE doc_id=? ORDER BY version",
        (doc["id"],)).fetchall()]
    assert versions == [1, 2]
    old_content = db.execute("SELECT content FROM knowledge_versions WHERE doc_id=?"
                             " AND version=1", (doc["id"],)).fetchone()[0]
    assert old_content == "第一条 拆封不退。"
    publish(db, doc["id"], now="2026-11-15T11:00:00")
    deprecate(db, doc["id"], now="2026-11-15T12:00:00")
    assert get_document(db, doc["id"])["status"] == "deprecated"


def test_publish_rebuilds_fts_only_current_version(db):
    doc = create_document(db, "retail_demo_1", "faq", "物流时效",
                          "A: 常规快递 2-4 天。", _chunks(["A: 常规快递 2-4 天。"]))
    publish(db, doc["id"])
    n = db.execute("SELECT COUNT(*) FROM knowledge_fts").fetchone()[0]
    assert n == 1
    update_version(db, doc["id"], "A: 常规快递 2-4 天，偏远 5-7 天。",
                   "补充偏远时效", _chunks(["A: 常规快递 2-4 天，偏远 5-7 天。"]))
    # draft 版本不入索引
    assert db.execute("SELECT COUNT(*) FROM knowledge_fts").fetchone()[0] == 1
    publish(db, doc["id"])
    rows = db.execute("SELECT chunk_id FROM knowledge_fts").fetchall()
    # 仅当前 published 版本的 chunks 入索引
    cur = db.execute("SELECT current_version FROM knowledge_docs WHERE id=?",
                     (doc["id"],)).fetchone()[0]
    ids = [r[0] for r in rows]
    assert len(ids) == 1 and ids[0] == f"{doc['id']}-v{cur}-001"


def test_deprecate_removes_from_fts_immediately(db):
    doc = create_document(db, "retail_demo_1", "faq", "运费", "A: 满 99 包邮。",
                          _chunks(["A: 满 99 包邮。"]))
    publish(db, doc["id"])
    assert db.execute("SELECT COUNT(*) FROM knowledge_fts").fetchone()[0] == 1
    deprecate(db, doc["id"])
    assert db.execute("SELECT COUNT(*) FROM knowledge_fts").fetchone()[0] == 0


@pytest.mark.parametrize("op", ["publish_draft_ok"])
def test_publish_from_draft_ok(db, op):
    doc = create_document(db, "retail_demo_1", "faq", "t", "c", _chunks(["c"]))
    publish(db, doc["id"])  # draft→published 合法


def test_illegal_transitions_rejected(db):
    doc = create_document(db, "retail_demo_1", "faq", "t", "c", _chunks(["c"]))
    with pytest.raises(IllegalTransition):
        deprecate(db, doc["id"])  # draft→deprecated 非法
    publish(db, doc["id"])
    with pytest.raises(IllegalTransition):
        publish(db, doc["id"])  # 同版本重复发布
    deprecate(db, doc["id"])
    with pytest.raises(IllegalTransition):
        publish(db, doc["id"])  # 废止后再发布
    with pytest.raises(IllegalTransition):
        deprecate(db, doc["id"])  # 废止后再废止


def test_update_version_on_deprecated_rejected(db):
    doc = create_document(db, "retail_demo_1", "faq", "t", "c", _chunks(["c"]))
    publish(db, doc["id"])
    deprecate(db, doc["id"])
    with pytest.raises(IllegalTransition):
        update_version(db, doc["id"], "新内容", "改", _chunks(["新内容"]))


def test_kb_id_monotonic_and_not_reused(db):
    ids = []
    for i in range(3):
        ids.append(create_document(db, "retail_demo_1", "faq", f"t{i}",
                                   f"c{i}", _chunks([f"c{i}"]))["id"])
    assert ids == ["KB-1-001", "KB-1-002", "KB-1-003"]
    deprecate_id = ids[-1]
    publish(db, deprecate_id)
    deprecate(db, deprecate_id)
    # 废止后新建文档序号不复用
    nxt = create_document(db, "retail_demo_1", "faq", "t4", "c4", _chunks(["c4"]))
    assert nxt["id"] == "KB-1-004"


def test_kb_id_tenant_number_isolation(db):
    d1 = create_document(db, "retail_demo_1", "faq", "t", "c", _chunks(["c"]))
    d2 = create_document(db, "retail_demo_2", "faq", "t", "c", _chunks(["c"]))
    assert d1["id"] == "KB-1-001"
    assert d2["id"] == "KB-2-001"


def test_create_rejects_bad_doc_type_and_empty(db):
    with pytest.raises(ValueError):
        create_document(db, "retail_demo_1", "news", "t", "c", _chunks(["c"]))
    with pytest.raises(ValueError):
        create_document(db, "retail_demo_1", "faq", "", "c", _chunks(["c"]))
    with pytest.raises(ValueError):
        create_document(db, "retail_demo_1", "faq", "t", "", _chunks([""]))


def test_fts_stores_tokenized_text(db):
    """jieba 预分词（ADR-004 ①b）：FTS text 列存空格拼接分词。"""
    doc = create_document(db, "retail_demo_1", "faq", "物流时效",
                          "常规快递两天到", _chunks(["常规快递两天到"]))
    publish(db, doc["id"])
    (text,) = db.execute("SELECT text FROM knowledge_fts").fetchone()
    assert " " in text  # 已分词（默认 tokenizer 以空格切 term）
