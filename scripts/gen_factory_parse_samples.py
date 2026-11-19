#!/usr/bin/env python3
"""A M2 冻结解析样本集生成器（specs/a-m2-knowledge S3/design §5；seed=20261119 确定性）。

30 份合成机加工工艺卡/图纸 PDF：KV 版式 10+表格版式 10+图纸标题页 10，每份 7 真值
字段（零件号/名称/版本/工序路线/材料/数量/效期止）=210 字段分母；truth.json
（文件名→7 字段真值）+manifest.json（seed/total/layouts/synthetic+标注）。
铁律 1：PDF 文本层内嵌「合成演示数据」标注+落款行。
对抗样本：ADR-004 ①a 子串碰撞教训形态 ≥1 例（零件号含子串恰为另一字段数量值）。
实现：reportlab（BSD）+STSong-Light CID 字体（spike-m0/parse_baseline.py 同配方，
双引擎 120/120 抽取证据）；Canvas(invariant=1) 固定 docinfo → 两次运行逐字节一致。
解析器零网络调用；本脚本亦零网络调用（check_network 扫描域合规）。
运行：.venv/bin/python scripts/gen_factory_parse_samples.py [--out data/factory/parse_samples]
"""
import argparse
import json
import random
import re
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO / "data" / "factory" / "parse_samples"
SEED = 20261119
FIELDS = ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]
LAYOUTS = ["kv", "table", "drawing"]
N_PER_LAYOUT = 10
SYNTHETIC_MARK = "合成演示数据"
FOOTER = "本文件为程序生成的合成演示数据，不代表任何真实工厂文档。"

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

TITLE_BY_LAYOUT = {
    "kv": "机加工工艺卡（合成演示数据）",
    "table": "机加工工艺卡 / 询价单（合成演示数据）",
    "drawing": "零件图纸（合成演示数据）",
}

NAME_POOL = ["法兰盘", "轴承座", "齿轮坯", "阀体", "轴套", "连杆", "缸体",
             "凸轮轴", "花键轴", "壳体", "端盖", "垫块"]
VERSION_POOL = ["A", "B", "C", "A1", "B1", "A2", "C1", "B2", "A3", "C2"]
ROUTE_POOL = [
    "下料→粗车→精车→检验",
    "下料→铣削→钻孔→去毛刺→检验",
    "锻造→正火→车削→磨削→检验",
    "下料→车削→滚齿→热处理→磨削→检验",
    "下料→粗铣→精铣→线切割→检验",
]
MATERIAL_POOL = ["45钢", "6061铝合金", "304不锈钢", "Q235B", "40Cr", "HT200",
                 "20钢", "GCr15"]
QTY_POOL = [10, 50, 100, 120, 150, 200, 500]
VALID_TO_POOL = [f"2027-{m:02d}-{d:02d}" for m, d in
                 [(3, 15), (6, 30), (9, 1), (12, 31), (4, 20), (7, 8),
                  (10, 25), (1, 31), (5, 5), (8, 18)]]

# 对抗样本（ADR-004 ①a）：kv_03 零件号含子串"153"，同卡数量恰为 153 件——
# 朴素子串匹配必混淆；行锚定抽取应仍精确。
COLLISION_LAYOUT_IDX = ("kv", 3)
COLLISION_PART_NO = "TK-2026-1538"
COLLISION_QTY = "153件"


def gen_truth(rng: random.Random, layout: str, i: int) -> dict:
    """确定性真值（rng 顺序敏感——调用序固定=可复现）。"""
    serial = {"kv": 101, "table": 201, "drawing": 301}[layout] + i
    truth = {
        "零件号": f"TK-2026-{serial:04d}",
        "名称": NAME_POOL[(i + LAYOUTS.index(layout) * 4) % len(NAME_POOL)],
        "版本": VERSION_POOL[i % len(VERSION_POOL)],
        "工序路线": ROUTE_POOL[(i + LAYOUTS.index(layout)) % len(ROUTE_POOL)],
        "材料": MATERIAL_POOL[(i * 3 + 1) % len(MATERIAL_POOL)],
        "数量": f"{rng.choice(QTY_POOL)}件",
        "效期止": VALID_TO_POOL[(i + LAYOUTS.index(layout) * 2) % len(VALID_TO_POOL)],
    }
    if (layout, i) == COLLISION_LAYOUT_IDX:
        truth["零件号"] = COLLISION_PART_NO
        truth["数量"] = COLLISION_QTY
    return truth


def _draw_kv(c: canvas.Canvas, w: float, h: float, truth: dict) -> None:
    c.setFont("STSong-Light", 16)
    c.drawString(60, h - 60, TITLE_BY_LAYOUT["kv"])
    c.setFont("STSong-Light", 11)
    y = h - 110
    for k in FIELDS:
        c.drawString(60, y, f"{k}：{truth[k]}")
        y -= 28


