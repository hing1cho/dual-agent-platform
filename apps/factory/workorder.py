"""设备工单对象+状态机（A M4-2 T03，specs/a-m4-2-ops-team-roi S2/design §2；FR-A12）。

状态机（design §2 纯函数 reducer，穷举测试守护）：
    reported --diagnose--> diagnosed（检索+处置建议落库 fix_plan/fix_citations）
    reported/diagnosed --confirm_fix--> fix_confirmed（处置摘要必填=回填素材）
    fix_confirmed --close_visit--> closed（回访通过；closed=终态零出口）
    其余一切迁移=IllegalTransition（**双步办结门**：未 confirm_fix 直接 close
    非法——处置确认+回访通过缺一不闭合，S2）。

ID=MW-<租户号>-<4 位序>（契约 §1 精神；**与 A M3 补录工单 WO- 前缀不撞**，两域
独立状态机：本模块不触 B closure.py、不与 replenish 状态机混用——域隔离，衔接
仅一处=零命中拒答转补录 replenish.open_ticket 复用[端点层 T04]）。

时钟注入（契约 §3）：created_at/fix_confirmed_at/closed_at=注入 now；本模块零
系统取时调用（tests/factory 判据承载）。DDL=apps/factory 自持（design §2 逐字
列集+fix_plan/fix_citations JSON 列）；seed.py 与端点共用 ensure 幂等建表
（replenish/ratecard 先例）。
"""
import json
import re

WORKORDERS_DDL = """
CREATE TABLE IF NOT EXISTS factory_workorders(
  id TEXT PRIMARY KEY, tenant_id TEXT, equipment_id TEXT, fault_desc TEXT,
  status TEXT, fix_plan TEXT, fix_citations TEXT, fix_summary TEXT,
  replenish_ticket_id TEXT, created_request_id TEXT, created_at TEXT,
  fix_confirmed_at TEXT, closed_at TEXT, synthetic INTEGER);
"""

STATES = ("reported", "diagnosed", "fix_confirmed", "closed")
TRANSITIONS = {
    "reported": {"diagnose": "diagnosed", "confirm_fix": "fix_confirmed"},
    "diagnosed": {"diagnose": "diagnosed", "confirm_fix": "fix_confirmed"},
    "fix_confirmed": {"close_visit": "closed"},
    "closed": {},  # 终态（签发即终态同构：closed 无出口，重复 close=Illegal）
}

_COLUMNS = ("id", "tenant_id", "equipment_id", "fault_desc", "status",
            "fix_plan", "fix_citations", "fix_summary", "replenish_ticket_id",
            "created_request_id", "created_at", "fix_confirmed_at",
            "closed_at", "synthetic")


class IllegalTransition(Exception):
    """非法状态迁移（closed 终态/双步门违例/未知事件）：调用方映射 422。"""


class WorkOrderNotFound(KeyError):
    """工单不存在或不属本租户：端点映射 404 存在性不泄漏（QuoteNotFound 同族）。"""


def ensure_workorder_schema(db) -> None:
    """幂等建表（apps/factory 自持；seed.py 与端点共用）。"""
    db.executescript(WORKORDERS_DDL)


def _tenant_no(tenant_id: str) -> str:
    n = re.search(r"(\d+)$", tenant_id)
    return n.group(1) if n else "0"


def _next_workorder_id(db, tenant_id: str) -> str:
    """MW-<租户号>-<4 位序>；序号只增不复用（契约 §1，quotes/replenish 同款规则）。"""
    row = db.execute(
        "SELECT MAX(CAST(SUBSTR(id, -4) AS INTEGER)) FROM factory_workorders"
        " WHERE tenant_id=?", (tenant_id,)).fetchone()
    seq = (row[0] or 0) + 1
    return f"MW-{_tenant_no(tenant_id)}-{seq:04d}"


def transition_workorder(state, event: str) -> str:
    """纯函数 reducer（design §2）：查迁移表，未登记即 IllegalTransition。"""
    target = TRANSITIONS.get(state, {}).get(event)
    if target is None:
        raise IllegalTransition(f"非法迁移: {state!r} + {event!r}")
    return target


def _to_row(row) -> dict:
    d = dict(zip(_COLUMNS, row))
    d["fix_citations"] = json.loads(d["fix_citations"]) \
        if d["fix_citations"] else None
    return d


def _get_workorder(db, tenant_id: str, workorder_id: str) -> dict:
    row = db.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM factory_workorders"
        " WHERE id=? AND tenant_id=?", (workorder_id, tenant_id)).fetchone()
    if row is None:
        raise WorkOrderNotFound(workorder_id)  # 跨租户与未知同响应（存在性不泄漏）
    return _to_row(row)


