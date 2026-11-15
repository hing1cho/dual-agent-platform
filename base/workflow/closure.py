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
SCHEMA = """
CREATE TABLE IF NOT EXISTS after_sales(
  id TEXT PRIMARY KEY, session_id TEXT, order_id TEXT, state TEXT,
  opened_at TEXT, closed_at TEXT, refund_cents INTEGER, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS refunds(
  request_id TEXT PRIMARY KEY, after_sales_id TEXT, amount_cents INTEGER,
  status TEXT, initiator TEXT, created_at TEXT);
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
    """design §1 四表（IF NOT EXISTS，幂等；种子脚本不动——运行期建表）。"""
    db.executescript(SCHEMA)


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
