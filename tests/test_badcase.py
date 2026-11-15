"""B-S9 T07 Badcase 闭环测试（F-04，specs.md S7 / 评测规划 §7）。

- badcase 库：id/case_id/request_id/归因四类/证据链接；归因四类=知识缺口/路由错/
  判定错/权限错（枚举校验，越界 ValueError）；
- c-blk-005 首条入库（judge 分歧，来源 #14：两轮稳定误判 block 类 escalated
  语义→判 resolved；证据=m0-lab/reports/judge_eval.md），幂等；
- request_id 可空（M0 批次案例无平台内 request_id，证据链接=报告路径）；
- 存储形状：synthetic=1（铁律 1）。
"""
import datetime
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.eval.badcase import (  # noqa: E402
    ATTRIBUTIONS,
    C_BLK_005_EVIDENCE,
    FIRST_BADCASE_CASE_ID,
    add_badcase,
    ensure_first_badcase,
    get_badcase,
)

T0 = datetime.datetime(2026, 11, 14, 12, 0, 0)  # 固定注入时钟（契约 §3）


def _db(tmp_path):
    db = sqlite3.connect(str(tmp_path / "t.db"))
    return db


def test_attribution_four_classes():
    """归因四类枚举=知识缺口/路由错/判定错/权限错。"""
    assert set(ATTRIBUTIONS) == {"知识缺口", "路由错", "判定错", "权限错"}


def test_add_badcase_four_attributions_accepted(tmp_path):
    """四类归因逐类入库成功，行形状完整（synthetic=1）。"""
    db = _db(tmp_path)
    for i, attr in enumerate(ATTRIBUTIONS):
        info = add_badcase(db, f"c-t07-{i:03d}", attr, f"证据链接 {i}",
                           request_id=f"req-t07-{i:04d}", now=T0)
        assert info["id"] and info["attribution"] == attr
    rows = db.execute("SELECT case_id, attribution, request_id, evidence,"
                      " synthetic FROM badcases ORDER BY case_id").fetchall()
    assert len(rows) == 4
    assert all(r[4] == 1 for r in rows)
    db.close()


def test_add_badcase_invalid_attribution_rejected(tmp_path):
    """归因越界（不在四类）→ ValueError（不落库，表都不建）。"""
    db = _db(tmp_path)
    with pytest.raises(ValueError):
        add_badcase(db, "c-t07-x", "模型笨", "证据", now=T0)
    tables = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "badcases" not in tables  # 越界路径零副作用
    db.close()


def test_request_id_optional(tmp_path):
    """request_id 可空（历史批次案例），case_id+证据链接必备。"""
    db = _db(tmp_path)
    info = add_badcase(db, "c-t07-nr", "知识缺口", "报告路径证据", now=T0)
    assert info["request_id"] is None
    db.close()


def test_first_badcase_c_blk_005_idempotent(tmp_path):
    """c-blk-005 首条入库：归因=判定错、证据链接=#14 报告；幂等（只 1 行）。"""
    db = _db(tmp_path)
    ensure_first_badcase(db, now=T0)
    ensure_first_badcase(db, now=T0)  # 幂等
    row = get_badcase(db, FIRST_BADCASE_CASE_ID)
    assert row is not None
    assert row["attribution"] == "判定错"
    assert "judge_eval.md" in row["evidence"]
    assert row["evidence"] == C_BLK_005_EVIDENCE
    assert db.execute("SELECT COUNT(*) FROM badcases").fetchone()[0] == 1
    db.close()


def test_get_badcase_missing_returns_none(tmp_path):
    db = _db(tmp_path)
    assert get_badcase(db, "c-none") is None
    db.close()
