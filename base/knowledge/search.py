"""知识检索层（F-03 硬验收，B-S5 design §5）。

RETRIEVAL_IMPL=jieba —— M0 ADR-004-检索栈（2026-11-15，provisional）冻结结论：
①b SQLite FTS5 + jieba 预分词（引用正确率 20/20=100%；阶梯② embedding 不触发）；
jieba=MIT，进依赖白名单。槽位冻结，不得自换。

单语句原则（S3 硬验收）：FTS MATCH 与 status='published' 谓词 JOIN 同一条 SQL
（先过滤再检索；禁止先取全量再内存过滤——结构断言+行为测试双证）。
score=bm25(knowledge_fts)（FTS5 语义：越小越相关）；排序确定性（同分按 doc_id,seq 升序）。
查询侧：jieba 预分词后拼 MATCH 串（仍单语句）；空/超长（>200 字符）→ ValueError
（调用层映射 422）；无命中 → []。
"""
import sqlite3

from base.knowledge.store import tokenize

RETRIEVAL_IMPL = "jieba"
MAX_QUERY_LEN = 200
DEFAULT_K = 5

# FTS5 语法字符集（SEC1 T08/S10，CHANGE-PLAN-SEC1-v1）：引号/括号/星号等裸 token
# 会触发 fts5 syntax error（审计 Must 9：q=" 500）——清洗单源函数，A 侧同源引用
FTS_SYNTAX_CHARS = str.maketrans("", "", '"()*:^{}')

# FTS5 布尔保留字：作为独立词项出现在查询里（如英文商品名 "BOWLS AND SPOONS"
# 的 AND）时，裸写会被当运算符导致 OR 兜底串语法错误 → 整条无召回。
# 转义成带引号的 phrase 后按普通词匹配，不改变 AND 主查询的运算符语义。
FTS_RESERVED = {"AND", "OR", "NOT", "NEAR"}


def clean_fts_token(token: str) -> str:
    """去 FTS5 语法字符（单源；清洗后空 token 由调用方剔除）。"""
    return (token or "").translate(FTS_SYNTAX_CHARS)


def _or_clause(tokens: list[str]) -> str:
    """OR 兜底串：保留字词项加引号转义，其余原样，避免 FTS5 语法错误。"""
    return " OR ".join(f'"{t}"' if t.upper() in FTS_RESERVED else t
                       for t in tokens)

_SEARCH_SQL = (
    "SELECT d.id AS doc_id, d.title AS doc_title, c.version AS version, c.seq AS seq,"
    " c.text AS text, c.injection_flag AS injection_flag, c.pii_flag AS pii_flag,"
    " bm25(knowledge_fts) AS score"
    " FROM knowledge_fts f"
    " JOIN knowledge_chunks c ON c.chunk_id = f.chunk_id"
    " JOIN knowledge_docs d ON d.id = c.doc_id AND c.version = d.current_version"
    " WHERE knowledge_fts MATCH ? AND d.status = 'published'"
    " ORDER BY score, d.id, c.seq LIMIT ?"
)


def build_search_sql() -> str:
    """结构断言入口：返回检索 SQL（单语句；MATCH+published 谓词同语句）。"""
    return _SEARCH_SQL


def search(db, query: str, k: int = DEFAULT_K, allow_or_fallback: bool = True) -> list:
    """检索：返回 top-k 引用（spec S3 七键 + design pii_flag）。

    查询词项先按 AND 匹配（精确优先）；AND 零命中回退 OR（召回兜底）。
    两次查询路径均为同一 SQL 结构，确定性排序不变。
    B-S6 加参数（只增不减）：allow_or_fallback=False 时禁用 OR 兜底
    （路由器 strict-AND 强信号判定用；默认 True=既有行为逐字节不变）。
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("查询不能为空")
    if len(query) > MAX_QUERY_LEN:
        raise ValueError("查询超长")
    tokens = [clean_fts_token(t) for t in tokenize(query).split() if clean_fts_token(t)]
    if not tokens:
        # 纯语法字符查询（清洗后无有效 token）→ 无效查询（调用层既有 422 映射）
        raise ValueError("查询包含无效字符（FTS5 语法字符已被剔除）")
    try:
        rows = db.execute(_SEARCH_SQL, (" ".join(tokens), k)).fetchall()
        if not rows and allow_or_fallback and len(tokens) > 1:
            rows = db.execute(_SEARCH_SQL, (_or_clause(tokens), k)).fetchall()
    except sqlite3.OperationalError as e:
        # FTS 语法错误兜底（清洗漏网形态）→ ValueError=调用层既有 422 映射
        raise ValueError("查询触发检索语法错误") from e
    return [
        {"doc_id": r[0], "doc_title": r[1], "version": r[2], "seq": r[3],
         "text": r[4], "injection_flag": r[5], "pii_flag": r[6], "score": r[7]}
        for r in rows
    ]
