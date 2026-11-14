"""计量桩（F-08）：可计费事件记录。仅 status=resolved 时由 main.py 调用（design §6）。

本模块自行守护计量口径：只有 event_type="resolution"（判定 resolved）才入表；
escalated/unresolved 一律不计量（specs.md S3，双保险——main.py 只在 resolved 分支调用）。
Demo 只计量不收费；真实化：办结+24h 重开回滚+防刷（M3，FR-B05/B09）。
"""
import datetime

BILLABLE_EVENT_TYPE = "resolution"


def record_event(db, request_id: str, session_id: str, event_type: str) -> None:
    """向 billable_events 表追加一行计量事件；非 resolution 事件类型直接忽略（不计量）。"""
    if event_type != BILLABLE_EVENT_TYPE:
        return  # escalated/unresolved 不触发计量（S3）
    db.execute(
        "INSERT INTO billable_events(request_id, session_id, event_type, created_at) "
        "VALUES(?,?,?,?)",
        (request_id, session_id, event_type,
         datetime.datetime.now().isoformat(timespec="seconds")),
    )
    db.commit()
