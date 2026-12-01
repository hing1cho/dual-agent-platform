"""混合检索：FTS5 关键词召回（既有）+ embedding 语义召回（opt-in）。

设计纪律：
- 零新增依赖：litellm 已在白名单；向量存 SQLite BLOB；余弦纯 Python；
- 缺省降级：三环境变量不齐 → embedding_enabled()=False → 走纯 FTS5；
- 租户隔离：向量表按 tenant_id 约束；引用 7 键形状与 base.knowledge.search 一致；
- 语料规模小（44+12 分片）→ 全表扫描余弦可接受，不引入向量库。

环境变量：
  EMBED_API_BASE    OpenAI 兼容端点（如 https://open.bigmodel.cn/api/paas/v4）
  EMBED_API_KEY     该端点 key（不落库、不进日志）
  EMBED_MODEL       模型名（默认 embedding-3；智谱/硅基流动/百炼均可）
"""
import os
import struct

from base.knowledge.search import search as fts_search

EMBED_DDL = """
CREATE TABLE IF NOT EXISTS chunk_embeddings(
  tenant_id TEXT, doc_id TEXT, version TEXT, seq INTEGER,
  vector BLOB, model TEXT, created_at TEXT, synthetic INTEGER,
  PRIMARY KEY(tenant_id, doc_id, version, seq));
"""

DEFAULT_MODEL = "embedding-3"
DEFAULT_K = 5
SEMANTIC_WEIGHT = 1.0  # 余弦相似度（越大越相关）；FTS bm25 越小越相关，排序分别处理


def embedding_enabled() -> bool:
    """三配置齐备才启用向量召回；缺任一 → 纯 FTS5 降级。"""
    return all(os.environ.get(k) for k in
               ("EMBED_API_BASE", "EMBED_API_KEY", "EMBED_MODEL"))


def ensure_embed_schema(db) -> None:
    db.execute(EMBED_DDL)


def pack_vector(values) -> bytes:
    """float 序列 → float32 BLOB（小端，定长；零 numpy）。"""
    return struct.pack(f"<{len(values)}f", *[float(v) for v in values])


def unpack_vector(blob: bytes):
    n = len(blob) // 4
    return struct.unpack(f"<{n}f", blob)


def cosine(a, b) -> float:
    """纯 Python 余弦相似度；零向量/异常 → 0.0（不抛，保检索链路稳定）。"""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def embed_texts(texts: list) -> list:
    """经 litellm 调 OpenAI 兼容 embedding 端点；失败抛异常由调用方降级。
    key/端点只从环境变量读，不入日志、不入库。"""
    import litellm
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    kwargs = dict(
        model=f"openai/{os.environ.get('EMBED_MODEL', DEFAULT_MODEL)}",
        input=texts,
        api_base=os.environ["EMBED_API_BASE"],
        api_key=os.environ["EMBED_API_KEY"])
    # 沙箱出站经代理、缺本地 CA 时与 gateway 同款权宜之计：仅部署脚本显式
    # DEMO_MODEL_INSECURE_SSL=1 时跳过校验；本地/生产默认严格，故障由调用方降级纯 FTS。
    if os.environ.get("DEMO_MODEL_INSECURE_SSL") == "1":
        kwargs["ssl_verify"] = False
    resp = litellm.embedding(**kwargs)
    return [d["embedding"] for d in resp["data"]]


def _chunks(db, tenant_id: str) -> list:
    """取该租户全部已发布分片（含 7 键结构）——小语料全表扫描前提。"""
    return db.execute(
        "SELECT d.id, d.title, c.version, c.seq, c.text,"
        " c.injection_flag, c.pii_flag"
        " FROM knowledge_chunks c"
        " JOIN knowledge_docs d ON d.id=c.doc_id AND c.version=d.current_version"
        " WHERE d.tenant_id=? AND d.status='published'"
        " ORDER BY d.id, c.seq", (tenant_id,)).fetchall()


def index_chunks(db, tenant_id: str) -> int:
    """把全部已发布分片向量化并入库（幂等）；返回索引条数。
    仅 embedding_enabled() 时有效，否则返回 0。"""
    if not embedding_enabled():
        return 0
    ensure_embed_schema(db)
    rows = _chunks(db, tenant_id)
    if not rows:
        return 0
    vecs = embed_texts([r[4] for r in rows])
    model = os.environ.get("EMBED_MODEL", DEFAULT_MODEL)
    for r, v in zip(rows, vecs):
        db.execute(
            "INSERT OR REPLACE INTO chunk_embeddings"
            "(tenant_id, doc_id, version, seq, vector, model, created_at, synthetic)"
            " VALUES(?,?,?,?,?,?,datetime('now'),1)",
            (tenant_id, r[0], r[2], r[3], pack_vector(v), model))
    db.commit()
    return len(rows)


def hybrid_search(db, query: str, tenant_id: str, k: int = DEFAULT_K) -> list:
    """混合召回：FTS5（关键词）+ 向量（语义），按分数合并去重。
    向量侧失败（端点故障/格式异常）自动降级纯 FTS，不破坏主链路。

    返回形状与 base.knowledge.search.search() 一致（7 键 + score），
    score 语义统一为「越大越相关」由调用方按需解释；默认仍按 FTS 顺序优先。
    """
    fts_hits = fts_search(db, query, k=k)
    if not embedding_enabled():
        return fts_hits
    try:
        ensure_embed_schema(db)
        qv = embed_texts([query])[0]
        rows = db.execute(
            "SELECT doc_id, version, seq, vector FROM chunk_embeddings"
            " WHERE tenant_id=?", (tenant_id,)).fetchall()
        if not rows:
            return fts_hits
        scored = []
        for r in rows:
            sim = cosine(qv, unpack_vector(r[3]))
            if sim > 0:
                scored.append((sim, r[0], r[1], r[2]))
        scored.sort(key=lambda x: (-x[0], x[1], x[2]))
        seen = {(h["doc_id"], h["version"], h["seq"]) for h in fts_hits}
        for sim, doc_id, version, seq in scored[:k]:
            if (doc_id, version, seq) in seen:
                continue
            row = db.execute(
                "SELECT d.title, c.text, c.injection_flag, c.pii_flag"
                " FROM knowledge_chunks c"
                " JOIN knowledge_docs d ON d.id=c.doc_id AND c.version=d.current_version"
                " WHERE d.tenant_id=? AND c.doc_id=? AND c.version=? AND c.seq=?",
                (tenant_id, doc_id, version, seq)).fetchone()
            if row:
                fts_hits.append({"doc_id": doc_id, "doc_title": row[0],
                                 "version": version, "seq": seq, "text": row[1],
                                 "injection_flag": row[2], "pii_flag": row[3],
                                 "score": sim})
            if len(fts_hits) >= k:
                break
    except Exception:
        return fts_hits  # 向量侧任何故障 → 降级既有 FTS 结果
    return fts_hits[:k]
