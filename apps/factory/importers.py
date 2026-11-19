"""ERP/MES 批量导入核心（FR-A09，specs/a-m2-knowledge S8/design §6）。

校验**单口径双格式**：validate_row(row)→(ok, errors)——必填（零件号/名称/
工序路线/效期止）/枚举（工序路线可解析=工序名非空，apps.factory.chunking.
parse_route）/ISO 日期（date.fromisoformat）；CSV（csv stdlib）与 Excel
（openpyxl 只读）读取后走同一校验函数。

脏数据不入库：invalid 行零入库+per-row 报告（行号+错误原因，不含堆栈/密钥）
+stderr 失败摘要（告警）；valid 行入 knowledge（draft 态待发布）+
factory_knowledge_ext 效期写入。dup=同 tenant content_hash 命中（base
content_hash 语义）→ skipped 报告零新增。dry-run 只出报告零入库。
报告=logs/imports/<ts>_report.json（report_dir 可注入，测试用 tmp）。

本模块承载核心逻辑（routers/knowledge.py 批量端点直消费=双格式单口径同源）；
scripts/factory_import.py=薄 CLI 壳（--source/--tenant/--dry-run，可被外部
调度器/cron 调用——Demo 无常驻进程，诚实矩阵标注）。
"""
import csv
import glob
import json
import os
import sqlite3
import sys
import time
from datetime import date

from apps.factory.chunking import chunk_process_card, parse_route
from apps.factory.search import ensure_factory_schema, set_ext_valid_to
from base.knowledge.store import content_hash, create_document, ensure_schema

ROW_KEYS = ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]
REQUIRED = ["零件号", "名称", "工序路线", "效期止"]
DEFAULT_REPORT_DIR = os.path.join("logs", "imports")


def validate_row(row: dict):
    """单口径校验（双格式共用）：返回 (ok, errors)——errors=人类可读原因列表
    （不含堆栈/密钥）。"""
    errors = []
    for k in REQUIRED:
        v = row.get(k)
        v = "" if v is None else str(v).strip()
        if not v:
            errors.append(f"{k} 缺失（必填）")
    route = (row.get("工序路线") or "").strip()
    if route and not parse_route(route):
        errors.append("工序路线 无法解析（工序名非空枚举）")
    valid_to = (row.get("效期止") or "").strip()
    if valid_to:
        try:
            date.fromisoformat(valid_to)
        except ValueError:
            errors.append(f"效期止 非 ISO 日期格式: {valid_to}")
    return (not errors), errors


def compose_content(row: dict) -> str:
    """行 → 工艺卡 content（字段行文本；FTS 可按零件号等命中）。"""
    return "\n".join(f"{k}：{row[k]}" for k in ROW_KEYS
                     if (row.get(k) or "").strip())


def _chunks_for(content: str, fields: dict) -> list:
    return chunk_process_card({"title": fields.get("名称", "工艺卡"),
                               "content": content, "fields": fields})


