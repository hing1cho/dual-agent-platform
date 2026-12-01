"""检索增强（opt-in）：向量召回 + 混合排序，零新增依赖。

启用条件：EMBED_API_BASE + EMBED_API_KEY + EMBED_MODEL 三环境变量齐备；
缺省时 hybrid_search() 退化为纯 FTS5（既有行为逐字不变，测试零影响）。

向量存 SQLite BLOB（struct 打包 float32）；相似度纯 Python（零 numpy）。
ADR-004 阶梯②触发条件见 docs/adr/ADR-004-检索栈.md 的 opt-in 补充。
"""
from base.retrieval.hybrid import (  # noqa: F401
    EMBED_DDL,
    embedding_enabled,
    ensure_embed_schema,
    embed_texts,
    pack_vector,
    unpack_vector,
    cosine,
    hybrid_search,
)

__all__ = [
    "EMBED_DDL", "embedding_enabled", "ensure_embed_schema", "embed_texts",
    "pack_vector", "unpack_vector", "cosine", "hybrid_search",
]
