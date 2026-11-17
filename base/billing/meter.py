"""计费计量（F-08）：可计费事件记录。仅 status=resolved 时由 main.py 调用（design §6）。

本模块自行守护计量口径：只有 event_type="resolution"（判定 resolved）才入表；
escalated/unresolved/影子模式（shadow_mode=1，T05 chat 链前置拦截）一律不计量
（specs/m4-batch specs.md S1，双保险——main.py 只在 resolved 分支调用）。
Demo 只计量不收费；真实化：办结+24h 重开回滚+防刷+对账（M4，FR-B09）。

契约 §1 BE- 生效（自 B-S10/M4 计费真实化起生效，specs/m4-batch tasks T01 授权）：
- billable_events 只增列 billing_id TEXT（ALTER TABLE 迁移+幂等；自增 PK 保留
  兼容既有行——既有行 billing_id=NULL）；
- record_event 生成 billing_id=BE-<uuid4.hex[:12]>（ID 一经生成不可复用）；
- 防刷=计量表 request_id 唯一（UNIQUE 索引，迁移幂等）：同 request 重复计量
  违反约束失败，不静默双记。
"""
import datetime
import uuid

BILLABLE_EVENT_TYPE = "resolution"
BILLING_ID_PREFIX = "BE-"

# 迁移目标形状：种子 schema（切片 1）+ billing_id 只增列（契约 §1 BE-）
_TABLE_SQL = ("CREATE TABLE IF NOT EXISTS billable_events("
              " id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT,"
              " session_id TEXT, event_type TEXT, created_at TEXT,"
              " billing_id TEXT)")
# 防刷 UNIQUE 索引（request_id 唯一；回滚=行删除后同 request 重放可再计量）
_UNIQUE_SQL = ("CREATE UNIQUE INDEX IF NOT EXISTS ux_billable_events_request"
               " ON billable_events(request_id)")


def ensure_schema(db) -> None:
    """billing_id 只增列迁移+防刷 UNIQUE 索引（幂等，可对任意形态库重复调用）。

    三形态：旧 schema 表（ALTER ADD COLUMN）/新 schema 表（零改动）/表不存在
    （建表即含新列）。既有行 billing_id=NULL（兼容，不计入 BE- 全量口径）。
    """
    cols = {r[1] for r in db.execute("PRAGMA table_info(billable_events)")}
    if not cols:
        db.execute(_TABLE_SQL)
    elif "billing_id" not in cols:
        db.execute("ALTER TABLE billable_events ADD COLUMN billing_id TEXT")
    db.execute(_UNIQUE_SQL)
    db.commit()


def record_event(db, request_id: str, session_id: str, event_type: str) -> None:
    """向 billable_events 表追加一行计量事件；非 resolution 事件类型直接忽略（不计量）。

    计量行带 billing_id=BE-<uuid4.hex[:12]>（契约 §1）；request_id UNIQUE 防刷。
    """
    if event_type != BILLABLE_EVENT_TYPE:
        return  # escalated/unresolved 不触发计量（S1）
    ensure_schema(db)  # 幂等迁移（防刷索引+BE- 列就绪）
    db.execute(
        "INSERT INTO billable_events(request_id, session_id, event_type,"
        " created_at, billing_id) VALUES(?,?,?,?,?)",
        (request_id, session_id, event_type,
         datetime.datetime.now().isoformat(timespec="seconds"),
         BILLING_ID_PREFIX + uuid.uuid4().hex[:12]),
    )
    db.commit()
