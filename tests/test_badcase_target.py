"""REF1 T03 badcase 靶子测试（TDD：先写先红；specs/refactor1-batch specs.md S2/tasks T03）。

口径（specs.md S2 外部验收判据逐字）：
- open→fixed 必须同时：①fix_target_ref 指向物存在/被改（纯函数边界=kind 合法
  非 none_yet+ref 非空；物理存在/被改核验由调用方承担——pack_slot 类的「被改」
  由③机器校验）②run_eval 该 case 由红转绿（=("red","green") 逐字）③pack_slot
  类 pack_version_before≠after；缺任一 → transition 拒绝（ValueError，表行不变）；
- won't_fix 需 labeler+理由（真值不允许蒸发——落 evidence 追加段）；
- badcases 五新列只增不改既有行（fix_target_kind/fix_target_ref/status/
  pack_version_before/pack_version_after；既有行 status 缺省 open）；
- ATTRIBUTIONS 四类枚举零改动（AUD-18 教训：上下文缺失走可空列，禁加第五类）。
"""
import datetime
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.eval.badcase import (  # noqa: E402
    ATTRIBUTIONS,
    FIX_TARGET_KINDS,
    TRANSITION_STATUSES,
    add_badcase,
    ensure_badcase_refactor_columns,
    ensure_schema,
    get_badcase,
    transition_badcase,
)

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）

FIVE_COLUMNS = ["fix_target_kind", "fix_target_ref", "status",
                "pack_version_before", "pack_version_after"]


def _db(tmp_path):
    return sqlite3.connect(str(tmp_path / "t.db"))


def _columns(db):
    return [r[1] for r in db.execute("PRAGMA table_info(badcases)").fetchall()]


def _full_row(db, case_id):
    return db.execute(
        "SELECT id, case_id, request_id, attribution, evidence, created_at,"
        " synthetic, fix_target_kind, fix_target_ref, status,"
        " pack_version_before, pack_version_after FROM badcases"
        " WHERE case_id=?", (case_id,)).fetchone()


def _seed(db):
    """旧 schema 建表+一条既有行（迁移前基线）。"""
    ensure_schema(db)
    add_badcase(db, "c-t03-001", "判定错", "证据链接 v1",
                request_id="req-t03-001", now=T0)


# ============ 五列迁移（只增列幂等，既有行不改） ============

def test_five_columns_migration_idempotent(tmp_path):
    """五列只增迁移幂等：两次调用列集稳定，既有 7 列+新增 5 列。"""
    db = _db(tmp_path)
    _seed(db)
    before_cols = _columns(db)
    assert before_cols == ["id", "case_id", "request_id", "attribution", "evidence",
                           "created_at", "synthetic"]  # 迁移前旧形状
    ensure_badcase_refactor_columns(db)
    ensure_badcase_refactor_columns(db)  # 幂等
    cols = _columns(db)
    assert cols[:7] == before_cols  # 既有 7 列零改动（顺序含）
    assert cols[7:] == FIVE_COLUMNS  # 五新列只增
    db.close()


def test_migration_keeps_existing_rows_verbatim(tmp_path):
    """迁移不改既有行：原 7 字段值逐字不变+status 缺省 open+其余新列 NULL。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    row = _full_row(db, "c-t03-001")
    assert row[1] == "c-t03-001" and row[2] == "req-t03-001"
    assert row[3] == "判定错" and row[4] == "证据链接 v1"
    assert row[5] == T0.isoformat(timespec="seconds") and row[6] == 1
    assert row[9] == "open"  # status 缺省
    assert row[7] is None and row[8] is None and row[10] is None and row[11] is None
    db.close()


# ============ 枚举零改动守护（AUD-18 教训） ============

def test_attribution_enum_unchanged():
    """ATTRIBUTIONS 四类枚举零改动（逐字元组，禁加第五类）。"""
    assert ATTRIBUTIONS == ("知识缺口", "路由错", "判定错", "权限错")


def test_fix_target_kinds_and_transition_statuses():
    """靶子五枚举=pack_slot/kb_doc/threshold_row/control_plane/none_yet；
    迁移三状态=open/fixed/wont_fix。"""
    assert FIX_TARGET_KINDS == ("pack_slot", "kb_doc", "threshold_row",
                                "control_plane", "none_yet")
    assert TRANSITION_STATUSES == ("open", "fixed", "wont_fix")


# ============ 合法迁移 ============

def test_transition_fixed_pack_slot_success(tmp_path):
    """合法 open→fixed（pack_slot）：三条件齐 → status=fixed+五列落值。"""
    db = _db(tmp_path)
    _seed(db)
    info = transition_badcase(db, "c-t03-001", "fixed",
                              fix_target_kind="pack_slot",
                              fix_target_ref="packs/retail_service/v2",
                              run_eval_case_result=("red", "green"),
                              pack_version_before="retail_service@1.0.0",
                              pack_version_after="retail_service@1.1.0", now=T0)
    assert info["status"] == "fixed"
    row = _full_row(db, "c-t03-001")
    assert row[7] == "pack_slot" and row[8] == "packs/retail_service/v2"
    assert row[9] == "fixed"
    assert row[10] == "retail_service@1.0.0" and row[11] == "retail_service@1.1.0"
    db.close()


def test_transition_fixed_kb_doc_no_pack_version_needed(tmp_path):
    """合法 open→fixed（kb_doc，非 pack_slot）：③不适用，无需 pack 版本。"""
    db = _db(tmp_path)
    _seed(db)
    transition_badcase(db, "c-t03-001", "fixed",
                       fix_target_kind="kb_doc",
                       fix_target_ref="kb/docs/faq_refund_v3.md",
                       run_eval_case_result=("red", "green"), now=T0)
    row = _full_row(db, "c-t03-001")
    assert row[9] == "fixed" and row[7] == "kb_doc"
    db.close()


# ============ 三缺一穷举（缺任一 → ValueError，表行不变） ============

def _assert_row_untouched(db):
    """表行不变：status 仍 open、五列值全空。"""
    row = _full_row(db, "c-t03-001")
    assert row[9] == "open"
    assert row[7] is None and row[8] is None and row[10] is None and row[11] is None


def test_transition_missing_target_rejected(tmp_path):
    """缺①（fix_target_ref/kind 缺或 none_yet）→ ValueError+表行不变。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    for kwargs in (
        {},                                                   # 靶子全缺
        {"fix_target_kind": "pack_slot"},                     # ref 缺
        {"fix_target_ref": "some/ref"},                       # kind 缺
        {"fix_target_kind": "none_yet",
         "fix_target_ref": "（无靶子）"},                     # none_yet 无指向物
    ):
        with pytest.raises(ValueError):
            transition_badcase(db, "c-t03-001", "fixed",
                               run_eval_case_result=("red", "green"),
                               pack_version_before="a", pack_version_after="b",
                               now=T0, **kwargs)
        _assert_row_untouched(db)
    db.close()


