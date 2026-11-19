"""计费计量（F-08）：可计费事件记录。仅白名单事件类型由调用方在对应分支调用。

本模块自行守护计量口径：只有 event_type ∈ BILLABLE_EVENT_TYPES 才入表；
escalated/unresolved/影子模式（shadow_mode=1，T05 chat 链前置拦截）一律不计量
（specs/m4-batch specs.md S1，双保险——main.py 只在 resolved 分支调用）。
**A M4-1 白名单加值**（specs/a-m4-1-cpq tasks T06+CHANGE-PLAN-A4-CPQ-v1 ③，
2026-11-20 用户批准——加法演进）：BILLABLE_EVENT_TYPES=("resolution",
"quote_issued")——B 侧 resolution 语义逐字不变（BILLABLE_EVENT_TYPE 单值常量
保留=closure.py import 零 diff，B 消费面零 diff）；quote_issued=A 报价签发动作
计量（方案 B 双事件，session_id=null 报价操作无会话）。非白名单事件类型照旧
静默忽略。Demo 只计量不收费；真实化：办结+24h 重开回滚+防刷+对账（M4，FR-B09）。

契约 §1 BE- 生效（自 B-S10/M4 计费真实化起生效，specs/m4-batch tasks T01 授权）：
- billable_events 只增列 billing_id TEXT（ALTER TABLE 迁移+幂等；自增 PK 保留
  兼容既有行——既有行 billing_id=NULL）；
- record_event 生成 billing_id=BE-<uuid4.hex[:12]>（ID 一经生成不可复用）；
- 防刷=计量表 request_id 唯一（UNIQUE 索引，迁移幂等）：同 request 重复计量
  违反约束失败，不静默双记。
"""
import datetime
import json
import uuid

BILLABLE_EVENT_TYPE = "resolution"  # B 侧单值常量保留（closure.py import 零 diff）
BILLABLE_EVENT_TYPES = ("resolution", "quote_issued")  # A M4-1 白名单加值（加法演进）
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


def record_event(db, request_id: str, session_id: str, event_type: str,
                 now: datetime.datetime) -> None:
    """向 billable_events 表追加一行计量事件；非白名单事件类型直接忽略（不计量）。

    白名单=BILLABLE_EVENT_TYPES（A M4-1 加值=("resolution","quote_issued")；
    escalated/unresolved 照旧不触发计量 S1）。计量行带 billing_id=
    BE-<uuid4.hex[:12]>（契约 §1）；request_id UNIQUE 防刷。created_at 由调用方
    注入 now（契约 §3 时钟注入+specs.md S8：计费模块零系统取时调用，24h 认账窗
    全部注入 now）——本模块零系统取时（grep 口径零命中）。
    """
    if event_type not in BILLABLE_EVENT_TYPES:
        return  # escalated/unresolved/未知类型不触发计量（S1；A M4-1 白名单加值）
    if now is None:
        raise ValueError("record_event 必须注入 now（契约 §3 时钟注入铁律）")
    ensure_schema(db)  # 幂等迁移（防刷索引+BE- 列就绪）
    db.execute(
        "INSERT INTO billable_events(request_id, session_id, event_type,"
        " created_at, billing_id) VALUES(?,?,?,?,?)",
        (request_id, session_id, event_type,
         now.isoformat(timespec="seconds"),
         BILLING_ID_PREFIX + uuid.uuid4().hex[:12]),
    )
    db.commit()


# ============ M4 T03 月度对账单支撑（specs/m4-batch specs.md S1/design §1） ============
# 授权链=specs/m4-batch tasks T03。阶梯计价（租户级 pricing_tiers JSON，渐进阶梯，
# 超额档递减；末档 up_to=null=溢出价）；demo 只计价不收费（FR-B09/PRD-B §10）。

DEFAULT_TIERS = [{"up_to": None, "unit_cents": 99}]  # 合成演示默认单价（未配置时）


def ensure_pricing_column(conn) -> None:
    """platform.db tenant_config 只增列 pricing_tiers TEXT（幂等迁移）。"""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(tenant_config)")}
    if cols and "pricing_tiers" not in cols:
        conn.execute("ALTER TABLE tenant_config ADD COLUMN pricing_tiers TEXT")
        conn.commit()


def tier_cost_cents(count: int, tiers) -> int:
    """渐进阶梯计价纯函数：count 条办结按 [{"up_to":N,"unit_cents":X}] 分段计价。

    恰 up_to 全按该档；超出部分进下一档；末档 up_to=null=溢出价；up_to 严格递增。
    非法形状（空/缺键/非整数分/递减/null 非末档）ValueError（fail closed）。
    """
    if isinstance(tiers, str):
        tiers = json.loads(tiers)
    if not isinstance(tiers, list) or not tiers:
        raise ValueError("pricing_tiers 必须为非空数组")
    prev_cap = 0
    total = 0
    for i, t in enumerate(tiers):
        if not isinstance(t, dict) or "up_to" not in t or "unit_cents" not in t:
            raise ValueError("pricing_tiers 档位必须含 up_to/unit_cents")
        unit = t["unit_cents"]
        if not isinstance(unit, int) or isinstance(unit, bool) or unit < 0:
            raise ValueError("unit_cents 必须为非负整数分")
        cap = t["up_to"]
        if cap is None:
            if i != len(tiers) - 1:
                raise ValueError("up_to=null 仅限末档")
            portion = max(0, count - prev_cap)
        else:
            if not isinstance(cap, int) or isinstance(cap, bool) or cap <= prev_cap:
                raise ValueError("up_to 必须为严格递增的整数")
            portion = max(0, min(count, cap) - prev_cap)
            prev_cap = cap
        total += portion * unit
    return total
