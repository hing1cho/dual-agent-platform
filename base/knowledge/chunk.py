"""分块器与打标（F-03/F-05，B-S5 design §3/§4）。

FAQ 按 Q/A 对分块（每条 FAQ=1 chunk，text=`Q: …\nA: …`）；
政策按条款分块（正则按 `第N条` 行优先，其次空行切分；切分行为由
tests/test_chunk.py 冻结，改动=口径变更）。
打标：注入模式扫描（patterns.scan_injection）→ injection_flag；
PII 探测（mask.detect_pii）→ pii_flag。标记不阻断入库（S8）。
"""
import re

from base.security.mask import detect_pii
from base.security.patterns import scan_injection

_CLAUSE_RE = re.compile(r"^(第[一二三四五六七八九十百千\d]+条)\s*", re.M)


def chunk_content(doc_type: str, title: str, content: str) -> list:
    """入库分块 + 模式扫描打标（S2/S7/S8）。空内容拒绝（调用层 422）。"""
    if not content or not content.strip():
        raise ValueError("content 不能为空")
    if doc_type == "faq":
        texts = [content.strip()]
    elif doc_type == "policy":
        texts = _split_policy(content)
    else:
        raise ValueError(f"doc_type 非枚举: {doc_type}")
    chunks = []
    for i, text in enumerate(texts):
        chunks.append({
            "seq": i + 1,
            "text": text,
            "injection_flag": 1 if scan_injection(text) else 0,
            "pii_flag": 1 if detect_pii(text) else 0,
        })
    return chunks


def _split_policy(content: str) -> list:
    """政策切分：优先按 `第N条` 行；无条款标记时按空行切分（冻结行为）。"""
    text = content.strip()
    if _CLAUSE_RE.search(text):
        matches = list(_CLAUSE_RE.finditer(text))
        parts = []
        for i, m in enumerate(matches):
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            part = text[start:end].strip()
            if part:
                parts.append(part)
        return parts
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
