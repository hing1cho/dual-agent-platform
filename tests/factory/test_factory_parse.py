"""T04 解析层测试（specs/a-m2-knowledge S2/design §2；TDD 先写先红）。

fixture=reportlab 现生成最小 PDF（tmp_path，invariant=1；STSong-Light 同
gen_factory_parse_samples 配方）：分版式字段/0002 三件套（标题排除+表格换行取值）/
sources 溯源（page+line）/text_layer=False 分支（扫描件形态代理）/不猜值/
效期止 ISO 校验。
"""
import os
import sys

import pdfplumber
import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
from apps.factory.parse import FIELDS, parse_pdf  # noqa: E402

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))


def _write_pdf(tmp_path, name, draw):
    path = tmp_path / name
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    draw(c, *A4)
    c.save()
    return path


def _d_kv(c, w, h):
    c.setFont("STSong-Light", 11)
    y = h - 80
    for line in ["零件号：TK-2026-9001", "名称：测试法兰", "材料：45钢",
                 "效期止：2027-03-15"]:
        c.drawString(60, y, line)
        y -= 24


def _d_table(c, w, h):
    """两列键值网格（同行取值路径；数量行值列空+下一行值=换行取值路径）。"""
    c.setFont("STSong-Light", 11)
    rows = [("零件号", "TK-2026-9002"), ("名称", "测试轴套"),
            ("数量", ""), ("", "88件")]
    y_top = h - 110
    row_h = 26
    for x in (55, 180, 420):
        c.line(x, y_top, x, y_top - row_h * len(rows))
    for i in range(len(rows) + 1):
        c.line(55, y_top - row_h * i, 420, y_top - row_h * i)
    for i, (k, v) in enumerate(rows):
        y = y_top - row_h * i - 18
        c.drawString(62, y, k)
        c.drawString(188, y, v)


def _d_drawing(c, w, h):
    """列头网格（换行取值路径）+工序路线跨列行（同行取值路径）。"""
    c.setFont("STSong-Light", 9)
    header = ["零件号", "名称", "版本", "材料", "数量", "效期止"]
    values = ["TK-2026-9003", "测试壳体", "B", "HT200", "120件", "2027-09-01"]
    y_top = h - 100
    row_h = 30
    col_w = (w - 110) / 6
    edges = [55 + col_w * j for j in range(7)]
    edges[-1] = w - 55
    for x in edges:
        c.line(x, y_top, x, y_top - 2 * row_h)
    for y in (y_top, y_top - row_h, y_top - 2 * row_h):
        c.line(55, y, w - 55, y)
    for j, k in enumerate(header):
        c.drawString(edges[j] + 6, y_top - row_h + 8, k)
    for j, v in enumerate(values):
        c.drawString(edges[j] + 6, y_top - 2 * row_h + 8, v)
    y_top2 = y_top - 2 * row_h
    for x in (55, 155, w - 55):
        c.line(x, y_top2, x, y_top2 - row_h)
    c.line(55, y_top2 - row_h, w - 55, y_top2 - row_h)
    c.drawString(62, y_top2 - row_h + 8, "工序路线")
    c.drawString(162, y_top2 - row_h + 8, "下料→车削→检验")


def _d_title_trap(c, w, h):
    """0002 标题排除：页首标题行含字段键形态（名称：机加工工艺卡…），合法名称行在后。"""
    c.setFont("STSong-Light", 11)
    c.drawString(60, h - 80, "名称：机加工工艺卡（合成演示数据）")
    c.drawString(60, h - 104, "零件号：TK-2026-9004")
    c.drawString(60, h - 128, "名称：合格法兰")


def _d_non_iso(c, w, h):
    c.setFont("STSong-Light", 11)
    c.drawString(60, h - 80, "零件号：TK-2026-9005")
    c.drawString(60, h - 104, "效期止：2027年3月15日")


def _d_blank(c, w, h):
    c.rect(50, 50, 200, 200)  # 纯图形无文本（扫描件形态代理）


def test_fields_constant_seven():
    """S2：字段集七项。"""
    assert FIELDS == ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]


