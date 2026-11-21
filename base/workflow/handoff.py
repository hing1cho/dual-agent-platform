"""转人工上下文交接与 SLA（FR-B06，B-S8 T05）：handoffs 行 + SLA 超时审计。

specs/m3-batch-bs8s9 specs.md S5 / design §4：
- escalated → handoffs 行：摘要=会话文本截断（200 字上限）+判定依据=pack hits
  （jsonl 序列化进 summary 列，design §1 handoffs 表四列形状）；
- SLA 阈值常量 24h、注入 now（契约 §3 铁律）：交接单存在时长 > 24h → 审计事件
  sla_breach，detail 形状（design §4 登记，契约 §6 加 step）：
  {"session_id", "hours_overdue"}；恰 24h 未超（严格大于才超时）；
  未超时不写任何审计行。同会话多交接单取最早一条（最严口径）。
"""
import datetime
import json
import uuid

from base.audit.log import log_step
from base.workflow.closure import iso

HANDOFF_SLA_HOURS = 24  # SLA 阈值（design §4 常量，注入 now 比较）
SUMMARY_MAX_LEN = 200   # 会话文本截断上限
DEFAULT_AUDIT_PATH = "logs/audit.jsonl"


def make_summary(chat_text: str, hits: list) -> str:
    """交接单摘要：会话文本截断 + 判定依据（pack hits）序列化。"""
    text = chat_text[:SUMMARY_MAX_LEN]
    return f"{text}\n判定依据: {json.dumps(hits, ensure_ascii=False)}"


def create_handoff(db, session_id: str, now: datetime.datetime, *,
                   chat_text: str, hits: list) -> dict:
    """escalated 交接单：写 handoffs 行，返回 {id, session_id, summary}。"""
    handoff_id = f"HO-{uuid.uuid4().hex[:12]}"
    summary = make_summary(chat_text, hits)
    db.execute("INSERT INTO handoffs(id, session_id, summary, created_at)"
               " VALUES(?,?,?,?)",
               (handoff_id, session_id, summary, iso(now)))
    db.commit()
    return {"id": handoff_id, "session_id": session_id, "summary": summary}


def check_handoff_sla(db, session_id: str, now: datetime.datetime,
                      tenant_id: str = None,
                      audit_path: str = DEFAULT_AUDIT_PATH):
    """SLA 检查（注入 now）：该会话最早交接单存在时长 > 24h → 超时。

    返回 (breached, hours_overdue)；超时写 1 行 sla_breach 审计（detail 形状
    design §4 逐字；SEC1 S10：tenant_id 行级在场=按租户导出可过滤——调用点
    补传）；未超时不写。会话无交接单 → (False, None)。
    """
    row = db.execute(
        "SELECT created_at FROM handoffs WHERE session_id=? ORDER BY created_at"
        " LIMIT 1", (session_id,)).fetchone()
    if row is None:
        return False, None
    created_at = datetime.datetime.fromisoformat(row[0])
    elapsed = now - created_at
    if elapsed <= datetime.timedelta(hours=HANDOFF_SLA_HOURS):
        return False, None
    hours_overdue = round(elapsed.total_seconds() / 3600.0
                          - HANDOFF_SLA_HOURS, 4)
    log_step(None, tenant_id, session_id, "sla_breach",
             {"session_id": session_id, "hours_overdue": hours_overdue},
             path=audit_path)
    return True, hours_overdue