def _ruled_grid(c: canvas.Canvas, x0: float, y_top: float, col_edges: list,
                row_edges: list) -> None:
    """画闭合网格线（pdfplumber lines 策略可识别）。col_edges/row_edges 为绝对坐标。"""
    for x in col_edges:
        c.line(x, row_edges[-1], x, row_edges[0])
    for y in row_edges:
        c.line(col_edges[0], y, col_edges[-1], y)


def _draw_table(c: canvas.Canvas, w: float, h: float, truth: dict) -> None:
    """表格版式：两列键值网格（同行取值路径）。"""
    c.setFont("STSong-Light", 16)
    c.drawString(60, h - 60, TITLE_BY_LAYOUT["table"])
    c.setFont("STSong-Light", 11)
    y_top = h - 110
    row_h = 26
    row_edges = [y_top] + [y_top - row_h * (i + 1) for i in range(len(FIELDS))]
    col_edges = [55, 180, 420]
    _ruled_grid(c, 55, y_top, col_edges, row_edges)
    y = y_top - row_h / 2 - 4
    for i, k in enumerate(FIELDS):
        c.drawString(62, y - i * row_h, k)
        c.drawString(188, y - i * row_h, truth[k])


def _draw_drawing(c: canvas.Canvas, w: float, h: float, truth: dict) -> None:
    """图纸标题页版式：外框+列头网格（换行取值路径）+工序路线跨列行（同行取值）。"""
    c.setFont("STSong-Light", 16)
    c.drawString(60, h - 60, TITLE_BY_LAYOUT["drawing"])
    # 图框（外框线=图纸形态，无字段语义）
    c.rect(45, 45, w - 90, h - 130)
    c.setFont("STSong-Light", 9)
    cols6 = [FIELDS[0], FIELDS[1], FIELDS[2], FIELDS[4], FIELDS[5], FIELDS[6]]
    # 零件号/名称/版本/材料/数量/效期止（工序路线走跨列行，防长值溢出列宽）
    y_top = h - 130
    row_h = 30
    row_edges = [y_top, y_top - row_h, y_top - 2 * row_h]
    col_w = (w - 110) / 6
    col_edges = [55 + col_w * j for j in range(7)]
    col_edges[-1] = w - 55
    _ruled_grid(c, 55, y_top, col_edges, row_edges)
    c.setFont("STSong-Light", 9)
    for j, k in enumerate(cols6):
        c.drawString(col_edges[j] + 6, y_top - row_h + 8, k)
    vals = [truth[k] for k in cols6]
    for j, v in enumerate(vals):
        c.drawString(col_edges[j] + 6, y_top - 2 * row_h + 8, v)
    # 工序路线跨列行（同表下一行：label 单元+值单元=同行取值路径）
    y_top2 = y_top - 2 * row_h
    row_edges2 = [y_top2, y_top2 - row_h]
    _ruled_grid(c, 55, y_top2, [55, 155, w - 55], row_edges2)
    c.drawString(62, y_top2 - row_h + 8, "工序路线")
    c.drawString(162, y_top2 - row_h + 8, truth["工序路线"])


DRAWERS = {"kv": _draw_kv, "table": _draw_table, "drawing": _draw_drawing}


def draw_pdf(path: Path, truth: dict, layout: str) -> None:
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    c.setTitle(f"{TITLE_BY_LAYOUT[layout]}（合成演示数据）")
    c.setAuthor("合成演示数据生成器")
    w, h = A4
    DRAWERS[layout](c, w, h, truth)
    c.setFont("STSong-Light", 8)
    c.drawString(60, 40, FOOTER)
    c.save()


def generate(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    truth_all = {}
    for layout in LAYOUTS:
        for i in range(N_PER_LAYOUT):
            name = f"{layout}_{i:02d}"
            truth = gen_truth(rng, layout, i)
            draw_pdf(out_dir / f"{name}.pdf", truth, layout)
            truth_all[name] = truth
    (out_dir / "truth.json").write_text(
        json.dumps(truth_all, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    manifest = {
        "seed": SEED,
        "total": len(truth_all),
        "fields_per_doc": len(FIELDS),
        "layouts": {l: N_PER_LAYOUT for l in LAYOUTS},
        "synthetic": True,
        "标注": "合成演示数据（铁律 1：PDF 文本层+truth+manifest 全覆盖）",
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(DEFAULT_OUT),
                    help="输出目录（默认 data/factory/parse_samples）")
    args = ap.parse_args()
    out = Path(args.out)
    generate(out)
    print(f"已生成 {30} 份合成工艺卡/图纸 PDF（KV10+表格10+图纸标题页10，"
          f"seed={SEED}，合成演示数据）→ {out}")


if __name__ == "__main__":
    main()
