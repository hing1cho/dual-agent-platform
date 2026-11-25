"""T08 ERP/MES 导入+定时入口测试（specs/a-m2-knowledge S8/design §6；TDD 先写先红）。

- 校验单口径双格式：validate_row(row)→(ok, errors)——必填（零件号/名称/工序路线/
  效期止）/枚举（工序路线可解析=工序名非空）/ISO 日期；CSV（csv stdlib）与
  Excel（openpyxl 只读）走同一校验函数。
- 脏数据不入库：invalid 行零入库+per-row 报告（行号+错误原因，不含堆栈/密钥）
  +stderr 失败摘要（告警）；valid 行入 knowledge（draft 态）。
- dup：同 content_hash 重复导入=skipped 报告（base content_hash 语义）。
- dry-run：只出报告零入库。定时语义：CLI 可被外部调度器调用（无常驻进程）。
- 批量端点 POST /factory/api/knowledge/import-batch（manage；approver ✗ 403）。
"""
import csv
import io
import os
import sqlite3
import sys

import pytest
from openpyxl import Workbook

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state,
    start_server, stop_server,
)
from urllib.parse import quote  # noqa: E402

VALID_ROW = {"零件号": "TK-2026-3001", "名称": "导入法兰", "版本": "A",
             "工序路线": "下料→粗车→检验", "材料": "45钢", "数量": "100件",
             "效期止": "2027-06-30"}
ROW_KEYS = ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]


def _conn(tmp_path):
    conn = sqlite3.connect(str(tmp_path / "factory.db"))
    from apps.factory.search import ensure_factory_schema
    from base.knowledge.store import ensure_schema
    ensure_schema(conn)
    ensure_factory_schema(conn)
    return conn


def _rows_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=ROW_KEYS)
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def _rows_xlsx(path, rows):
    wb = Workbook()
    ws = wb.active
    ws.append(ROW_KEYS)
    for r in rows:
        ws.append([r.get(k, "") for k in ROW_KEYS])
    wb.save(path)
    return str(path)


# ============ 校验函数单口径（S8） ============


def test_validate_row_valid_and_optional_fields():
    from apps.factory.importers import validate_row
    ok, errors = validate_row(dict(VALID_ROW))
    assert ok is True and errors == []
    # 版本/材料/数量 缺省=可选（S8 必填四项之外）
    minimal = {k: VALID_ROW[k] for k in ("零件号", "名称", "工序路线", "效期止")}
    ok2, errors2 = validate_row(minimal)
    assert ok2 is True and errors2 == []


def test_validate_row_missing_required_and_bad_date():
    from apps.factory.importers import validate_row
    row = dict(VALID_ROW, 零件号="", 效期止="2027年6月30日", 工序路线="")
    ok, errors = validate_row(row)
    assert ok is False
    joined = "；".join(errors)
    assert "零件号" in joined and "工序路线" in joined and "效期止" in joined
    # 工序路线无法解析（纯分隔符）=枚举校验红
    ok2, errors2 = validate_row(dict(VALID_ROW, 工序路线="→→"))
    assert ok2 is False and any("工序" in e for e in errors2)


def test_csv_and_xlsx_same_validator(tmp_path):
    """S8：CSV 与 Excel 双格式走同一校验函数——同批混合行（1 valid+2 invalid）
    两格式逐行结果完全一致（单口径）。"""
    from apps.factory.importers import import_source
    bad1 = dict(VALID_ROW, 零件号="")
    bad2 = dict(VALID_ROW, 效期止="2027/06/30")
    rows = [VALID_ROW, bad1, bad2]
    csv_path = tmp_path / "batch.csv"
    csv_path.write_text(_rows_csv(rows), encoding="utf-8")
    xlsx_path = tmp_path / "batch.xlsx"
    _rows_xlsx(xlsx_path, rows)
    rep_csv = import_source(str(csv_path), tenant_db=str(tmp_path / "f.db"),
                            tenant_id="factory_demo", report_dir=str(tmp_path))
    rep_xlsx = import_source(str(xlsx_path), tenant_db=str(tmp_path / "f2.db"),
                             tenant_id="factory_demo", report_dir=str(tmp_path))
    assert rep_csv["invalid"] == rep_xlsx["invalid"] == 2
    assert rep_csv["ok"] == rep_xlsx["ok"] == 1
    got_csv = [(r["row"], r["ok"], r.get("errors")) for r in rep_csv["rows"]]
    got_xlsx = [(r["row"], r["ok"], r.get("errors")) for r in rep_xlsx["rows"]]
    assert got_csv == got_xlsx


