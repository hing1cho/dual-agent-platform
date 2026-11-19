"""知识存储与版本链（F-03，B-S5 design §1 逐字）。

三表 + FTS 虚表 DDL；状态机纯函数；FTS 重建/移除挂点。
状态机（specs.md S2）：draft→published（publish）/ published→draft（PUT 新版本）/
published→deprecated（deprecate）；draft→deprecated、deprecated→publish、
同版本重复发布、废止后再发布/再废止、废止后改版 = IllegalTransition。
索引策略（S3 实现核心）：knowledge_fts 仅含"当前 published 版本"的 chunks；
publish=同步重建（DELETE 全表+INSERT）；deprecate=即刻移除；draft 永不入索引。
RETRIEVAL_IMPL 分词=jieba 预分词空格拼接（ADR-004 ①b，2026-11-15 provisional）；
jieba=MIT，进依赖白名单（CHANGE-PLAN-B5-ADJ-v1 C05）。
分块由调用方传入（chunk 模块在 API 层接入，T07），store 只负责存储与挂点。
v1.1.0（CHANGE-PLAN-A2-BASE-v1，2026-11-19 用户批准）：knowledge_chunks 加
`metadata TEXT DEFAULT NULL` 列（JSON 槽位，行业 chunk 元数据承载——只加字段）；
chunk 入库点对含 `metadata` 键的 chunk dict JSON 序列化透传（非 dict/缺省=NULL），
B 调用点逐字不变零影响。
"""
import datetime
import hashlib
import json
import re

import jieba  # ADR-004 冻结结论：SQLite FTS5 + jieba 预分词（MIT，依赖白名单内）

SCHEMA = """
CREATE TABLE IF NOT EXISTS knowledge_docs(
  id TEXT PRIMARY KEY, tenant_id TEXT, doc_type TEXT,
  title TEXT, status TEXT,
  current_version INTEGER, content_hash TEXT,
  synthetic INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS knowledge_versions(
  doc_id TEXT, version INTEGER, content TEXT, status TEXT,
  change_note TEXT, changed_at TEXT,
  PRIMARY KEY(doc_id, version));
CREATE TABLE IF NOT EXISTS knowledge_chunks(
  chunk_id TEXT PRIMARY KEY, doc_id TEXT, version INTEGER, seq INTEGER,
  text TEXT, injection_flag INTEGER DEFAULT 0, pii_flag INTEGER DEFAULT 0,
  metadata TEXT DEFAULT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(text, chunk_id UNINDEXED);
"""

LEGAL = {"faq", "policy",
         "process_card"}  # v1.1.0（D-T06-1）：A M2 行业工艺卡类型加枚举值——只增不减
# （B 侧 faq/policy 行为零改动；授权=specs/a-m2-knowledge S5 逐字（用户 2026-11-19
# 批准）+0007 判定式（同类先例∧只增不减∧一行可回滚∧RETURN 申报）；B 路由自有
# 字面校验不变=B 域不收 process_card，隔离保持）


class IllegalTransition(Exception):
    """非法状态迁移（specs.md S2；API 层映射 422 E_VALIDATION）。"""


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)


def content_hash(content: str) -> str:
    """sha256(content)[:16]（S2 逐字）。"""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def tokenize(text: str) -> str:
    """jieba 预分词 → 空格拼接（ADR-004 ①b；FTS5 默认 tokenizer）。"""
    return " ".join(w for w in jieba.cut(text) if w.strip())


def _now(now) -> str:
    """时钟注入（契约 §3）：默认本地时间，评测/测试传固定值。"""
    return now or datetime.datetime.now().isoformat(timespec="seconds")


def next_doc_id(conn, tenant_id: str) -> str:
    """KB-<租户号>-<3 位序>（契约 §1 C04）；序号只增不复用（废止/弃用不回收）。"""
    n = re.search(r"(\d+)$", tenant_id)
    tenant_no = n.group(1) if n else "0"
    row = conn.execute(
        "SELECT MAX(CAST(SUBSTR(id, -3) AS INTEGER)) FROM knowledge_docs "
        "WHERE tenant_id=?", (tenant_id,)).fetchone()
    seq = (row[0] or 0) + 1
    return f"KB-{tenant_no}-{seq:03d}"


def _chunk_metadata(c) -> str:
    """v1.1.0（CHANGE-PLAN-A2-BASE-v1）：chunk dict 的 metadata 键 JSON 序列化；
    非 dict/缺省=None（B 调用点不传 metadata → 入库 NULL，零影响）。"""
    md = c.get("metadata")
    if isinstance(md, dict):
        return json.dumps(md, ensure_ascii=False, sort_keys=True)
    return None


def _insert_chunks(conn, doc_id: str, version: int, chunks) -> None:
    conn.executemany(
        "INSERT INTO knowledge_chunks(chunk_id, doc_id, version, seq, text,"
        " injection_flag, pii_flag, metadata) VALUES(?,?,?,?,?,?,?,?)",
        [(f"{doc_id}-v{version}-{c['seq']:03d}", doc_id, version, c["seq"],
          c["text"], int(c.get("injection_flag", 0)), int(c.get("pii_flag", 0)),
          _chunk_metadata(c))
         for c in chunks])


