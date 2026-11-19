#!/usr/bin/env python3
"""ERP/MES 批量导入 CLI（FR-A09，specs/a-m2-knowledge S8/design §6）。

薄壳：argparse 解析 → apps.factory.importers.import_cli（核心逻辑单口径所在，
路由批量端点同源消费）。--source=目录（.csv+.xlsx）；--tenant=租户 id；
--dry-run 只出报告零入库。可被外部调度器/cron 调用（Demo 无常驻进程——
诚实矩阵标注）；invalid 行=stderr 失败摘要+报告文件（脏数据零入库），
退出码 0=导入流程完成（告警语义，D-T08-2 登记）；source 无文件/路径错误=2。
"""
import argparse
import os
import sys

from apps.factory.importers import DEFAULT_REPORT_DIR, import_cli

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", required=True,
                    help="导入源目录（含 .csv/.xlsx）")
    ap.add_argument("--tenant", default="factory_demo", help="租户 id")
    ap.add_argument("--dry-run", action="store_true",
                    help="只出报告零入库")
    ap.add_argument("--report-dir", default=DEFAULT_REPORT_DIR)
    args = ap.parse_args(argv)
    tenant_db = os.path.join(REPO_ROOT, "data", "tenants",
                             f"{args.tenant}.db")
    if not os.path.exists(tenant_db):
        print(f"factory_import: 租户库不存在 {tenant_db}（先跑种子）",
              file=sys.stderr)
        return 2
    try:
        rep = import_cli(args.source, tenant_db=tenant_db,
                         tenant_id=args.tenant, dry_run=args.dry_run,
                         report_dir=args.report_dir)
    except ValueError as e:
        print(f"factory_import: {e}", file=sys.stderr)
        return 2
    mode = "dry-run" if rep["dry_run"] else "导入"
    print(f"factory_import {mode}完成：{rep['ok']} 入库 / {rep['invalid']} 失败 / "
          f"{rep['skipped']} 跳过（合成演示数据，报告见 {args.report_dir}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
