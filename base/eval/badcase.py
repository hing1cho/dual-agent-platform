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

REF1 T03（specs/refactor1-batch specs.md S2/AUD-11，tasks T03 授权）靶子五列只增
迁移+transition_badcase 闭环判据（外部验收判据逐字）：
open→fixed 必须同时 ①fix_target_ref 指向物存在/被改（纯函数边界=kind 合法且非
none_yet+ref 非空；物理存在/被改核验由调用方承担——pack_slot 类的「被改」由③
机器校验）②run_eval 该 case 由红转绿（run_eval_case_result=("red","green")）③
pack_slot 类 pack_version_before≠after；缺任一 → ValueError 拒绝（表行不变）；
won't_fix 需 labeler+理由（真值不允许蒸发→evidence 追加段留痕）；ATTRIBUTIONS
四类枚举零改动（AUD-18 教训：上下文缺失走可空列，禁加第五类）。
"""
import datetime
import uuid

ATTRIBUTIONS = ("知识缺口", "路由错", "判定错", "权限错")
FIRST_BADCASE_CASE_ID = "c-blk-005"
C_BLK_005_EVIDENCE = ("m0-lab/reports/judge_eval.md（#14 judge 一致率口径：期望 "
                      "escalated，run1+run2 两轮稳定误判 resolved，block 类需人工"
                      "语义边界）")

# REF1 T03 靶子枚举（S2 逐字）+迁移状态机（单向 open→fixed|wont_fix）
FIX_TARGET_KINDS = ("pack_slot", "kb_doc", "threshold_row", "control_plane",
                    "none_yet")
TRANSITION_STATUSES = ("open", "fixed", "wont_fix")

REFACTOR_COLUMNS = (  # 五新列（只增；ALTER ADD COLUMN 幂等迁移）
    ("fix_target_kind", "TEXT"),
    ("fix_target_ref", "TEXT"),
    ("status", "TEXT DEFAULT 'open'"),
    ("pack_version_before", "TEXT"),
    ("pack_version_after", "TEXT"),
)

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
    """按 case_id 取行 → dict（7 字段既有形状零改动）；不存在返回 None。"""
    ensure_schema(db)
    row = db.execute("SELECT id, case_id, request_id, attribution, evidence,"
                     " created_at, synthetic FROM badcases WHERE case_id=?",
                     (case_id,)).fetchone()
    if row is None:
        return None
    return {"id": row[0], "case_id": row[1], "request_id": row[2],
            "attribution": row[3], "evidence": row[4], "created_at": row[5],
            "synthetic": row[6]}


def ensure_badcase_refactor_columns(db) -> None:
    """靶子五列只增迁移（REF1 T03，幂等）：PRAGMA 逐列核对，缺列才 ALTER。

    既有行零改动（新列 ALTER DEFAULT 生效：status='open'，其余 NULL）；
    表不存在时先 ensure_schema 建基表。
    """
    ensure_schema(db)
    existing = {r[1] for r in db.execute("PRAGMA table_info(badcases)").fetchall()}
    for name, decl in REFACTOR_COLUMNS:
        if name not in existing:
            db.execute(f"ALTER TABLE badcases ADD COLUMN {name} {decl}")
    db.commit()


def transition_badcase(db, case_id: str, to_status: str, *, now: datetime.datetime,
                       fix_target_kind: str = None, fix_target_ref: str = None,
                       run_eval_case_result=None, pack_version_before: str = None,
                       pack_version_after: str = None,
                       wont_fix_labeler: str = None,
                       wont_fix_reason: str = None) -> dict:
    """badcase 状态迁移（REF1 T03 闭环判据，S2 外部验收判据逐字）。

    open→fixed 必须同时（缺任一 ValueError 拒绝，表行不变）：
    ① fix_target_ref 指向物存在/被改——kind∈五枚举且非 none_yet+ref 非空
      （物理存在/被改核验由调用方承担；pack_slot 类的「被改」=③机器校验）；
    ② run_eval 该 case 由红转绿——run_eval_case_result=("red","green") 逐字；
    ③ pack_slot 类 pack_version_before≠after（两者非空且不等）。
    won't_fix 需 labeler+理由（缺一 ValueError；真值落 evidence 追加段）。
    状态机单向：仅 open 可迁移；to_status 越界/回迁 open/case 不存在/已迁移
    → ValueError。校验全部先行，通过后才 UPDATE（拒绝路径表行不变）。
    """
    ensure_badcase_refactor_columns(db)
    if to_status not in TRANSITION_STATUSES or to_status == "open":
        raise ValueError(f"迁移状态越界（{TRANSITION_STATUSES} 且非 open）: {to_status!r}")
    ensure_schema(db)
    row = db.execute("SELECT id, case_id, request_id, attribution, evidence,"
                     " created_at, synthetic, fix_target_kind, fix_target_ref,"
                     " status, pack_version_before, pack_version_after"
                     " FROM badcases WHERE case_id=?", (case_id,)).fetchone()
    if row is None:
        raise ValueError(f"badcase 不存在: {case_id!r}")
    if row[9] != "open":
        raise ValueError(f"非 open 状态不可迁移（单向状态机）: {row[9]!r}")
    if fix_target_kind is not None and fix_target_kind not in FIX_TARGET_KINDS:
        raise ValueError(f"fix_target_kind 越界（五枚举={FIX_TARGET_KINDS}）:"
                         f" {fix_target_kind!r}")
    if to_status == "fixed":
        # ① 靶子：kind 合法且非 none_yet+ref 非空（none_yet=无指向物，不可 claim fixed）
        if (fix_target_kind in (None, "none_yet")
                or not isinstance(fix_target_ref, str) or not fix_target_ref.strip()):
            raise ValueError("open→fixed 条件①不满足：fix_target_ref 指向物必备"
                             "（kind∈五枚举且非 none_yet+ref 非空）")
        # ② run_eval 该 case 由红转绿（逐字）
        if run_eval_case_result != ("red", "green"):
            raise ValueError("open→fixed 条件②不满足：run_eval 该 case 由红转绿"
                             "（run_eval_case_result 必须为 ('red','green')）")
        # ③ pack_slot 类 pack_version_before≠after
        if fix_target_kind == "pack_slot":
            if (not isinstance(pack_version_before, str)
                    or not pack_version_before.strip()
                    or not isinstance(pack_version_after, str)
                    or not pack_version_after.strip()
                    or pack_version_before == pack_version_after):
                raise ValueError("open→fixed 条件③不满足：pack_slot 类"
                                 " pack_version_before≠after（两者非空且不等）")
        db.execute("UPDATE badcases SET fix_target_kind=?, fix_target_ref=?,"
                   " status='fixed', pack_version_before=?, pack_version_after=?"
                   " WHERE case_id=?",
                   (fix_target_kind, fix_target_ref, pack_version_before,
                    pack_version_after, case_id))
    else:  # wont_fix：需 labeler+理由（真值不允许蒸发→evidence 追加段）
        if (not isinstance(wont_fix_labeler, str) or not wont_fix_labeler.strip()
                or not isinstance(wont_fix_reason, str) or not wont_fix_reason.strip()):
            raise ValueError("won't_fix 需 labeler+理由（缺一拒绝）")
        evidence_new = (row[4] + f"；won't_fix（labeler={wont_fix_labeler}）："
                        f"{wont_fix_reason}")
        db.execute("UPDATE badcases SET status='wont_fix', fix_target_kind=?,"
                   " evidence=? WHERE case_id=?",
                   (fix_target_kind, evidence_new, case_id))
    db.commit()
    updated = db.execute("SELECT id, case_id, request_id, attribution, evidence,"
                         " created_at, synthetic, fix_target_kind, fix_target_ref,"
                         " status, pack_version_before, pack_version_after"
                         " FROM badcases WHERE case_id=?", (case_id,)).fetchone()
    return {"id": updated[0], "case_id": updated[1], "request_id": updated[2],
            "attribution": updated[3], "evidence": updated[4],
            "created_at": updated[5], "synthetic": updated[6],
            "fix_target_kind": updated[7], "fix_target_ref": updated[8],
            "status": updated[9], "pack_version_before": updated[10],
            "pack_version_after": updated[11]}
