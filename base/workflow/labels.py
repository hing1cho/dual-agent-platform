"""labels 真值回流表（F-04/D5=A，REF1 T01）：三类真值落库单一出口。

specs/refactor1-batch specs.md S1 / CHANGE-PLAN-REVIEW-2026-11-18-v1 D5=A：
escalated∪reopened∪disputed 三类人工干预真值落库（AUD-10/J1）——
- source 四枚举：reopen（重开原因）/approve（争议处置 resolution）/
  escalation_closed（升级关闭真值：chat 判定 escalated 的重放回写与人工补录）/
  抽检（人工抽检直录）；枚举越界 ValueError（不落库，表都不建——零副作用）；
- synthetic 口径（spec 显式推导，交审计定性）：人工触发/人工直录行=0（D5
  「人工真值/标注角色」列语义），重放回写行=1（S1 第 4 条 J1 判据「重放行全部
  synthetic=1」，铁律 1）；
- 时钟注入（契约 §3）：created_at 只取注入 now，本模块零系统时钟取时调用；
- 表挂载 per-tenant DB（labels 关联本租户 request_id；跨租户 404 存在性
  不泄漏由端点层负责）。
"""
import datetime
import uuid

LABEL_SOURCES = ("reopen", "approve", "escalation_closed", "抽检")
REOPEN_PLACEHOLDER = "（未提供原因）"  # reopen 缺省原因（S1：真值不允许蒸发）

SCHEMA = """
CREATE TABLE IF NOT EXISTS labels(
  id TEXT PRIMARY KEY, request_id TEXT, source TEXT, label TEXT,
  labeler TEXT, created_at TEXT, synthetic INTEGER DEFAULT 1);
CREATE INDEX IF NOT EXISTS idx_labels_request_id ON labels(request_id);
"""


def ensure_labels_table(db) -> None:
    """labels 只增表（IF NOT EXISTS，幂等；任意 sqlite 连接可挂载）。"""
    db.executescript(SCHEMA)


def write_label(db, *, source: str, label: str, labeler: str,
                now: datetime.datetime, request_id: str = None,
                synthetic: int = 1) -> dict:
    """写一行 labels（唯一写入出口）：枚举/label 非空校验，越界 ValueError。

    id=LBL-<uuid 前 12 位>；created_at=注入 now（ISO 秒）；synthetic 显式传参
    （端点回写/直录=0 人工真值，重放回写=1）。request_id 可空（case-only 抽检
    先例 c-blk-005：request_id 可空以证据回溯）。
    """
    if source not in LABEL_SOURCES:
        raise ValueError(f"source 越界（四枚举={LABEL_SOURCES}）: {source!r}")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("label 必备（非空字符串）")
    if not isinstance(labeler, str) or not labeler.strip():
        raise ValueError("labeler 必备（非空字符串）")
    ensure_labels_table(db)
    label_id = f"LBL-{uuid.uuid4().hex[:12]}"
    db.execute("INSERT INTO labels(id, request_id, source, label, labeler,"
               " created_at, synthetic) VALUES(?,?,?,?,?,?,?)",
               (label_id, request_id, source, label, labeler,
                now.isoformat(timespec="seconds"), synthetic))
    db.commit()
    return {"id": label_id, "request_id": request_id, "source": source,
            "label": label, "labeler": labeler, "synthetic": synthetic}
