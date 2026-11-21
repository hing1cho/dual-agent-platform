"""T05 报价对象+状态机+签名测试（specs/a-m4-1-cpq specs.md S5/S6/S7/design §4；
TDD 先写先红）。

- 状态穷举（design §4）：TRANSITIONS={None:{"create":"draft"},"draft":{"issue":
  "issued"}}；draft+issue→issued；issued+任何事件=IllegalTransition；draft+未知
  事件=IllegalTransition（reducer 纯函数+时钟注入）；
- 签名=sha256(canonical JSON(id, rate_card_version, total_cents, layers 逐层金额))
  （Demo 口径防篡改指纹；canonical 形状逐字——测试侧独立字面量对拍）；
- 篡改 layer 金额→signature_mismatch；verify 三态 valid/signature_mismatch/
  rate_card_superseded+draft→not_issued（未经审批不可签发红线）；
- issue_quote 审批绑定校验：created_by==principal_id 或发起不可证→ApprovalError
  （自批自签权限层禁止，铁律 7；权限层 authorize=T06 RBAC 面+T07 端点 require_auth
  先拦——本单元测以 monkeypatch authorize=True 隔离模块绑定逻辑，真实用户矩阵在
  T07 API 面+T06 加行后全链亲测）；
- outcome UPSERT 覆盖（quote_id PRIMARY KEY，一次回访一次事实修正）；
- 时钟注入：issued_at/recorded_at=注入 now（模块零 datetime.now）。
"""
import datetime
import hashlib
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from data.synthetic.seed import main as seed_main  # noqa: E402

from apps.factory.quotes import (  # noqa: E402  （T05a 红拍期 ImportError=自然红）
    ApprovalError,
    IllegalTransition,
    create_quote,
    issue_quote,
    quote_signature,
    record_outcome,
    transition_quote,
    verify_quote,
)
from apps.factory.ratecard import publish_rate_card, seed_rate_cards  # noqa: E402

FIXED_TS = "2026-11-14T00:00:00"
NOW = datetime.datetime(2026, 11, 20, 10, 30, 0)
RATE_CARD = {"version": "v1.0", "params": {
    "overhead_rate": 0.12, "profit_rate": 0.25, "tax_rate": 0.13,
    "yield_rate": 0.98, "blank_loss_rate": 0.05, "margin_mm": 3,
    "outsource_overhead_rate": 0.08, "season_uplift_rate": 0.15,
    "learning_curve_rate": 0.05, "quick_estimate_factor": 2.5}}
TENANT = "factory_demo"
DB_PATH = None  # 各 fixture 内


