#!/usr/bin/env python3
"""badcase→知识缺口周报导出（specs/m4-batch specs.md S5/design §5，tasks T08）。

合成演示数据 · F-04 Badcase 闭环/幕 9.6 数据飞轮环（B 飞轮"报告产出物"环）。
聚合 data/badcases.db（badcases 表，B-S9 结构）：归因四类计数（含零类如实）+
本周新增（created_at 窗口=注入 now 的 ISO 周）+逐条 case_id/证据链接+
知识缺口清单（attribution=知识缺口）→ exports/weekly_report_<YYYY-Www>.md
（合成标注首行）。一条命令可复现：--db/--out-dir/--now 全部可注入
（契约 §3 时钟注入：评测/验收用固定钟）。不触 demo 检查（exports 产物）。
缺库 fail closed 明确报错（不编造空报告冒充数据，铁律 8/9）。
"""
import argparse
import datetime
import json
import os
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

DEFAULT_DB = os.path.join(REPO_ROOT, "data", "badcases.db")
DEFAULT_OUT_DIR = os.path.join(REPO_ROOT, "exports")
DEFAULT_CURVE = os.path.join(REPO_ROOT, "reports", "learning_curve.md")
ATTRIBUTIONS = ("知识缺口", "路由错", "判定错", "权限错")
TITLE = "badcase→知识缺口周报"
ANNOTATION = "合成演示数据 · 规则替身（非模型判定）· 只计量不收费"


def week_label(now: datetime.datetime) -> str:
    """ISO 周标签（ISO 周历 YYYY-Www：ISO 年-ISO 周，周一起始）。"""
    cal = now.isocalendar()
    return f"{cal[0]}-W{cal[1]:02d}"


def week_window(now: datetime.datetime):
    """ISO 周窗口 [周一 00:00, 下周一 00:00)。"""
    monday = (now - datetime.timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0)
    return monday, monday + datetime.timedelta(days=7)


def _load_rows(db_path: str):
    if not os.path.exists(db_path):
        raise SystemExit(f"FAIL badcases 库缺失: {db_path}（不编造空报告，"
                         "铁律 8/9——先跑 badcase 闭环入库或显式指定 --db）")
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT case_id, request_id, attribution, evidence, created_at,"
            " synthetic FROM badcases ORDER BY created_at, case_id").fetchall()
    finally:
        conn.close()
    return [{"case_id": r[0], "request_id": r[1], "attribution": r[2],
             "evidence": r[3], "created_at": r[4], "synthetic": r[5]}
            for r in rows]


def build_report(rows, now: datetime.datetime,
                 curve_path: str = DEFAULT_CURVE) -> str:
    """周报文本（聚合口径见文件头；纯函数，now 注入）。"""
    label = week_label(now)
    start, end = week_window(now)
    counts = {a: 0 for a in ATTRIBUTIONS}
    week_counts = {a: 0 for a in ATTRIBUTIONS}
    weekly = []
    for r in rows:
        counts[r["attribution"]] = counts.get(r["attribution"], 0) + 1
        ts = datetime.datetime.fromisoformat(r["created_at"])
        if start <= ts < end:
            week_counts[r["attribution"]] = \
                week_counts.get(r["attribution"], 0) + 1
            weekly.append(r)
    gaps = [r for r in rows if r["attribution"] == "知识缺口"]

    lines = [
        f"# {TITLE}（{label}）｜{ANNOTATION}",
        "",
        f"- 生成时刻：{now.isoformat(timespec='seconds')}（注入钟，契约 §3）",
        "- 数据源：badcases.db（badcases 表，B-S9 结构；合成演示数据）",
        f"- 全量 n={len(rows)}；本周新增 n={len(weekly)}"
        f"（窗口 {start.isoformat(timespec='seconds')} ~ "
        f"{end.isoformat(timespec='seconds')}，ISO 周 {label}）",
        "- 归因四类计数（全量）：" + " / ".join(
            f"{a}={counts[a]}" for a in ATTRIBUTIONS),
        "- 归因四类计数（本周）：" + " / ".join(
            f"{a}={week_counts[a]}" for a in ATTRIBUTIONS),
        "",
        "## 逐条清单（全量：case_id/归因/证据链接/入库时刻）",
        "",
    ]
    if rows:
        for r in rows:
            lines.append(f"- case_id={r['case_id']} 归因={r['attribution']} "
                         f"证据={r['evidence']} 入库={r['created_at']}")
    else:
        lines.append("-（库空：暂无 badcase 入库记录）")
    lines += ["", "## 知识缺口清单（attribution=知识缺口）", ""]
    if gaps:
        for r in gaps:
            lines.append(f"- case_id={r['case_id']} 证据={r['evidence']} "
                         f"入库={r['created_at']}"
                         + (f" request_id={r['request_id']}"
                            if r.get("request_id") else ""))
        lines += ["", "（知识缺口清单供场景包/知识库补词输入——回归绿后转黄金集候选）"]
    else:
        lines.append("-（本周知识缺口清单为空）")
    lines += ["", "## 学习曲线（消费 reports/learning_curve.md，M4F1 T03 只增节）",
              ""]
    lines += curve_section(curve_path)
    return "\n".join(lines) + "\n"


def curve_section(curve_path):
    """学习曲线消费节（S-3/幕 9.6；只增不改既有检查；缺文件=如实标注挂起）。"""
    if os.path.exists(curve_path):
        body = open(curve_path, encoding="utf-8").read().rstrip()
        return [body, "", "（曲线口径与分母冻结条款见上文件头；"
                         "CURVE_VERSION 变更走变更单——AUD-15）"]
    return ["-（learning_curve.md 尚未生成——先跑 scripts/learning_curve.py；"
            "本节如实标注，不编造曲线）"]


def main() -> int:
    parser = argparse.ArgumentParser(description="badcase→知识缺口周报导出")
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    parser.add_argument("--now", default=None,
                        help="注入 ISO 时刻（缺省=当前时刻；评测传固定钟可复现）")
    parser.add_argument("--curve", default=DEFAULT_CURVE,
                        help="学习曲线 md 路径（消费节；M4F1 T03 只增）")
    args = parser.parse_args()
    now = (datetime.datetime.fromisoformat(args.now) if args.now
           else datetime.datetime.now())
    rows = _load_rows(args.db)
    text = build_report(rows, now, curve_path=args.curve)
    os.makedirs(args.out_dir, exist_ok=True)
    path = os.path.join(args.out_dir, f"weekly_report_{week_label(now)}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"合成演示数据周报已导出：{path}（全量 n={len(rows)}，"
          f"ISO 周={week_label(now)}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