def _write_report(report: dict, report_dir: str) -> str:
    os.makedirs(report_dir, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    path = os.path.join(report_dir, f"{ts}_report.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    return path


def import_rows(conn, tenant_id: str, rows: list, dry_run: bool = False,
                report_dir: str = DEFAULT_REPORT_DIR, now=None) -> dict:
    """逐行校验+入库（S8）。返回报告 dict（total/ok/invalid/skipped/dry_run/
    rows[per-row]）；报告落 report_dir/<ts>_report.json；invalid>0 → stderr
    失败摘要（告警）。"""
    results = []
    n_ok = n_invalid = n_skipped = 0
    for i, row in enumerate(rows):
        row_no = i + 1
        norm = {k: ("" if row.get(k) is None else str(row.get(k)).strip())
                for k in ROW_KEYS}
        ok, errors = validate_row(norm)
        if not ok:
            n_invalid += 1
            results.append({"row": row_no, "ok": False, "errors": errors})
            continue
        content = compose_content(norm)
        ch = content_hash(content)
        dup = conn.execute(
            "SELECT id FROM knowledge_docs WHERE tenant_id=? AND content_hash=?"
            " LIMIT 1", (tenant_id, ch)).fetchone()
        if dup is not None:
            n_skipped += 1
            results.append({"row": row_no, "ok": True, "skipped": True,
                            "doc_id": dup[0], "reason": "content_hash 重复"})
            continue
        if dry_run:
            n_ok += 1
            results.append({"row": row_no, "ok": True, "dry_run": True})
            continue
        title = f"{norm['零件号']} {norm['名称']} 工艺卡（合成演示数据）"
        fields = {k: v for k, v in norm.items() if v}
        chunks = _chunks_for(content, fields)
        doc = create_document(conn, tenant_id, "process_card", title, content,
                              chunks, now=now)
        set_ext_valid_to(conn, doc["id"], norm.get("效期止") or None)
        n_ok += 1
        results.append({"row": row_no, "ok": True, "doc_id": doc["id"]})
    report = {"total": len(rows), "ok": n_ok, "invalid": n_invalid,
              "skipped": n_skipped, "dry_run": bool(dry_run),
              "rows": results}
    _write_report(report, report_dir)
    if n_invalid:
        print(f"factory_import: {n_invalid}/{len(rows)} 行校验失败，"
              f"已按行号记入报告（脏数据零入库）", file=sys.stderr)
    return report


def _read_csv(path: str) -> list:
    with open(path, encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        rows = [r for r in reader if any(c.strip() for c in r)]
    if not rows:
        return []
    header = [c.strip() for c in rows[0]]
    if sorted(header) != sorted(ROW_KEYS):
        raise ValueError(f"CSV 表头必须为 {','.join(ROW_KEYS)}: {path}")
    out = []
    for r in rows[1:]:
        values = [c.strip() for c in r]
        out.append(dict(zip(header, values)))
    return out


def _read_xlsx(path: str) -> list:
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb.active
        rows = [list(r) for r in ws.iter_rows(values_only=True)
                if any(c is not None and str(c).strip() for c in r)]
    finally:
        wb.close()
    if not rows:
        return []
    header = [str(c).strip() if c is not None else "" for c in rows[0]]
    if sorted(header) != sorted(ROW_KEYS):
        raise ValueError(f"Excel 表头必须为 {','.join(ROW_KEYS)}: {path}")
    out = []
    for r in rows[1:]:
        values = [("" if c is None else str(c).strip()) for c in r]
        out.append(dict(zip(header, values)))
    return out


def import_source(source_path: str, tenant_db: str, tenant_id: str,
                  dry_run: bool = False,
                  report_dir: str = DEFAULT_REPORT_DIR) -> dict:
    """单文件导入（.csv/.xlsx 按扩展名分派读取，校验同口径）。"""
    lower = source_path.lower()
    if lower.endswith(".csv"):
        rows = _read_csv(source_path)
    elif lower.endswith(".xlsx"):
        rows = _read_xlsx(source_path)
    else:
        raise ValueError(f"不支持的文件类型（仅 .csv/.xlsx）: {source_path}")
    conn = sqlite3.connect(tenant_db)
    try:
        ensure_schema(conn)
        ensure_factory_schema(conn)
        return import_rows(conn, tenant_id, rows, dry_run=dry_run,
                           report_dir=report_dir)
    finally:
        conn.close()


def import_cli(source_dir: str, tenant_db: str, tenant_id: str,
               dry_run: bool = False,
               report_dir: str = DEFAULT_REPORT_DIR) -> dict:
    """目录级导入（--source 目录：全部 .csv+.xlsx 逐文件聚合）。"""
    files = sorted(glob.glob(os.path.join(source_dir, "*.csv"))
                   + glob.glob(os.path.join(source_dir, "*.xlsx")))
    if not files:
        raise ValueError(f"source 目录无 .csv/.xlsx 文件: {source_dir}")
    aggregate = {"total": 0, "ok": 0, "invalid": 0, "skipped": 0,
                 "dry_run": bool(dry_run), "files": [], "rows": []}
    for path in files:
        rep = import_source(path, tenant_db=tenant_db, tenant_id=tenant_id,
                            dry_run=dry_run, report_dir=report_dir)
        aggregate["total"] += rep["total"]
        aggregate["ok"] += rep["ok"]
        aggregate["invalid"] += rep["invalid"]
        aggregate["skipped"] += rep["skipped"]
        aggregate["files"].append({"file": os.path.basename(path),
                                   "total": rep["total"], "ok": rep["ok"],
                                   "invalid": rep["invalid"],
                                   "skipped": rep["skipped"]})
        aggregate["rows"].extend({"file": os.path.basename(path), **r}
                                 for r in rep["rows"])
    _write_report(aggregate, report_dir)
    return aggregate