def _conn(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = _conn(os.path.join(str(tmp_path), f"{TENANT}.db"))
    yield conn
    conn.close()


def _ontology(conn):
    part = conn.execute("SELECT * FROM factory_parts WHERE part_no=?",
                        ("TK-2026-0001",)).fetchone()
    part = dict(part)
    route = [dict(r) for r in conn.execute(
        "SELECT * FROM factory_processes WHERE part_no=? ORDER BY seq",
        ("TK-2026-0001",)).fetchall()]
    equip = {r["equipment_id"]: dict(r) for r in conn.execute(
        "SELECT * FROM factory_equipment").fetchall()}
    material = dict(conn.execute("SELECT * FROM factory_materials WHERE grade=?",
                                 (part["material_grade"],)).fetchone())
    return part, route, equip, material


def _create(conn, qty=10, created_by="U-F-002"):
    part, route, equip, material = _ontology(conn)
    return create_quote(conn, TENANT, None, part, route, equip, material,
                        RATE_CARD, qty, 0, 0, created_by, NOW)


# ---------- 状态机穷举（design §4） ----------


def test_transition_exhaustive():
    assert transition_quote("draft", "issue") == "issued"
    assert transition_quote(None, "create") == "draft"
    for state in ("issued",):
        for event in ("issue", "create", "draft", "close", "reopen"):
            with pytest.raises(IllegalTransition):
                transition_quote(state, event)
    for event in ("issue", "create", "unknown", "draft"):
        if event != "issue":
            with pytest.raises(IllegalTransition):
                transition_quote("draft", event)


# ---------- 创建草稿（S5 正式轨五层明细） ----------


def test_create_quote_draft_with_layers(db):
    q = _create(db)
    assert q["id"] == "Q-0-0021"  # 语料已占 0001–0020，序号只增不复用
    assert q["status"] == "draft"
    assert q["rate_card_version"] == "v1.0"
    assert q["created_by"] == "U-F-002"  # principal_id 身份域（S6 绑定可比）
    assert q["created_at"] == "2026-11-20T10:30:00"  # 注入钟
    rows = db.execute("SELECT layer, amount_cents FROM factory_quote_layers"
                      " WHERE quote_id=? ORDER BY layer", (q["id"],)).fetchall()
    assert [r["layer"] for r in rows] == ["L1", "L2", "L3", "L4", "L5"]
    assert sum(r["amount_cents"] for r in rows) == q["total_cents"] > 0
    stored = db.execute("SELECT status, signature FROM factory_quotes WHERE id=?",
                        (q["id"],)).fetchone()
    assert stored["status"] == "draft"


# ---------- 签名 canonical 重算一致/篡改→mismatch ----------


def test_signature_canonical_recompute(db, monkeypatch):
    """签名 canonical 形状逐字（独立字面量对拍；签名在签发时落库——draft 无签名）。"""
    monkeypatch.setattr("apps.factory.quotes.authorize", lambda p, a: True)
    q = _create(db)
    assert q["signature"] is None  # 草稿未签发=无签名（S6 签名随 issue 落库）
    issue_quote(db, q["id"], {"principal_type": "user", "role": "approver",
                              "principal_id": "U-F-003",
                              "tenant_id": TENANT}, NOW)
    layers = [dict(r) for r in db.execute(
        "SELECT layer, amount_cents FROM factory_quote_layers WHERE quote_id=?"
        " ORDER BY layer", (q["id"],)).fetchall()]
    payload = [q["id"], "v1.0", q["total_cents"], q["part_no"], q["qty"],
               [[l["layer"], l["amount_cents"]] for l in layers]]  # SEC1 T09 签名覆盖
    expected = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    row = db.execute("SELECT signature FROM factory_quotes WHERE id=?",
                     (q["id"],)).fetchone()
    assert row["signature"] == expected  # canonical 重算一致


def test_verify_valid_issued_then_tamper_mismatch(db, monkeypatch):
    monkeypatch.setattr("apps.factory.quotes.authorize", lambda p, a: True)
    q = _create(db)
    issue_quote(db, q["id"], {"principal_type": "user", "role": "approver",
                              "principal_id": "U-F-003",
                              "tenant_id": TENANT}, NOW)
    v = verify_quote(db, q["id"], "v1.0")
    assert v == {"valid": True}
    db.execute("UPDATE factory_quote_layers SET amount_cents=amount_cents+1"
               " WHERE quote_id=? AND layer='L2'", (q["id"],))
    db.commit()
    v2 = verify_quote(db, q["id"], "v1.0")
    assert v2 == {"valid": False, "reason": "signature_mismatch"}


# ---------- verify 三态+not_issued（S6/S7） ----------


def test_verify_draft_not_issued(db):
    q = _create(db)
    assert verify_quote(db, q["id"], "v1.0") == \
        {"valid": False, "reason": "not_issued"}  # 未经审批不可签发（红线）


def test_verify_rate_card_superseded_after_bump(db, monkeypatch):
    monkeypatch.setattr("apps.factory.quotes.authorize", lambda p, a: True)
    q = _create(db)
    issue_quote(db, q["id"], {"principal_type": "user", "role": "approver",
                              "principal_id": "U-F-003",
                              "tenant_id": TENANT}, NOW)
    assert verify_quote(db, q["id"], "v1.0") == {"valid": True}
    publish_rate_card(db, "v1.1", NOW)  # 费率卡 bump（人工治理动作）
    assert verify_quote(db, q["id"], "v1.1") == \
        {"valid": False, "reason": "rate_card_superseded"}  # 旧口径不得继续承诺


# ---------- 审批绑定校验（铁律 7；模块层——T06/T07 承载真实 RBAC 面） ----------


def test_issue_self_approval_forbidden(db, monkeypatch):
    """自批自签：发起主体=审批主体→ApprovalError（authorize 放行也拒——绑定层）。"""
    monkeypatch.setattr("apps.factory.quotes.authorize", lambda p, a: True)
    q = _create(db, created_by="U-F-002")
    with pytest.raises(ApprovalError):
        issue_quote(db, q["id"], {"principal_type": "user", "role": "approver",
                                  "principal_id": "U-F-002",
                                  "tenant_id": TENANT}, NOW)
    # 发起不可证（created_by 空）→ 同拒（fail closed）
    q2 = _create(db, created_by="")
    with pytest.raises(ApprovalError):
        issue_quote(db, q2["id"], {"principal_type": "user", "role": "approver",
                                   "principal_id": "U-F-003",
                                   "tenant_id": TENANT}, NOW)


def test_issue_authorize_failure_forbidden(db):
    """权限不足（真实 authorize：knowledge_engineer 无 quote:approve——T06 加行
    仅 approver，本断言跨 T06 稳定）→ApprovalError。"""
    q = _create(db)
    with pytest.raises(ApprovalError):
        issue_quote(db, q["id"], {"principal_type": "user",
                                  "role": "knowledge_engineer",
                                  "principal_id": "U-F-002",
                                  "tenant_id": TENANT}, NOW)


def test_issue_writes_state_and_clock(db, monkeypatch):
    """审批通过：draft→issued+issued_by/issued_at=注入 now+签名在位；重复 issue
    =IllegalTransition（幂等保护，零状态变更）。"""
    monkeypatch.setattr("apps.factory.quotes.authorize", lambda p, a: True)
    q = _create(db)
    approver = {"principal_type": "user", "role": "approver",
                "principal_id": "U-F-003", "tenant_id": TENANT}
    out = issue_quote(db, q["id"], approver, NOW)
    assert out["status"] == "issued"
    assert out["issued_by"] == "U-F-003"
    assert out["issued_at"] == "2026-11-20T10:30:00"  # 注入钟逐字
    with pytest.raises(IllegalTransition):
        issue_quote(db, q["id"], approver, NOW)  # issued→issue 非法
    row = db.execute("SELECT status, issued_at, issued_by FROM factory_quotes"
                     " WHERE id=?", (q["id"],)).fetchone()
    assert (row["status"], row["issued_at"], row["issued_by"]) == \
        ("issued", "2026-11-20T10:30:00", "U-F-003")


def test_issue_unknown_quote_keyerror(db, monkeypatch):
    monkeypatch.setattr("apps.factory.quotes.authorize", lambda p, a: True)
    with pytest.raises(KeyError):
        issue_quote(db, "Q-0-9999", {"principal_type": "user",
                                     "role": "approver",
                                     "principal_id": "U-F-003",
                                     "tenant_id": TENANT}, NOW)


# ---------- outcome UPSERT 覆盖（S7） ----------


def test_outcome_upsert_overwrite(db):
    q = _create(db)
    record_outcome(db, TENANT, q["id"], won=1, reason="中标",
                   actual_minutes=42, actual_yield="0.97",
                   recorded_by="U-F-002", now=NOW)
    record_outcome(db, TENANT, q["id"], won=0, reason="价格未谈拢",
                   actual_minutes=38, actual_yield="0.99",
                   recorded_by="U-F-002",
                   now=NOW + datetime.timedelta(hours=1))
    rows = db.execute("SELECT won, reason, actual_minutes, actual_yield,"
                      " recorded_by, recorded_at FROM factory_quote_outcomes"
                      " WHERE quote_id=?", (q["id"],)).fetchall()
    assert len(rows) == 1  # 覆盖更新，行数不涨
    assert (rows[0]["won"], rows[0]["reason"], rows[0]["actual_minutes"],
            rows[0]["actual_yield"]) == (0, "价格未谈拢", 38, "0.99")
    assert rows[0]["recorded_at"] == "2026-11-20T11:30:00"  # 注入钟


# ---------- 时钟注入 grep 判据 ----------


def test_quotes_module_zero_system_clock():
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "apps", "factory", "quotes.py")
    text = open(src, encoding="utf-8").read()
    assert "datetime.now" not in text and "datetime.utcnow" not in text
