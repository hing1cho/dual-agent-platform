#!/usr/bin/env python3
"""线上 badcase 回流：登记真实 badcase + 导出回归用例（零网络）。

- --add：把线上发现的 badcase 写进 data/badcases.db，synthetic=0（人工真值）
- --export：把 synthetic=0 的行导出成 R-BC- 前缀回归用例，与 S- 合成集分母隔离
- 不改受保护脚本、不联网、不读凭据；导出物放 data/eval/（gitignore 保护私藏）

用法：
  .venv/bin/python scripts/badcase_to_eval.py --add \
    --case-id R-BC-001 --attribution 判定错 \
    --evidence '真实会话：...；期望 escalated，实际 resolved' --request-id REQ-xxx
  .venv/bin/python scripts/badcase_to_eval.py --export
"""
import argparse
import hashlib
import json
import os
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from base.clock import now  # noqa: E402

DB_PATH = os.path.join(REPO_ROOT, "data", "badcases.db")
OUT_PATH = os.path.join(REPO_ROOT, "data", "eval", "real_badcase_cases.json")


def _case_id_valid(cid: str) -> bool:
    return cid.startswith("R-BC-") and len(cid) > 5 and " " not in cid


def add(case_id: str, attribution: str, evidence: str, request_id: str) -> int:
    if not _case_id_valid(case_id):
        print("case_id 必须 R-BC- 前缀（真实集分母隔离）", file=sys.stderr)
        return 2
    if not attribution.strip() or not evidence.strip():
        print("attribution 与 evidence 不能为空", file=sys.stderr)
        return 2
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            "INSERT OR REPLACE INTO badcases"
            "(id,case_id,request_id,attribution,evidence,created_at,synthetic)"
            " VALUES(?,?,?,?,?,?,0)",
            (hashlib.sha256((case_id + evidence).encode()).hexdigest()[:16],
             case_id, request_id or "", attribution, evidence,
             now().replace(microsecond=0).isoformat()))
        conn.commit()
        print(f"已登记真实 badcase: {case_id} (synthetic=0)")
        return 0
    finally:
        conn.close()


def export() -> int:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT case_id,request_id,attribution,evidence,created_at,synthetic"
            " FROM badcases WHERE synthetic=0 ORDER BY created_at, case_id").fetchall()
    finally:
        conn.close()
    cases = [{"case_id": r[0], "request_id": r[1], "attribution": r[2],
              "evidence": r[3], "created_at": r[4]} for r in rows]
    out = {
        "name": "R-BC 真实 badcase 回归集",
        "denominator": "R-BC- 真实集；与 S- 合成集、G- 黄金集分母隔离",
        "source": "线上回流人工真值（synthetic=0）",
        "generated_at": now().replace(microsecond=0).isoformat(),
        "count": len(cases),
        "cases": cases,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({"exported": OUT_PATH, "count": len(cases)},
                     ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="badcase 回流")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--add", action="store_true")
    g.add_argument("--export", action="store_true")
    ap.add_argument("--case-id", default="")
    ap.add_argument("--request-id", default="")
    ap.add_argument("--attribution", default="")
    ap.add_argument("--evidence", default="")
    args = ap.parse_args()
    if args.add:
        return add(args.case_id, args.attribution, args.evidence, args.request_id)
    return export()


if __name__ == "__main__":
    sys.exit(main())