# ============ 脏数据不入库+dup+dry-run（S8） ============


def test_dirty_rows_zero_ingest_and_report(tmp_path, capsys):
    from apps.factory.importers import import_rows
    conn = _conn(tmp_path)
    rows = [dict(VALID_ROW), dict(VALID_ROW, 名称=""),
            dict(VALID_ROW, 效期止="not-a-date")]
    rep = import_rows(conn, "factory_demo", rows, report_dir=str(tmp_path))
    try:
        assert rep["total"] == 3 and rep["ok"] == 1 and rep["invalid"] == 2
        n_docs = conn.execute(
            "SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        assert n_docs == 1  # 脏数据零入库（恰 1 valid 行入库）
        row_errs = [r for r in rep["rows"] if not r["ok"]]
        assert [r["row"] for r in row_errs] == [2, 3]  # per-row 行号
        assert all("堆栈" not in e and "Traceback" not in e
                   for r in row_errs for e in r["errors"])
        # draft 态（S8：valid 行入 knowledge 待发布）
        st = conn.execute(
            "SELECT status FROM knowledge_docs").fetchone()[0]
        assert st == "draft"
        err = capsys.readouterr().err
        assert "2" in err and "失败" in err  # stderr 失败摘要（告警）
    finally:
        conn.close()


def test_dry_run_report_only_zero_ingest(tmp_path):
    from apps.factory.importers import import_rows
    conn = _conn(tmp_path)
    rep = import_rows(conn, "factory_demo", [dict(VALID_ROW)],
                      dry_run=True, report_dir=str(tmp_path))
    try:
        assert rep["dry_run"] is True and rep["ok"] == 1
        n_docs = conn.execute(
            "SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        assert n_docs == 0  # dry-run 零入库
    finally:
        conn.close()


def test_dup_rows_skipped_by_content_hash(tmp_path):
    from apps.factory.importers import import_rows
    conn = _conn(tmp_path)
    try:
        rep1 = import_rows(conn, "factory_demo", [dict(VALID_ROW)],
                           report_dir=str(tmp_path))
        assert rep1["ok"] == 1 and rep1["skipped"] == 0
        rep2 = import_rows(conn, "factory_demo", [dict(VALID_ROW)],
                           report_dir=str(tmp_path))
        assert rep2["skipped"] == 1 and rep2["ok"] == 0
        n_docs = conn.execute(
            "SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        assert n_docs == 1  # content_hash 去重（base 语义），零新增
    finally:
        conn.close()


# ============ CLI 定时入口（S8：可被外部调度器调用，无常驻进程） ============


def test_cli_import_end_to_end(tmp_path, capsys, monkeypatch):
    """CLI 全链路：CSV+Excel 目录导入→draft 入库+报告文件；--dry-run 零入库。

    报告文件名由 apps.factory.importers 的秒级 strftime 生成；目录导入含 2 个
    源文件+1 份聚合报告，同秒写同名=1 份、跨秒边界=2~3 份。冻结该模块时钟消除
    与被测语义无关的时序伪影；报告数=1、内容、入库等断言全部零改。
    """
    import apps.factory.importers as importers
    from scripts.factory_import import import_cli

    class _FrozenClock:
        @staticmethod
        def strftime(fmt):
            return "20260101_000000"

    monkeypatch.setattr(importers, "time", _FrozenClock)
    src = tmp_path / "source"
    src.mkdir()
    (src / "a.csv").write_text(
        _rows_csv([VALID_ROW, dict(VALID_ROW, 零件号="TK-2026-3002")]),
        encoding="utf-8")
    _rows_xlsx(src / "b.xlsx", [dict(VALID_ROW, 零件号="TK-2026-3003")])
    rep = import_cli(str(src), tenant_db=str(tmp_path / "factory.db"),
                     tenant_id="factory_demo", dry_run=False,
                     report_dir=str(tmp_path / "reports"))
    assert rep["ok"] == 3 and rep["invalid"] == 0
    reports = os.listdir(str(tmp_path / "reports"))
    assert len(reports) == 1 and reports[0].endswith("_report.json")
    import json
    saved = json.load(open(os.path.join(str(tmp_path / "reports"), reports[0]),
                           encoding="utf-8"))
    assert saved["ok"] == 3
    conn = sqlite3.connect(str(tmp_path / "factory.db"))
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM knowledge_docs").fetchone()[0] == 3
    finally:
        conn.close()
    # dry-run：同源重跑零入库增量
    rep2 = import_cli(str(src), tenant_db=str(tmp_path / "factory2.db"),
                      tenant_id="factory_demo", dry_run=True,
                      report_dir=str(tmp_path / "reports2"))
    assert rep2["dry_run"] is True and rep2["ok"] == 3
    conn2 = sqlite3.connect(str(tmp_path / "factory2.db"))
    try:
        assert conn2.execute(
            "SELECT COUNT(*) FROM knowledge_docs").fetchone()[0] == 0
    finally:
        conn2.close()


# ============ 批量端点（S8：manage 权限；RBAC=A M1 矩阵） ============


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _ke(fresh):
    return login(fresh, "knowledge_engineer_1", "KE-Demo-2026")


def test_import_batch_endpoint_rows(fresh):
    token = _ke(fresh)
    st, raw = post(fresh, "/factory/api/knowledge/import-batch", token=token,
                   body={"rows": [dict(VALID_ROW),
                                  dict(VALID_ROW, 效期止="bad-date")]})
    assert st == 200
    rep = jbody(raw)["report"]
    assert rep["total"] == 2 and rep["ok"] == 1 and rep["invalid"] == 1
    assert [r["row"] for r in rep["rows"] if not r["ok"]] == [2]
    st2, raw2 = get(fresh, f"/factory/api/knowledge/search?q={quote('导入法兰')}",
                    token=token)
    assert st2 == 200  # draft 检索不可见 → results 空（但端点可用）
    assert jbody(raw2)["results"] == []


def test_import_batch_rbac_and_dry_run(fresh):
    approver = login(fresh, "approver_1", "AP-Demo-2026")
    st, raw = post(fresh, "/factory/api/knowledge/import-batch", token=approver,
                   body={"rows": [dict(VALID_ROW)]})
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    before = len([r for r in audit_rows() if r["step"] == "denied"])
    assert before == 1  # approver 403=denied 1 行
    token = _ke(fresh)
    st, raw = post(fresh, "/factory/api/knowledge/import-batch", token=token,
                   body={"rows": [dict(VALID_ROW)], "dry_run": True})
    assert st == 200 and jbody(raw)["report"]["dry_run"] is True


# ============ 种子接线（design §6：factory_demo.db knowledge 系表+3 份 JSON 直存） ============


def test_seed_factory_knowledge_tables(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    from data.synthetic.seed import main as seed_main
    seed_main()
    conn = sqlite3.connect(str(tmp_path / "factory_demo.db"))
    try:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        tables.discard("sqlite_sequence")
        # FTS5 虚表影子表（_data/_config/_idx/_docsize/_content）非 schema 成员
        # （同 sqlite_sequence 先例）。A M3 T03 严格化同步（specs/a-m3-qa-eval
        # tasks T03 预授权只增不减）：factory_replenish_tickets 入列。
        # A M4-1 T01 严格化同步（specs/a-m4-1-cpq tasks T01 预授权只增不减）：
        # CPQ 表族 9 表入列
        # A M4-2 T03 严格化同步（specs/a-m4-2-ops-team-roi tasks T03 预授权
        # 只增不减）：factory_workorders 入列
        tables = {t for t in tables if not t.startswith("knowledge_fts_")}
        assert tables == {"sessions", "messages", "billable_events",
                          "knowledge_docs", "knowledge_versions",
                          "knowledge_chunks", "knowledge_fts",
                          "factory_knowledge_ext",
                          "factory_replenish_tickets",
                          "factory_rate_cards", "factory_inquiries",
                          "factory_quotes", "factory_quote_layers",
                          "factory_quote_outcomes", "factory_parts",
                          "factory_processes", "factory_equipment",
                          "factory_materials", "factory_workorders"}
        rows = conn.execute(
            "SELECT status, COUNT(*) FROM knowledge_docs"
            " GROUP BY status").fetchall()
        assert rows == [("draft", 3)]  # 最小种子 3 份 JSON 直存（draft 待发布）
        ext = conn.execute(
            "SELECT COUNT(*) FROM factory_knowledge_ext"
            " WHERE valid_to IS NOT NULL").fetchone()[0]
        assert ext == 3  # 效期元数据随种子写入
        chunks = conn.execute(
            "SELECT COUNT(DISTINCT doc_id) FROM knowledge_chunks").fetchone()[0]
        assert chunks == 3
    finally:
        conn.close()
