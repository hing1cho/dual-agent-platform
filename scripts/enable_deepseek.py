#!/usr/bin/env python3
"""幂等启用 DeepSeek 真模型（demo 部署/本地验证用）。

设计约束：
- key 值不进本脚本、不进库、不进日志：库里 api_key_ref 只存环境变量名
  （默认 MODEL_API_KEY），真实值由启动脚本从 data/tenants/model_api_key.env 读入
  并 export；本脚本只校验该环境变量是否存在，不打印其值。
- 只改指定租户的 tenant_config 行，其余租户零改动（保留 rule_stand_in 基线）。
- 缺 fast_model / quality_model 列时幂等 ALTER TABLE 补齐（老库兼容）。
- 每次启动重复执行结果一致（幂等）；--disable 可将目标租户还原为规则替身。

用法：
  python scripts/enable_deepseek.py                       # 启用 retail_demo_1
  python scripts/enable_deepseek.py --tenant retail_demo_2
  python scripts/enable_deepseek.py --disable             # 还原规则替身
"""
import argparse
import json
import os
import sqlite3
import sys

DEFAULT_DB = "data/tenants/platform.db"
DEFAULT_TENANT = "retail_demo_1"
DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_FAST_MODEL = "deepseek-flash"
DEFAULT_QUALITY_MODEL = "deepseek-flash"
DEFAULT_KEY_REF = "MODEL_API_KEY"

# 只输出非敏感配置字段；绝不输出 api_key_ref 对应环境变量的值。
_REPORT_COLS = ("gateway_mode", "fast_base_url", "quality_base_url",
                "api_key_ref", "rate_limit_rps", "fast_model", "quality_model")


def ensure_columns(conn) -> list:
    """老库缺列时补齐；返回本次新增列名（已存在则不重复加）。"""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(tenant_config)")}
    added = []
    for name in ("fast_model", "quality_model"):
        if name not in cols:
            conn.execute(f"ALTER TABLE tenant_config ADD COLUMN {name} TEXT")
            added.append(name)
    return added


def report(conn, tenant_id: str, added: list) -> dict:
    row = conn.execute(
        "SELECT gateway_mode, fast_base_url, quality_base_url, api_key_ref,"
        " rate_limit_rps, fast_model, quality_model"
        " FROM tenant_config WHERE tenant_id=?", (tenant_id,)).fetchone()
    if row is None:
        raise SystemExit(f"tenant_config 无租户行：{tenant_id}（请先 seed）")
    out = {_REPORT_COLS[i]: row[i] for i in range(len(_REPORT_COLS))}
    out["tenant_id"] = tenant_id
    out["columns_added"] = added
    out["key_value_present"] = bool(os.environ.get(out["api_key_ref"] or ""))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="幂等启用 DeepSeek 真模型")
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--tenant", default=DEFAULT_TENANT)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--fast-model", default=DEFAULT_FAST_MODEL)
    ap.add_argument("--quality-model", default=DEFAULT_QUALITY_MODEL)
    ap.add_argument("--api-key-ref", default=DEFAULT_KEY_REF)
    ap.add_argument("--disable", action="store_true",
                    help="仅把目标租户 gateway_mode 还原为 rule_stand_in")
    args = ap.parse_args()

    if not os.path.exists(args.db):
        raise SystemExit(f"库不存在：{args.db}（请先 seed）")

    conn = sqlite3.connect(args.db)
    try:
        added = ensure_columns(conn)
        if args.disable:
            conn.execute(
                "UPDATE tenant_config SET gateway_mode='rule_stand_in'"
                " WHERE tenant_id=?", (args.tenant,))
        else:
            conn.execute(
                "UPDATE tenant_config SET gateway_mode='model',"
                " fast_base_url=?, quality_base_url=?, fast_model=?,"
                " quality_model=?, api_key_ref=?, updated_at=datetime('now')"
                " WHERE tenant_id=?",
                (args.base_url, args.base_url, args.fast_model,
                 args.quality_model, args.api_key_ref, args.tenant))
        conn.commit()
        print(json.dumps(report(conn, args.tenant, added), ensure_ascii=False,
                         sort_keys=True))
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
