#!/usr/bin/env python3
"""行业数据导入（opt-in，零网络，默认 dry-run）。

把带来源登记的 JSON 语料接进既有 knowledge schema，不改 seed.py、不改判定层。
规则见 docs/data/行业数据接入规范-v0.1.md：

- 来源三态 public/partner_desensitized/synthetic 必填；public 必须有 url+sha256；
- PII 二次拒绝（库内 detect_pii 之外再扫一遍）；
- 客服侧 faq→doc_type=faq、policy→doc_type=policy；工厂侧统一 doc_type=policy
  （chunk_content 只支持 faq/policy，process_card 走自定义分段，与 CWRU 接法一致）；
- 默认 dry-run 不写库；显式 --apply 才写；--mark-real 才把 synthetic 置 0；
- 输出报告含 source doc_id → KB-ID 映射、来源类型、sha256，供引用真值使用。

不联网、不读凭据、不改受保护文件。
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from base.clock import now  # noqa: E402
from base.knowledge.chunk import chunk_content  # noqa: E402
from base.knowledge.store import create_document, publish  # noqa: E402
from base.security.mask import detect_pii  # noqa: E402

SOURCE_TYPES = {"public", "partner_desensitized", "synthetic"}
SIDES = {"service", "factory"}
CLAUSE_RE = re.compile(r"^(第[一二三四五六七八九十百千\d]+条)\s*", re.M)
CLAUSE_SPLIT_RE = re.compile(r"\s*(?=第[一二三四五六七八九十百千\d]+条)")
ID_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,80}$")


class ImportError_(ValueError):
    """导入校验失败：拒绝写库，不判 rc=0。"""


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _validate_source(source: dict, idx: int) -> None:
    if not isinstance(source, dict):
        raise ImportError_(f"[{idx}] source 必须是对象")
    src_type = source.get("type")
    if src_type not in SOURCE_TYPES:
        raise ImportError_(f"[{idx}] source.type 非法: {src_type!r}，"
                           f"允许 {sorted(SOURCE_TYPES)}")
    if not str(source.get("name") or "").strip():
        raise ImportError_(f"[{idx}] source.name 必填")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(source.get("transcribed_at") or "")):
        raise ImportError_(f"[{idx}] source.transcribed_at 必填且为 YYYY-MM-DD")
    if src_type == "public":
        if not str(source.get("url") or "").startswith(("http://", "https://")):
            raise ImportError_(f"[{idx}] public 来源必须有 http(s) url")
        if not re.fullmatch(r"[0-9a-f]{64}", str(source.get("sha256") or "")):
            raise ImportError_(f"[{idx}] public 来源必须有原始转录件 sha256(64 hex)")
    if src_type == "partner_desensitized" and not str(source.get("note") or "").strip():
        raise ImportError_(f"[{idx}] partner_desensitized 必须填 note 说明脱敏方式")


def _validate_row(row: dict, side: str, idx: int) -> None:
    if not isinstance(row, dict):
        raise ImportError_(f"[{idx}] 必须是对象")
    doc_type = row.get("doc_type") or ("faq" if row.get("kind") == "faq" else "policy")
    if side == "service" and doc_type not in ("faq", "policy"):
        raise ImportError_(f"[{idx}] 客服侧 doc_type 仅 faq/policy，收到 {doc_type!r}")
    for key in ("doc_id", "title", "content"):
        if not str(row.get(key) or "").strip():
            raise ImportError_(f"[{idx}] {key} 必填")
    if not ID_RE.fullmatch(str(row["doc_id"])):
        raise ImportError_(f"[{idx}] doc_id 只能含字母数字下划线点横线")
    _validate_source(row.get("source"), idx)
    for field in ("title", "content"):
        text = str(row[field])
        if detect_pii(text):
            raise ImportError_(f"[{idx}] {field} 命中 PII，请先脱敏再导入")
    if side == "factory" and str(row.get("version") or "").strip() == "":
        raise ImportError_(f"[{idx}] 工厂侧 version 必填（费率版本是成本真值的一部分）")


def _content_with_source(row: dict) -> str:
    """来源头写进正文，保证引用可定位且来源不漂移。"""
    src = row["source"]
    header = (f"来源类型：{src['type']}\n"
              f"来源名称：{src['name']}\n"
              f"转录日期：{src['transcribed_at']}\n"
              f"来源说明：{src.get('note') or '公开数据集派生，合成 QA'}\n\n")
    return header + str(row["content"]).strip()


def _factory_chunks(content: str) -> list:
    """工厂侧按「第N条」或空行分段，逐段保留语义边界（与 policy 分块同口径）。"""
    text = content.strip()
    parts = [p.strip() for p in CLAUSE_SPLIT_RE.split(text) if p.strip()] \
        if CLAUSE_RE.search(text) else [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not parts:
        parts = [text]
    out = []
    for i, part in enumerate(parts):
        out.append({"seq": i + 1, "text": part,
                    "injection_flag": 0, "pii_flag": 0})
    return out


def _safe_db_path(path: str) -> str:
    full = os.path.abspath(path)
    if not full.startswith(os.path.join(REPO_ROOT, "data", "tenants") + os.sep):
        raise ImportError_("tenant db 必须位于 data/tenants/ 下（防止误写生产库）")
    if not os.path.isfile(full):
        raise ImportError_(f"tenant db 不存在: {path}")
    return full


def import_rows(rows: list, *, side: str, tenant: str, db_path: str,
                apply: bool, mark_real: bool) -> dict:
    """返回报告；apply=False 时只做校验与映射预演，不写库。"""
    conn = sqlite3.connect(db_path) if apply else None
    report = {"side": side, "tenant": tenant, "apply": apply,
              "source_types": {}, "map": [], "errors": []}
    try:
        ts = now().replace(microsecond=0).isoformat()
        for i, row in enumerate(rows):
            try:
                _validate_row(row, side, i)
                doc_type = "faq" if (side == "service" and
                                     row.get("doc_type", row.get("kind")) == "faq") else "policy"
                title = str(row["title"])
                if row["source"]["type"] == "public":
                    title = f"{title}（公开数据集派生，合成 QA）"
                content = _content_with_source(row)
                chunks = (chunk_content(doc_type, title, content) if doc_type == "faq"
                          else _factory_chunks(content))
                entry = {"source_doc_id": row["doc_id"], "title": title,
                         "doc_type": doc_type, "source_type": row["source"]["type"],
                         "content_sha256": _sha256_text(content),
                         "chunks": len(chunks)}
                if apply:
                    doc = create_document(conn, tenant, doc_type, title, content,
                                          chunks, now=ts)
                    publish(conn, doc["id"], now=ts)
                    if mark_real:
                        conn.execute("UPDATE knowledge_docs SET synthetic=0 WHERE id=?",
                                     (doc["id"],))
                        conn.commit()
                    entry["kb_id"] = doc["id"]
                    entry["synthetic"] = 0 if mark_real else 1
                report["map"].append(entry)
                st = row["source"]["type"]
                report["source_types"][st] = report["source_types"].get(st, 0) + 1
            except (ImportError_, ValueError) as exc:
                report["errors"].append(f"[{i}] {exc}")
        return report
    finally:
        if conn is not None:
            conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="行业数据导入（opt-in，默认 dry-run）")
    ap.add_argument("--side", choices=sorted(SIDES), required=True)
    ap.add_argument("--input", required=True, help="JSON 文件：{\"rows\":[...]}")
    ap.add_argument("--tenant", required=True)
    ap.add_argument("--db", default=None, help="默认 data/tenants/{tenant}.db")
    ap.add_argument("--dry-run", action="store_true", help="只校验不写库（默认行为）")
    ap.add_argument("--apply", action="store_true", help="显式写库")
    ap.add_argument("--mark-real", action="store_true", help="显式把 synthetic 置 0")
    ap.add_argument("--report", default=None, help="报告输出路径")
    args = ap.parse_args()

    if args.apply and args.dry_run:
        ap.error("--apply 与 --dry-run 互斥")
    if args.mark_real and not args.apply:
        ap.error("--mark-real 需配合 --apply")
    db_path = _safe_db_path(args.db or os.path.join(
        REPO_ROOT, "data", "tenants", f"{args.tenant}.db"))
    payload = json.load(open(args.input, encoding="utf-8"))
    rows = payload.get("rows") if isinstance(payload, dict) else payload
    if not isinstance(rows, list) or not rows:
        ap.error("输入必须是 {\"rows\":[...]} 或非空数组")

    report = import_rows(rows, side=args.side, tenant=args.tenant, db_path=db_path,
                         apply=args.apply, mark_real=args.mark_real)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    if report["errors"]:
        print(f"导入拒绝：{len(report['errors'])} 条校验失败（未判通过）", file=sys.stderr)
        return 1
    print(f"{'已写库' if args.apply else 'dry-run 校验通过'}：{len(report['map'])} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
