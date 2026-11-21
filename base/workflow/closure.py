"""售后状态机（F-07，B-S8 T01/T02）：纯函数 reducer + DDL，specs/m3-batch-bs8s9 design §1。

时钟注入铁律（契约 §3）：全部时效判断用注入的 now/closed_at（datetime），
本模块零系统时钟取时调用（tests/test_closure_state.py grep 断言守护）。

状态全集（design §1）：accepted|verifying|processing|closed|reopened。
reopened=办结后 24h 内重开回滚的再处理态（specs.md S2"回滚至处理中"的
落地口径：迁移目标名取 DDL 枚举 reopened，计费/办结语义与 processing 一致，
可再处理/再办结）。

合法迁移全图（穷举测试守护）：
    (初始)  --accept-->  accepted  --verify-->  verifying  --process-->  processing
    processing --close--> closed --reopen(窗口内)--> reopened --process--> processing
                                                      reopened --close--> closed
窗口外重开/其余一切迁移 → IllegalTransition（窗口外重开走转人工通道，不迁移）。

refunds.initiator 列：design §1 DDL 未含，为 T04 审批分离绑定校验
（发起主体≠审批主体）所需加列（只增不减，RETURN 偏差清单申报）。
"""
import datetime

from base.billing.meter import BILLABLE_EVENT_TYPE  # 计费事件类型单一来源（F-08）

REOPEN_WINDOW = datetime.timedelta(hours=24)

STATES = ("accepted", "verifying", "processing", "closed", "reopened")

# 合法迁移表（reopen 因时效窗口单独处理，不进本表）
TRANSITIONS = {
    None: {"accept": "accepted"},
    "accepted": {"verify": "verifying"},
    "verifying": {"process": "processing"},
    "processing": {"close": "closed"},
    "reopened": {"process": "processing", "close": "closed"},
}

# design §1 DDL 逐字 + refunds.initiator 加列（T04 审批绑定，见模块 docstring）
# + refunds.order_id 加列（SEC1 T02/S3 订单级守卫承载列——只加列=加法演进，
# CHANGE-PLAN-SEC1-v1 ②③ 授权；存量库迁移=ensure_schema 防御式 ALTER）
SCHEMA = """
CREATE TABLE IF NOT EXISTS after_sales(
  id TEXT PRIMARY KEY, session_id TEXT, order_id TEXT, state TEXT,
  opened_at TEXT, closed_at TEXT, refund_cents INTEGER, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS refunds(
  request_id TEXT PRIMARY KEY, after_sales_id TEXT, order_id TEXT,
  amount_cents INTEGER, status TEXT, initiator TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS disputes(
  id TEXT PRIMARY KEY, request_id TEXT, reason TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS handoffs(
  id TEXT PRIMARY KEY, session_id TEXT, summary TEXT, created_at TEXT);
"""


class IllegalTransition(Exception):
    """非法状态迁移（含窗口外重开）：调用方映射 422/转人工通道，不由本模块决定。"""


def iso(ts: datetime.datetime) -> str:
    """注入时钟→ISO8601 存储串（契约 §3 naive 本地时间）。"""
    return ts.isoformat(timespec="seconds")


def transition(state, event: str, now: datetime.datetime,
               closed_at: datetime.datetime = None) -> str:
    """纯函数 reducer：transition(state, event, now) -> 新状态。

    时效判断只用注入 now 与 closed_at；closed/reopen 以外参数组合查迁移表，
    未登记即非法（fail closed）。
    """
    if event == "reopen":
        if state != "closed" or closed_at is None:
            raise IllegalTransition(f"非法迁移: {state!r} + {event!r}（缺办结时刻）")
        if now - closed_at >= REOPEN_WINDOW:
            raise IllegalTransition("重开超窗（≥24h），应转人工通道")
        return "reopened"
    target = TRANSITIONS.get(state, {}).get(event)
    if target is None:
        raise IllegalTransition(f"非法迁移: {state!r} + {event!r}")
    return target


def ensure_schema(db) -> None:
    """design §1 四表（IF NOT EXISTS，幂等；种子脚本不动——运行期建表）。

    refunds.order_id 加列迁移（SEC1 T02，幂等防御式：存量库缺列即 ALTER——
    shadow.ensure_shadow_columns 先例；列语义=订单级守卫承载列，S3）。
    """
    db.executescript(SCHEMA)
    cols = {r[1] for r in db.execute("PRAGMA table_info(refunds)")}
    if cols and "order_id" not in cols:
        db.execute("ALTER TABLE refunds ADD COLUMN order_id TEXT")
        db.commit()


