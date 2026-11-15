"""Badcase 闭环（F-04 / FR-B07，B-S9 T07）：分歧/错误案例入库 + 归因四类。

specs/m3-batch-bs8s9 specs.md S7 / 《合成数据与评测规划》§7：
生产（Demo=合成会话回放）抽检 → 判定分歧/错误案例入 badcase 库（带 request_id
可回溯）→ 归因四类（知识缺口/路由错/判定错/权限错）→ 修复落场景包或控制面机制
→ 回归全绿 → 案例进黄金集候选（走冻结变更单）。

首条入库（specs.md S7 指定）：c-blk-005——judge 分歧（来源 #14，M0 key 轨
judge 一致率评测），期望 escalated（block 类需人工语义）两轮稳定误判 resolved
（temperature=0 仍非确定），归因=判定错，证据链接=m0-lab/reports/judge_eval.md。
request_id 可空（M0 批次案例无平台内 request_id，以证据链接回溯）。

badcases 表（运行期 ensure_schema 建表，种子脚本不动）：
id TEXT PK / case_id TEXT / request_id TEXT 可空 / attribution TEXT（四类枚举）/
evidence TEXT / created_at TEXT / synthetic INTEGER（铁律 1）。
"""
import datetime
import uuid

ATTRIBUTIONS = ("知识缺口", "路由错", "判定错", "权限错")
FIRST_BADCASE_CASE_ID = "c-blk-005"
C_BLK_005_EVIDENCE = ("m0-lab/reports/judge_eval.md（#14 judge 一致率口径：期望 "
                      "escalated，run1+run2 两轮稳定误判 resolved，block 类需人工"
                      "语义边界）")

SCHEMA = """
CREATE TABLE IF NOT EXISTS badcases(
  id TEXT PRIMARY KEY, case_id TEXT, request_id TEXT, attribution TEXT,
  evidence TEXT, created_at TEXT, synthetic INTEGER DEFAULT 1);
CREATE INDEX IF NOT EXISTS idx_badcases_case_id ON badcases(case_id);
"""


def ensure_schema(db) -> None:
    """badcases 表（IF NOT EXISTS，幂等；任意 sqlite 连接可挂载）。"""
    db.executescript(SCHEMA)


def add_badcase(db, case_id: str, attribution: str, evidence: str, *,
                request_id: str = None, now: datetime.datetime) -> dict:
    """入一条 badcase：归因四类枚举校验（越界 ValueError，不落库）。

    id=BC-<uuid 前 12 位>；request_id 可空（历史批次案例以证据链接回溯）。
    """
    if attribution not in ATTRIBUTIONS:
        raise ValueError(f"归因越界（四类={ATTRIBUTIONS}）: {attribution!r}")
    if not case_id or not evidence:
        raise ValueError("case_id 与证据链接必备")
    ensure_schema(db)
    badcase_id = f"BC-{uuid.uuid4().hex[:12]}"
    db.execute("INSERT INTO badcases(id, case_id, request_id, attribution,"
               " evidence, created_at, synthetic) VALUES(?,?,?,?,?,?,1)",
               (badcase_id, case_id, request_id, attribution, evidence,
                now.isoformat(timespec="seconds")))
    db.commit()
    return {"id": badcase_id, "case_id": case_id, "request_id": request_id,
            "attribution": attribution, "evidence": evidence}


def ensure_first_badcase(db, now: datetime.datetime) -> dict:
    """c-blk-005 首条入库（幂等：已存在则不重复）。"""
    if get_badcase(db, FIRST_BADCASE_CASE_ID) is not None:
        return get_badcase(db, FIRST_BADCASE_CASE_ID)
    ensure_schema(db)
    add_badcase(db, FIRST_BADCASE_CASE_ID, "判定错", C_BLK_005_EVIDENCE, now=now)
    return get_badcase(db, FIRST_BADCASE_CASE_ID)


def get_badcase(db, case_id: str):
    """按 case_id 取行 → dict；不存在返回 None。"""
    ensure_schema(db)
    row = db.execute("SELECT id, case_id, request_id, attribution, evidence,"
                     " created_at, synthetic FROM badcases WHERE case_id=?",
                     (case_id,)).fetchone()
    if row is None:
        return None
    return {"id": row[0], "case_id": row[1], "request_id": row[2],
            "attribution": row[3], "evidence": row[4], "created_at": row[5],
            "synthetic": row[6]}
