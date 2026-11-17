"""T08 周报导出测试（TDD：先写先红；specs/m4-batch specs.md S5/design §5；tasks T08）。

授权链=specs/m4-batch tasks T08（C04 强制消费项=badcase→知识缺口周报导出，
幕 9.6 数据飞轮环）。口径：
- badcases.db 聚合：归因四类计数（含零类如实）+逐条 case_id/证据链接+
  本周新增（created_at 窗口=注入 now 的 ISO 周）+知识缺口清单（attribution=
  知识缺口的 case_id+evidence 链接）；
- exports/weekly_report_<YYYY-Www>.md（ISO 周命名）；合成标注首行；
- 一条命令可复现（--db/--out-dir/--now 可注入：契约 §3 时钟注入，评测固定钟）；
- 不触 demo 检查（exports 产物，无断言耦合）。
"""
import datetime
import json
import os
import sqlite3
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "scripts", "export_weekly_report.py")
NOW = datetime.datetime(2026, 11, 18, 9, 0, 0)  # 注入固定钟（契约 §3）


def _mk_db(path, rows):
    conn = sqlite3.connect(path)
    from base.eval.badcase import ensure_schema
    ensure_schema(conn)
    for r in rows:
        conn.execute("INSERT INTO badcases(id, case_id, request_id, attribution,"
                     " evidence, created_at, synthetic) VALUES(?,?,?,?,?,?,1)",
                     (r["id"], r["case_id"], r.get("request_id"),
                      r["attribution"], r["evidence"], r["created_at"]))
    conn.commit()
    conn.close()


ROWS = [
    {"id": "BC-a", "case_id": "c-blk-005", "attribution": "判定错",
     "evidence": "m0-lab/reports/judge_eval.md", "created_at": "2026-11-10T08:00:00"},
    {"id": "BC-b", "case_id": "c-gap-001", "attribution": "知识缺口",
     "evidence": "run_eval FAIL case_id=c-gap-001 request_id=req-abc",
     "created_at": "2026-11-17T10:00:00"},  # 本周（W47 周一 11-16 起）
    {"id": "BC-c", "case_id": "c-gap-002", "attribution": "知识缺口",
     "evidence": "run_eval FAIL case_id=c-gap-002",
     "created_at": "2026-11-18T08:30:00"},  # 本周
    {"id": "BC-d", "case_id": "c-route-001", "attribution": "路由错",
     "evidence": "route_eval.md", "created_at": "2026-11-16T09:00:00"},  # 本周
]


def test_week_label_and_window_iso():
    """ISO 周命名与窗口：2026-11-18 → 2026-W47；窗口=周一 00:00 起 7 天。"""
    from scripts.export_weekly_report import week_label, week_window
    cal = NOW.isocalendar()
    assert week_label(NOW) == f"{cal[0]}-W{cal[1]:02d}"
    start, end = week_window(NOW)
    assert start.weekday() == 0 and start <= NOW < end
    assert (end - start).days == 7


def test_build_report_counts_gaps_and_annotation():
    """聚合：四类计数含零类如实/本周新增=窗口过滤/知识缺口清单=case_id+evidence/
    合成标注首行。"""
    from scripts.export_weekly_report import build_report, week_label
    text = build_report(ROWS, NOW)
    first = text.splitlines()[0]
    assert "合成演示数据" in first, "合成标注必须首行"
    assert "知识缺口" in text and "路由错" in text and "判定错" in text \
        and "权限错" in text
    assert "权限错,0" in text or "权限错：0" in text or "权限错=0" in text, \
        "零类计数须如实出现"
    assert "本周新增" in text and "3" in text  # BC-b/c/d
    assert "c-gap-001" in text and "c-gap-002" in text
    assert "run_eval FAIL case_id=c-gap-001" in text  # 证据链接逐条
    assert "c-blk-005" in text  # 全量逐条清单
    assert week_label(NOW) in text


def test_cli_end_to_end_deterministic_filename(tmp_path):
    """一条命令：--db/--out-dir/--now 可注入；文件名 weekly_report_<ISO周>.md；
    同参数两次运行内容一致（可复现，生成时刻除外——载明注入钟则一致）。"""
    db = str(tmp_path / "badcases.db")
    _mk_db(db, ROWS)
    out_dir = str(tmp_path / "exports")
    r1 = subprocess.run(
        [sys.executable, SCRIPT, "--db", db, "--out-dir", out_dir,
         "--now", NOW.isoformat(timespec="seconds")],
        capture_output=True, text=True, cwd=REPO)
    assert r1.returncode == 0, f"CLI 失败: {r1.stderr[-400:]}"
    cal = NOW.isocalendar()
    label = f"{cal[0]}-W{cal[1]:02d}"
    path = os.path.join(out_dir, f"weekly_report_{label}.md")
    assert os.path.exists(path), f"周报文件缺失: {path}"
    content1 = open(path, encoding="utf-8").read()
    assert content1.splitlines()[0].count("合成演示数据") >= 1
    r2 = subprocess.run(
        [sys.executable, SCRIPT, "--db", db, "--out-dir", out_dir,
         "--now", NOW.isoformat(timespec="seconds")],
        capture_output=True, text=True, cwd=REPO)
    assert r2.returncode == 0
    assert open(path, encoding="utf-8").read() == content1  # 注入钟下可复现


def test_cli_missing_db_fails_closed(tmp_path):
    """缺 badcases 库 → 明确报错退出非零（不编造空报告冒充数据）。"""
    r = subprocess.run(
        [sys.executable, SCRIPT, "--db", str(tmp_path / "nope.db"),
         "--out-dir", str(tmp_path / "o"),
         "--now", NOW.isoformat(timespec="seconds")],
        capture_output=True, text=True, cwd=REPO)
    assert r.returncode != 0
    assert "badcases" in (r.stderr + r.stdout)