def test_transition_missing_run_eval_red_to_green_rejected(tmp_path):
    """缺②（run_eval_case_result 非 ("red","green")）→ ValueError+表行不变。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    for bad in (None, ("green", "green"), ("red", "red"), ("red",),
                "red_to_green", ("red", "green", "extra")):
        with pytest.raises(ValueError):
            transition_badcase(db, "c-t03-001", "fixed",
                               fix_target_kind="pack_slot",
                               fix_target_ref="packs/retail_service/v2",
                               run_eval_case_result=bad,
                               pack_version_before="retail_service@1.0.0",
                               pack_version_after="retail_service@1.1.0", now=T0)
        _assert_row_untouched(db)
    db.close()


def test_transition_pack_slot_version_missing_or_equal_rejected(tmp_path):
    """缺③（pack_slot 类 before/after 缺失或相等）→ ValueError+表行不变。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    for before, after in ((None, "v2"), ("v1", None), (None, None),
                          ("retail_service@1.0.0", "retail_service@1.0.0"),
                          ("", "v2")):
        with pytest.raises(ValueError):
            transition_badcase(db, "c-t03-001", "fixed",
                               fix_target_kind="pack_slot",
                               fix_target_ref="packs/retail_service/v2",
                               run_eval_case_result=("red", "green"),
                               pack_version_before=before,
                               pack_version_after=after, now=T0)
        _assert_row_untouched(db)
    db.close()


# ============ won't_fix（需 labeler+理由） ============

def test_transition_wont_fix_requires_labeler_and_reason(tmp_path):
    """won't_fix 缺 labeler 或理由 → ValueError；齐 → 落库（evidence 追加段）。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    with pytest.raises(ValueError):  # 缺理由
        transition_badcase(db, "c-t03-001", "wont_fix",
                           wont_fix_labeler="U-admin-01", now=T0)
    with pytest.raises(ValueError):  # 缺 labeler
        transition_badcase(db, "c-t03-001", "wont_fix",
                           wont_fix_reason="证据不足挂起", now=T0)
    with pytest.raises(ValueError):  # 全缺
        transition_badcase(db, "c-t03-001", "wont_fix", now=T0)
    _assert_row_untouched(db)
    transition_badcase(db, "c-t03-001", "wont_fix",
                       wont_fix_labeler="U-admin-01",
                       wont_fix_reason="上下文缺失非判定缺陷（挂起）", now=T0)
    row = _full_row(db, "c-t03-001")
    assert row[9] == "wont_fix"
    assert "won't_fix（labeler=U-admin-01）：上下文缺失非判定缺陷（挂起）" in row[4]
    db.close()


# ============ 状态机/存在性守卫 ============

def test_transition_invalid_status_or_case_rejected(tmp_path):
    """to_status 越界/回迁 open/case 不存在 → ValueError。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    with pytest.raises(ValueError):
        transition_badcase(db, "c-t03-001", "closed", now=T0)  # 状态越界
    with pytest.raises(ValueError):
        transition_badcase(db, "c-t03-001", "open", now=T0)   # 回迁 open
    with pytest.raises(ValueError):
        transition_badcase(db, "c-none", "fixed",
                           fix_target_kind="kb_doc", fix_target_ref="x",
                           run_eval_case_result=("red", "green"), now=T0)
    db.close()


def test_transition_from_non_open_rejected(tmp_path):
    """非 open（已 fixed）再迁移 → ValueError（单向状态机）。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    transition_badcase(db, "c-t03-001", "fixed",
                       fix_target_kind="kb_doc", fix_target_ref="kb/x.md",
                       run_eval_case_result=("red", "green"), now=T0)
    with pytest.raises(ValueError):
        transition_badcase(db, "c-t03-001", "wont_fix",
                           wont_fix_labeler="U-1", wont_fix_reason="r", now=T0)
    db.close()


def test_transition_target_kind_enum_guard(tmp_path):
    """fix_target_kind 越界（不在五枚举）→ ValueError+表行不变。"""
    db = _db(tmp_path)
    _seed(db)
    ensure_badcase_refactor_columns(db)
    with pytest.raises(ValueError):
        transition_badcase(db, "c-t03-001", "fixed",
                           fix_target_kind="别的",
                           fix_target_ref="x",
                           run_eval_case_result=("red", "green"), now=T0)
    _assert_row_untouched(db)
    db.close()
