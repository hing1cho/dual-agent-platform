"""A 行业解析层（FR-A02，specs/a-m2-knowledge S2/design §2；pdfplumber 单引擎）。

parse_pdf(path) → {"fields": {...}, "sources": {...}, "text_layer": bool}；字段集
七项（零件号/名称/版本/工序路线/材料/数量/效期止）。抽取=docs/solutions/0002
三件套（行锚定+标题排除+表格换行取值）；版式自适应：KV 行匹配未命中字段走
表格抽取路径（列头定位+同行/换行取值），两路径都不命中=字段缺失（不猜值，
非空串非默认值）。文本层缺失（扫描件形态，无文本可抽）=text_layer=False，
不抛异常不猜值（影像走人工补录链路，ADR-003）。效期止=ISO 日期校验
（date.fromisoformat 失败=缺失+warn，不抛）。零网络调用（check_network 域合规）。
"""
import re
import sys
from datetime import date

import pdfplumber

FIELDS = ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]

# 行锚定（0002 三件套之一）：字段键必须出现在行首并紧跟冒号
_KV_LINE_RE = re.compile(
    r"^(零件号|名称|版本|工序路线|材料|数量|效期止)[：:]\s*(.*)$")

# 标题行排除清单（0002 三件套之二）：中文标题与字段名高度重叠（0002 根因）
_TITLE_MARKERS = ["机加工工艺卡", "零件图纸", "询价单", "合成演示数据",
                  "不代表任何真实"]


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def _is_title(line: str) -> bool:
    return any(m in line for m in _TITLE_MARKERS)


def _valid_iso(value: str) -> bool:
    try:
        date.fromisoformat(_norm(value))
        return True
    except ValueError:
        return False


def _find_line(pages_text, page_no: int, key: str) -> int:
    """sources.line=该页文本层中字段键首次出现行（1 基）；未出现=0（诚实缺省）。"""
    for p_no, text in pages_text:
        if p_no != page_no:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            if key in line:
                return line_no
    return 0


def _record(key: str, value: str, page_no: int, pages_text,
            fields: dict, sources: dict, line_no=None) -> None:
    fields[key] = _norm(value)
    if line_no is None:  # 表格路径：键在该页文本层首次出现行；未出现=0（诚实缺省）
        line_no = _find_line(pages_text, page_no, key)
    sources[key] = {"page": page_no, "line": line_no}


def _check_valid_to(key: str, value: str) -> bool:
    """效期止 ISO 校验（design §2）：失败=缺失+warn，不抛。"""
    if key == "效期止" and _norm(value) and not _valid_iso(value):
        print(f"warn: 效期止 非 ISO 日期，按缺失处理（不猜值）: {value!r}",
              file=sys.stderr)
        return False
    return True


def _extract_from_table(table, page_no: int, pages_text,
                        fields: dict, sources: dict) -> None:
    """表格抽取（0002 三件套之三：列头定位+同行/换行取值）。两形态：
    A=列头行（判据=行内 ≥2 个字段键，防单键键值行误判）+值行（换行取值）；
    B=键|值 行（同行取值，值空时向下取值列）——两形态顺序执行不互斥
    （图纸版式=列头网格+工序路线跨列行常被识别为同一表）。"""
    header = [_norm(c) for c in (table[0] or [])]
    header_keys = [h for h in header if h in FIELDS]
    if len(header_keys) >= 2 and len(table) > 1:
        # 形态 A：列头行 + 值行（换行取值）
        for j, h in enumerate(header):
            if h in FIELDS and h not in fields:
                val = table[1][j] if j < len(table[1]) else ""
                if _norm(val) and _check_valid_to(h, val):
                    _record(h, val, page_no, pages_text, fields, sources)
    # 形态 B：键|值 行（同行取值=行内首个非空单元格——跨列行值列位置不固定；
    # 行内全空=换行取值，向下找键列空+值列非空的行）
    for r_idx, row in enumerate(table):
        if not row:
            continue
        key = _norm(row[0])
        if key not in FIELDS or key in fields:
            continue
        val = ""
        for cell in row[1:]:
            if _norm(cell):
                val = cell
                break
        if not _norm(val):
            for below in table[r_idx + 1:]:
                if below and not _norm(below[0]):
                    cells = [c for c in below[1:] if _norm(c)]
                    if cells:
                        val = cells[0]
                        break
        if _norm(val) and _check_valid_to(key, val):
            _record(key, val, page_no, pages_text, fields, sources)


def parse_pdf(path) -> dict:
    """S2：解析工艺卡/图纸 PDF。文本层缺失 → text_layer=False（不抛不编造）；
    SEC1 T09（探针⑭）：损坏/非 PDF 文件 → 捕获异常返回 text_layer=False+
    error="corrupt"（调用层 422 逐字段缺失报告，不抛不猜——S2 语义延伸）。"""
    try:
        with pdfplumber.open(str(path)) as pdf:
            pages_text = [(i + 1, page.extract_text() or "")
                          for i, page in enumerate(pdf.pages)]
            pages_tables = [(i + 1, page.extract_tables() or [])
                            for i, page in enumerate(pdf.pages)]
    except Exception as e:  # noqa: BLE001 —— 损坏文件形态归一（不抛不编造）
        print(f"warn: PDF 解析失败（损坏或非 PDF，不猜值）: {type(e).__name__}",
              file=sys.stderr)
        return {"fields": {}, "sources": {}, "text_layer": False,
                "error": "corrupt"}
    full_text = "\n".join(t for _, t in pages_text)
    if not full_text.strip():
        return {"fields": {}, "sources": {}, "text_layer": False}
    fields, sources = {}, {}
    # 路径一：KV 行锚定（标题行排除；页序=来源页）
    for page_no, text in pages_text:
        for line_no, line in enumerate(text.splitlines(), 1):
            if _is_title(line):
                continue
            m = _KV_LINE_RE.match(line.strip())
            if not m:
                continue
            key, value = m.group(1), m.group(2)
            if _norm(value) and key not in fields and _check_valid_to(key, value):
                # sources.line=实际抽取行（非键首次出现行——0002 标题排除后仍须指向真值行）
                _record(key, value, page_no, pages_text, fields, sources,
                        line_no=line_no)
    # 路径二：表格抽取（仅补 KV 未命中字段——版式自适应，design §2）
    if any(k not in fields for k in FIELDS):
        for page_no, tables in pages_tables:
            for table in tables:
                _extract_from_table(table, page_no, pages_text, fields, sources)
    return {"fields": fields, "sources": sources, "text_layer": True}