def get_workorder(db, tenant_id: str, workorder_id: str) -> dict:
    """本租户工单行（dict）；不存在/跨租户 → WorkOrderNotFound。"""
    return _get_workorder(db, tenant_id, workorder_id)


def list_workorders(db, tenant_id: str) -> list:
    """本租户工单列表（tenant 谓词入库查询；id 序确定性）。"""
    rows = db.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM factory_workorders"
        " WHERE tenant_id=? ORDER BY id", (tenant_id,)).fetchall()
    return [_to_row(r) for r in rows]


def create_workorder(db, tenant_id: str, equipment_id: str, fault_desc: str,
                     request_id: str, now) -> dict:
    """创建（S2）：MW- ID；status=reported；必填 equipment_id/fault_desc
    （fail closed ValueError，端点映射 422）；created_at=注入 now。"""
    if not isinstance(equipment_id, str) or not equipment_id.strip():
        raise ValueError("equipment_id 必填（fail closed）")
    if not isinstance(fault_desc, str) or not fault_desc.strip():
        raise ValueError("fault_desc 必填（fail closed）")
    wo_id = _next_workorder_id(db, tenant_id)
    db.execute(
        "INSERT INTO factory_workorders(id, tenant_id, equipment_id, fault_desc,"
        " status, fix_plan, fix_citations, fix_summary, replenish_ticket_id,"
        " created_request_id, created_at, fix_confirmed_at, closed_at, synthetic)"
        " VALUES(?,?,?,?,'reported',NULL,NULL,NULL,NULL,?,?,NULL,NULL,1)",
        (wo_id, tenant_id, equipment_id, fault_desc.strip(), request_id, now))
    db.commit()
    return _get_workorder(db, tenant_id, wo_id)


def apply_diagnosis(db, tenant_id: str, workorder_id: str, fix_plan: str,
                    citations: list, now) -> dict:
    """诊断（S2 suggest 落库）：reported/diagnosed→diagnosed；fix_plan+引用
    JSON 列落库（再诊断=幂等刷新同状态）；时钟注入不涉（诊断不落时间列）。"""
    row = _get_workorder(db, tenant_id, workorder_id)
    new_state = transition_workorder(row["status"], "diagnose")
    db.execute(
        "UPDATE factory_workorders SET status=?, fix_plan=?, fix_citations=?"
        " WHERE id=?",
        (new_state, fix_plan,
         json.dumps(citations, ensure_ascii=False, sort_keys=True), workorder_id))
    db.commit()
    return _get_workorder(db, tenant_id, workorder_id)


def confirm_fix(db, tenant_id: str, workorder_id: str, fix_summary: str,
                now) -> dict:
    """处置确认（S2）：reported/diagnosed→fix_confirmed；处置摘要必填（后续
    回填素材）；fix_confirmed_at=注入 now。closed 终态再确认=IllegalTransition。"""
    if not isinstance(fix_summary, str) or not fix_summary.strip():
        raise ValueError("处置摘要必填（fail closed，回填素材）")
    row = _get_workorder(db, tenant_id, workorder_id)
    new_state = transition_workorder(row["status"], "confirm_fix")
    db.execute(
        "UPDATE factory_workorders SET status=?, fix_summary=?,"
        " fix_confirmed_at=? WHERE id=?",
        (new_state, fix_summary.strip(), now, workorder_id))
    db.commit()
    return _get_workorder(db, tenant_id, workorder_id)


def link_replenish_ticket(db, tenant_id: str, workorder_id: str,
                          ticket_id: str) -> None:
    """MW→WO 衔接（proposal design §2：两域工单衔接点仅此一处——零命中拒答转
    补录时工单行引用补录单 id；端点层 T04 调用）。"""
    _get_workorder(db, tenant_id, workorder_id)
    db.execute(
        "UPDATE factory_workorders SET replenish_ticket_id=? WHERE id=?",
        (ticket_id, workorder_id))
    db.commit()


def close_visit(db, tenant_id: str, workorder_id: str, now) -> dict:
    """回访办结（S2 两步门）：仅 fix_confirmed→closed（未 confirm 直接 close=
    IllegalTransition 缺处置确认不闭合）；closed_at=注入 now。"""
    row = _get_workorder(db, tenant_id, workorder_id)
    new_state = transition_workorder(row["status"], "close_visit")
    db.execute(
        "UPDATE factory_workorders SET status=?, closed_at=? WHERE id=?",
        (new_state, now, workorder_id))
    db.commit()
    return _get_workorder(db, tenant_id, workorder_id)