def test_kv_layout_fields_and_sources(tmp_path):
    """S2：KV 行锚定抽取+sources 溯源（page/line）。"""
    path = _write_pdf(tmp_path, "kv.pdf", _d_kv)
    out = parse_pdf(str(path))
    assert out["text_layer"] is True
    assert out["fields"] == {"零件号": "TK-2026-9001", "名称": "测试法兰",
                             "材料": "45钢", "效期止": "2027-03-15"}
    assert out["sources"]["零件号"] == {"page": 1, "line": 1}
    assert out["sources"]["效期止"] == {"page": 1, "line": 4}


def test_table_layout_same_row_and_next_row(tmp_path):
    """S2/0002：键|值网格同行取值；值空=换行取值（数量 88件）。"""
    path = _write_pdf(tmp_path, "table.pdf", _d_table)
    out = parse_pdf(str(path))
    assert out["text_layer"] is True
    assert out["fields"]["零件号"] == "TK-2026-9002"
    assert out["fields"]["名称"] == "测试轴套"
    assert out["fields"]["数量"] == "88件"


def test_drawing_layout_header_row_newline_value(tmp_path):
    """S2/0002：列头定位+换行取值；工序路线跨列行同行取值。"""
    path = _write_pdf(tmp_path, "drawing.pdf", _d_drawing)
    out = parse_pdf(str(path))
    assert out["text_layer"] is True
    assert out["fields"]["零件号"] == "TK-2026-9003"
    assert out["fields"]["名称"] == "测试壳体"
    assert out["fields"]["数量"] == "120件"
    assert out["fields"]["效期止"] == "2027-09-01"
    assert out["fields"]["工序路线"] == "下料→车削→检验"


def test_title_line_excluded_0002(tmp_path):
    """0002 标题排除：标题行「名称：机加工工艺卡（合成演示数据）」不误收，
    合法名称行照常抽取（sources.line 指向合法行）。"""
    path = _write_pdf(tmp_path, "trap.pdf", _d_title_trap)
    out = parse_pdf(str(path))
    assert out["fields"]["名称"] == "合格法兰"
    assert out["sources"]["名称"]["line"] == 3
    assert out["fields"]["零件号"] == "TK-2026-9004"


def test_no_guess_missing_fields_absent(tmp_path):
    """S2 不猜值：只含 2 字段的卡 → 恰 2 字段；缺失键不存在（非空串非默认值）。"""
    path = _write_pdf(tmp_path, "partial.pdf", _d_kv)
    out = parse_pdf(str(path))
    assert set(out["fields"]) == {"零件号", "名称", "材料", "效期止"}
    assert "版本" not in out["fields"] and "工序路线" not in out["fields"]
    assert "数量" not in out["fields"]


def test_text_layer_false_branch(tmp_path):
    """S2：文本层缺失（扫描件形态）→ {"fields": {}, "sources": {}, "text_layer":
    False}，不抛异常不猜值（影像走人工补录，ADR-003）。"""
    path = _write_pdf(tmp_path, "blank.pdf", _d_blank)
    out = parse_pdf(str(path))
    assert out == {"fields": {}, "sources": {}, "text_layer": False}


def test_non_iso_valid_to_missing_with_warn(tmp_path, capsys):
    """design §2：效期止 非 ISO → 字段缺失+warn（不抛）。"""
    path = _write_pdf(tmp_path, "noniso.pdf", _d_non_iso)
    out = parse_pdf(str(path))
    assert "效期止" not in out["fields"]
    assert out["fields"]["零件号"] == "TK-2026-9005"
    assert "效期止" in capsys.readouterr().err


def test_frozen_samples_smoke_parse_all_text_layer():
    """T03 冻结集冒烟：全部 30 份 text_layer=True 且七字段可解析存在
    （字段正确性口径=T05 达标断言，本测只守 smoke 面不重复计分）。"""
    samples = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "data", "factory", "parse_samples")
    import json
    truth = json.load(open(os.path.join(samples, "truth.json"), encoding="utf-8"))
    for name in sorted(truth):
        out = parse_pdf(os.path.join(samples, f"{name}.pdf"))
        assert out["text_layer"] is True, name
        assert set(out["fields"]) == set(FIELDS), name
