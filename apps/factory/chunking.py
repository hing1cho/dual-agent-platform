"""A 行业分块器（FR-A02 增量，specs/a-m2-knowledge S5/design §3）。

chunk_process_card(doc) → list[chunk]：工艺卡按**工序段**切分（工序路线解析出的
有序工序，每工序一段=「工序名+参数行」文本块）；chunk dict 含 seq/text/
injection_flag（复用 base.security 扫描）/pii_flag（同 base 打标语义）+
**metadata**（part_no/name/version/process/valid_to——零件号/名称/版本/工序/
效期止，缺省字段如实缺省=无该键）。正文无该工序段文本 → chunk text=工序名本身
（不猜值不编造）。doc 形状：{"title", "content", "fields"}（fields=解析产物或
JSON 直存的 7 字段，工序路线必有）。
"""
import re

from base.security.mask import detect_pii
from base.security.patterns import scan_injection

_ROUTE_SPLIT_RE = re.compile(r"→|->|、")
_SECTION_BRACKETS_RE = re.compile(r"[【\[]([^】\]]+)[】\]]")


def parse_route(route: str) -> list:
    """工序路线 → 有序工序名列表（→/->/、分隔；去空白；空=空列表）。"""
    if not route or not str(route).strip():
        return []
    return [p.strip() for p in _ROUTE_SPLIT_RE.split(str(route)) if p.strip()]


def _section_text(content: str, process: str, processes: list) -> str:
    """提取某工序的正文段：自该工序段标记行（行首工序名或【工序名】）起，
    至下一工序段标记行（任意已解析工序名）止；未定位=空（调用方诚实缺省）。"""
    lines = content.splitlines()
    begin = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        m = _SECTION_BRACKETS_RE.match(stripped)
        header = m.group(1) if m else stripped
        if header.startswith(process):
            begin = i
            break
    if begin is None:
        return ""
    end = len(lines)
    for i in range(begin + 1, len(lines)):
        stripped = lines[i].strip()
        m = _SECTION_BRACKETS_RE.match(stripped)
        header = m.group(1) if m else stripped
        if any(header.startswith(p) for p in processes):
            end = i
            break
    return "\n".join(lines[begin:end]).strip()


def chunk_process_card(doc: dict) -> list:
    """S5：按工序段切分 + metadata 注入 + base.security 打标。"""
    fields = doc.get("fields") or {}
    route = parse_route(fields.get("工序路线", ""))
    if not route:
        raise ValueError("工序路线缺失或无法解析（工艺卡入库必填）")
    content = doc.get("content") or ""
    chunks = []
    for i, process in enumerate(route):
        section = _section_text(content, process, route)
        text = section if section else process  # 无段文本=工序名（不编造）
        metadata = {}
        if fields.get("零件号"):
            metadata["part_no"] = fields["零件号"]
        if fields.get("名称"):
            metadata["name"] = fields["名称"]
        if fields.get("版本"):
            metadata["version"] = fields["版本"]
        metadata["process"] = process
        if fields.get("效期止"):
            metadata["valid_to"] = fields["效期止"]
        chunks.append({
            "seq": i + 1,
            "text": text,
            "injection_flag": 1 if scan_injection(text) else 0,
            "pii_flag": 1 if detect_pii(text) else 0,
            "metadata": metadata,
        })
    return chunks