def create_after_sales(db, after_sales_id: str, session_id: str, order_id: str,
                       opened_at, synthetic: int = 1) -> None:
    """建单（未受理初始态=state NULL，与 reducer 初始键 None 对齐）。

    opened_at 接受 datetime 或 ISO 字符串；入库前显式预转 ISO 字符串绑定
    （A8 修复，M3 SIGNOFF 裁定 5：sqlite 默认 datetime adapter 自 Python 3.12
    起弃用——绑定前预转消 warnings 4→0，调用方与断言零改动，
    specs/m4-batch tasks T12）。
    """
    opened_at_s = (opened_at.isoformat(timespec="seconds")
                   if isinstance(opened_at, datetime.datetime) else str(opened_at))
    db.execute(
        "INSERT INTO after_sales(id, session_id, order_id, state, opened_at,"
        " closed_at, refund_cents, synthetic) VALUES(?,?,?,NULL,?,NULL,NULL,?)",
        (after_sales_id, session_id, order_id, opened_at_s, synthetic))
    db.commit()


def get_after_sales(db, after_sales_id: str):
    """取工单行；不存在返回 None（存在性判定由调用方负责）。"""
    return db.execute(
        "SELECT id, session_id, order_id, state, opened_at, closed_at,"
        " refund_cents, synthetic FROM after_sales WHERE id=?",
        (after_sales_id,)).fetchone()


def apply_event(db, after_sales_id: str, event: str,
                now: datetime.datetime) -> str:
    """迁移落库：读当前状态与 closed_at → reducer → UPDATE。

    close 事件写 closed_at=now；reopen 不回写 closed_at（原办结时刻保留审计）。
    返回新状态；非法迁移原样抛 IllegalTransition（调用方先捕获再决定响应，
    不产生任何写操作）。
    """
    row = get_after_sales(db, after_sales_id)
    if row is None:
        raise IllegalTransition(f"工单不存在: {after_sales_id!r}")
    _, _session_id, _order_id, state, _opened_at, closed_at_s, _refund, _syn = row
    closed_at = (datetime.datetime.fromisoformat(closed_at_s)
                 if closed_at_s else None)
    new_state = transition(state, event, now, closed_at=closed_at)
    if event == "close":
        db.execute("UPDATE after_sales SET state=?, closed_at=? WHERE id=?",
                   (new_state, iso(now), after_sales_id))
    else:
        db.execute("UPDATE after_sales SET state=? WHERE id=?",
                   (new_state, after_sales_id))
    db.commit()
    return new_state


def reopen_after_sales(db, after_sales_id: str, now: datetime.datetime) -> dict:
    """办结后 24h 内重开（T02，specs.md S2；SEC1 T05/S6 归因粒度）：状态回滚
    （reopened）+ 办结计数回滚。

    - reducer 迁移非法（超窗/非 closed/未知工单）→ 原样抛 IllegalTransition，
      零写操作（先迁移后回滚：迁移成功才动 billable_events）；
    - 计费回滚=**after_sales 归因粒度**（SEC1 specs.md S6/变更单③）：回滚集合=
      该售后单关联 refunds 行（refunds.after_sales_id=本单）的 request_id 所指
      resolution 计费事件——非整 session 全删（审计 live 探针：重开一张售后单
      删掉整个会话计量事件=误删他单，修复）；无 refunds 关联 → rolled_back=[]
      （无归因证据不回滚，诚实边界）；
    - 返回 {after_sales_id, state, session_id, rolled_back:[request_id]}；
      调用方以 recompute(audit, tenant, exclude_requests=rolled_back) 对账（误差 0，
      排除口径=同款归因 request 集合）。
    """
    row = get_after_sales(db, after_sales_id)
    if row is None:
        raise IllegalTransition(f"工单不存在: {after_sales_id!r}")
    session_id = row[1]
    new_state = apply_event(db, after_sales_id, "reopen", now)
    attributed = [r[0] for r in db.execute(
        "SELECT request_id FROM refunds WHERE after_sales_id=?",
        (after_sales_id,)).fetchall()]
    rolled = []
    for rid in attributed:
        if db.execute("SELECT 1 FROM billable_events WHERE request_id=?"
                      " AND event_type=?",
                      (rid, BILLABLE_EVENT_TYPE)).fetchone():
            rolled.append(rid)
    db.executemany("DELETE FROM billable_events WHERE request_id=?",
                   [(r,) for r in rolled])
    db.commit()
    return {"after_sales_id": after_sales_id, "state": new_state,
            "session_id": session_id, "rolled_back": rolled}
