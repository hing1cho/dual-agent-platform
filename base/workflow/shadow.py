"""影子模式配置（F-07/FR-B10，specs/m4-batch specs.md S3/design §3，tasks T05）。

tenant_config 只增列迁移（幂等）：shadow_mode INTEGER DEFAULT 0（缺省 0=既有
行为逐字）+ shadow_threshold REAL DEFAULT 0.8（达标阈值可配，T09 影子报告消费）。
chat 链零计量/零外发拦截在 apps/service/main.py（装配层），本模块只承载配置
读写与迁移；零系统时钟取时调用（时钟注入铁律，业务目录 grep 口径维持零命中）。
"""
import sqlite3

SHADOW_MODE_DEFAULT = 0
SHADOW_THRESHOLD_DEFAULT = 0.8


def ensure_shadow_columns(conn: sqlite3.Connection) -> None:
    """platform.db tenant_config 只增列 shadow_mode/shadow_threshold（幂等）。"""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(tenant_config)")}
    if cols:
        if "shadow_mode" not in cols:
            conn.execute("ALTER TABLE tenant_config ADD COLUMN shadow_mode "
                         f"INTEGER DEFAULT {SHADOW_MODE_DEFAULT}")
        if "shadow_threshold" not in cols:
            conn.execute("ALTER TABLE tenant_config ADD COLUMN shadow_threshold "
                         f"REAL DEFAULT {SHADOW_THRESHOLD_DEFAULT}")
        conn.commit()


def shadow_config(conn: sqlite3.Connection, tenant_id: str) -> dict:
    """读租户影子配置：{"mode": 0|1, "threshold": float}；缺省=off/0.8。"""
    ensure_shadow_columns(conn)
    row = conn.execute(
        "SELECT shadow_mode, shadow_threshold FROM tenant_config"
        " WHERE tenant_id=?", (tenant_id,)).fetchone()
    if row is None:
        return {"mode": SHADOW_MODE_DEFAULT,
                "threshold": SHADOW_THRESHOLD_DEFAULT}
    return {"mode": int(row[0] or 0),
            "threshold": float(row[1]) if row[1] is not None
            else SHADOW_THRESHOLD_DEFAULT}


# 影子响应前缀（specs.md S3：answer 明示"影子建议（不对外发送）"；唯一来源，
# main.py chat 链与本模块测试同源引用）
SHADOW_ANSWER_PREFIX = "影子建议（不对外发送，合成演示数据）"