def _rebuild_fts(conn) -> None:
    """publish 挂点：DELETE 全表 + 仅 INSERT 当前 published 版本的 chunks（design §1）。"""
    conn.execute("DELETE FROM knowledge_fts")
    rows = conn.execute(
        "SELECT c.chunk_id, c.text FROM knowledge_chunks c "
        "JOIN knowledge_docs d ON d.id=c.doc_id AND c.version=d.current_version "
        "WHERE d.status='published'").fetchall()
    conn.executemany("INSERT INTO knowledge_fts(text, chunk_id) VALUES(?,?)",
                     [(tokenize(text), cid) for cid, text in rows])


def _remove_doc_fts(conn, doc_id: str) -> None:
    """deprecate 挂点：该文档 chunks 即刻移出索引（废止零召回）。"""
    conn.execute("DELETE FROM knowledge_fts WHERE chunk_id IN "
                 "(SELECT chunk_id FROM knowledge_chunks WHERE doc_id=?)", (doc_id,))


def _get(conn, doc_id: str):
    row = conn.execute(
        "SELECT id, tenant_id, doc_type, title, status, current_version, content_hash,"
        " created_at, updated_at FROM knowledge_docs WHERE id=?", (doc_id,)).fetchone()
    if row is None:
        raise KeyError(doc_id)
    return {"id": row[0], "tenant_id": row[1], "doc_type": row[2], "title": row[3],
            "status": row[4], "version": row[5], "content_hash": row[6],
            "created_at": row[7], "updated_at": row[8]}


def get_document(conn, doc_id: str) -> dict:
    return _get(conn, doc_id)


def create_document(conn, tenant_id: str, doc_type: str, title: str, content: str,
                    chunks, now=None) -> dict:
    """S2：入库即 draft v1（分块由调用方完成并传入；打标随 chunk 模块）。"""
    if doc_type not in LEGAL:
        raise ValueError(f"doc_type 非枚举: {doc_type}")
    if not title or not title.strip():
        raise ValueError("title 不能为空")
    if not content or not content.strip():
        raise ValueError("content 不能为空")
    if not chunks:
        raise ValueError("chunks 不能为空")
    ts = _now(now)
    doc_id = next_doc_id(conn, tenant_id)
    conn.execute(
        "INSERT INTO knowledge_docs(id, tenant_id, doc_type, title, status,"
        " current_version, content_hash, synthetic, created_at, updated_at)"
        " VALUES(?,?,?,?, 'draft', 1, ?, 1, ?, ?)",
        (doc_id, tenant_id, doc_type, title, content_hash(content), ts, ts))
    conn.execute(
        "INSERT INTO knowledge_versions(doc_id, version, content, status, change_note,"
        " changed_at) VALUES(?,1,?, 'draft', ?, ?)",
        (doc_id, content, "初始导入", ts))
    _insert_chunks(conn, doc_id, 1, chunks)
    conn.commit()
    return _get(conn, doc_id)


def update_version(conn, doc_id: str, content: str, change_note: str, chunks,
                   now=None) -> dict:
    """S2：version+1、旧版本行保留、status 回 draft（废止后改版非法）。"""
    doc = _get(conn, doc_id)
    if doc["status"] == "deprecated":
        raise IllegalTransition("deprecated 后不可改版")
    if not content or not content.strip():
        raise ValueError("content 不能为空")
    if not chunks:
        raise ValueError("chunks 不能为空")
    ts = _now(now)
    new_version = doc["version"] + 1
    conn.execute(
        "INSERT INTO knowledge_versions(doc_id, version, content, status, change_note,"
        " changed_at) VALUES(?,?,?, 'draft', ?, ?)",
        (doc_id, new_version, content, change_note or "", ts))
    _insert_chunks(conn, doc_id, new_version, chunks)
    conn.execute(
        "UPDATE knowledge_docs SET status='draft', current_version=?, content_hash=?,"
        " updated_at=? WHERE id=?",
        (new_version, content_hash(content), ts, doc_id))
    conn.commit()
    return _get(conn, doc_id)


def publish(conn, doc_id: str, now=None) -> dict:
    """S2：draft→published + 同步重建 FTS（仅当前 published 版本 chunks 入索引）。"""
    doc = _get(conn, doc_id)
    if doc["status"] != "draft":
        raise IllegalTransition(f"{doc['status']} 状态不可发布")
    conn.execute("UPDATE knowledge_docs SET status='published', updated_at=?"
                 " WHERE id=?", (_now(now), doc_id))
    _rebuild_fts(conn)
    conn.commit()
    return _get(conn, doc_id)


def deprecate(conn, doc_id: str, now=None) -> dict:
    """S2：published→deprecated + chunks 即刻移出索引（废止零召回）。"""
    doc = _get(conn, doc_id)
    if doc["status"] != "published":
        raise IllegalTransition(f"{doc['status']} 状态不可废止（须先发布）")
    conn.execute("UPDATE knowledge_docs SET status='deprecated', updated_at=?"
                 " WHERE id=?", (_now(now), doc_id))
    _remove_doc_fts(conn, doc_id)
    conn.commit()
    return _get(conn, doc_id)
