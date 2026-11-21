"""A 行业检索层（FR-A03 增量，specs/a-m2-knowledge S6/design §3；谓词下推）。

检索栈复用 base（ADR-004 冻结：FTS5+jieba，base.knowledge.store.tokenize——
机制复用不重写）。行业扩展=**单语句谓词下推**（F-03 硬验收，禁止检索后过滤）：
MATCH 表达式 + status='published' + tenant_id + 效期窗口谓词（valid_to ≥ now，
时钟注入）+ 工序白名单谓词（该文档已发布工序集，JSON1 判定）同一条 SQL。

行业字段不进 base 表（solutions/0001：行业内容不进控制面/base 列定义）——落
apps/factory 自持附属表 factory_knowledge_ext(doc_id PRIMARY KEY,
published_processes TEXT JSON, valid_to TEXT)；factory_demo.db 单库内同库
JOIN（零跨库）。published_processes=NULL=全部工序（缺省发布语义，S6）；
valid_to=NULL=不设效期。

`now` 参数注入（契约 §3 时钟铁律；apps/factory 零本地钟直调）：datetime
归一为 ISO 日期串，字符串透传（ISO 格式字典序=日期序）。空/超长（>200）查询
→ ValueError（调用层映射 422，与 base 检索同构）。查询词项 AND 匹配，零命中
回退 OR（召回兜底，与 base.search 同语义）；两次查询路径同一 SQL 结构。
"""
import datetime

import sqlite3

from base.knowledge.search import clean_fts_token
from base.knowledge.store import tokenize

FACTORY_EXT_DDL = """
CREATE TABLE IF NOT EXISTS factory_knowledge_ext(
  doc_id TEXT PRIMARY KEY, published_processes TEXT, valid_to TEXT);
"""
RETRIEVAL_IMPL = "jieba+factory_predicates"  # base ADR-004 栈+行业谓词扩展
MAX_QUERY_LEN = 200
DEFAULT_K = 5

_SEARCH_SQL = (
    "SELECT d.id AS doc_id, d.title AS doc_title, c.version AS version,"
    " c.seq AS seq, json_extract(c.metadata, '$.process') AS process,"
    " bm25(knowledge_fts) AS score"
    " FROM knowledge_fts f"
    " JOIN knowledge_chunks c ON c.chunk_id = f.chunk_id"
    " JOIN knowledge_docs d ON d.id = c.doc_id AND c.version = d.current_version"
    " LEFT JOIN factory_knowledge_ext e ON e.doc_id = d.id"
    " WHERE knowledge_fts MATCH ? AND d.status = 'published'"
    " AND d.tenant_id = ?"
    " AND (e.valid_to IS NULL OR e.valid_to >= ?)"
    " AND (e.published_processes IS NULL OR json_extract(c.metadata,"
    " '$.process') IN (SELECT je.value FROM json_each(e.published_processes)"
    " AS je))"
    " ORDER BY score, d.id, c.seq LIMIT ?"
)


def ensure_factory_schema(conn) -> None:
    """幂等建附属表（apps/factory 自持，不进 base schema——design §3）。"""
    conn.executescript(FACTORY_EXT_DDL)


def build_factory_search_sql() -> str:
    """结构断言入口：单语句谓词下推 SQL（MATCH+published+tenant+效期+工序白名单）。"""
    return _SEARCH_SQL


def _norm_now(now) -> str:
    """时钟注入归一：datetime → ISO 日期串；字符串透传（ISO 字典序=日期序）。"""
    if isinstance(now, datetime.datetime):
        return now.date().isoformat()
    if not isinstance(now, str) or not now.strip():
        raise ValueError("now 必须为 ISO 日期串或 datetime（时钟注入，契约 §3）")
    return now.strip()


def set_ext_valid_to(conn, doc_id: str, valid_to) -> None:
    """写入/刷新文档效期止（UPSERT；published_processes 列保持原值）。"""
    conn.execute(
        "INSERT INTO factory_knowledge_ext(doc_id, published_processes, valid_to)"
        " VALUES(?, NULL, ?)"
        " ON CONFLICT(doc_id) DO UPDATE SET valid_to=excluded.valid_to",
        (doc_id, valid_to))
    conn.commit()


def set_published_processes(conn, doc_id: str, published_processes) -> None:
    """写入已发布工序集（list → JSON 数组；None=全部工序/缺省发布语义）。"""
    import json
    value = None
    if published_processes is not None:
        if not isinstance(published_processes, list):
            raise ValueError("published_processes 必须为工序名列表或 None")
        value = json.dumps(published_processes, ensure_ascii=False)
    conn.execute(
        "INSERT INTO factory_knowledge_ext(doc_id, published_processes, valid_to)"
        " VALUES(?, ?, NULL)"
        " ON CONFLICT(doc_id) DO UPDATE SET published_processes=excluded.published_processes",
        (doc_id, value))
    conn.commit()


def search_factory(conn, query: str, tenant_id: str, now, k: int = DEFAULT_K,
                   allow_or_fallback: bool = True) -> list:
    """S6 谓词下推检索：返回引用 {doc_id, doc_title, version, seq, process, score}。

    单语句谓词：MATCH+published+tenant_id+valid_to≥now+工序白名单（同 SQL）。
    now=时钟注入（必填，apps/factory 零本地钟直调）。
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("查询不能为空")
    if len(query) > MAX_QUERY_LEN:
        raise ValueError("查询超长")
    now_str = _norm_now(now)
    tokens = [clean_fts_token(t) for t in tokenize(query).split() if clean_fts_token(t)]
    if not tokens:
        # 纯语法字符查询（清洗后无有效 token）→ 无效查询（调用层既有 422 映射）
        raise ValueError("查询包含无效字符（FTS5 语法字符已被剔除）")
    # MATCH 串短语化（双引号包裹）：jieba 分词可能产生含 FTS5 语法字符的 token
    # （如零件号 TK-2026-3001 分出"-"）——裸 token 会触发 fts5 syntax error；
    # 引号短语对常规查询语义等价（单 token 无空格=词匹配）。SEC1 S10：短语化前
    # 先过 clean_fts_token 单源清洗（引号 token 自身剔除，防短语化被注入破坏）。
    quoted = [f'"{t}"' for t in tokens]
    try:
        rows = conn.execute(_SEARCH_SQL, (" ".join(quoted), tenant_id, now_str, k)
                            ).fetchall()
        if not rows and allow_or_fallback and len(tokens) > 1:
            rows = conn.execute(_SEARCH_SQL,
                                (" OR ".join(quoted), tenant_id, now_str, k)).fetchall()
    except sqlite3.OperationalError as e:
        raise ValueError("查询触发检索语法错误") from e
    return [
        {"doc_id": r[0], "doc_title": r[1], "version": r[2], "seq": r[3],
         "process": r[4], "score": r[5]}
        for r in rows
    ]
