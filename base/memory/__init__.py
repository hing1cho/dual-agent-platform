"""长期记忆机制层（opt-in）：跨会话事实沉淀，与短期 window 分层。

设计纪律（与 judge 护栏 3 一致）：
- 记忆只注入生成段（model_generate 的 history），绝不进入判定 text；
- 抽取用确定性规则（零模型调用）——金额永不经过模型（F-05 红线同款）；
- 租户隔离：fact 按 tenant_id 约束，跨租户不可见。
"""
from base.memory.facts import (  # noqa: F401
    FACTS_DDL,
    ensure_facts_schema,
    extract_facts,
    upsert_facts,
    load_facts,
    format_facts_for_window,
)

__all__ = [
    "FACTS_DDL", "ensure_facts_schema", "extract_facts",
    "upsert_facts", "load_facts", "format_facts_for_window",
]
