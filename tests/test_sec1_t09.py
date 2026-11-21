"""S10 健壮性组二段+proposal #15 状态守卫（SEC1 T09，specs/specs.md S10/design §3；
审计探针 ⑫⑬⑭⑮+Should 15/17/18+小项；D3=审批状态守卫落本任务[偏差登记]）。

八组：golden 部分预测 missing 非 KeyError[探针⑮]/JSON 类型校验四类 422+零半写入/
seed 两次 created_at 恒定 diff=0[探针⑫]/quote_signature 覆盖 qty/part_no 反题/
latest_published 自然排序 v1.9<v1.10/数字溯源单位边界 "3 天"/"1 元" 拒绝[探针⑬，
合法单位值对照零误伤]/损坏 PDF text_layer=False+端点 422[探针⑭]/审批状态守卫
executed/rolled_back/approved 不可改 approved（仅争议态可放行）。
"""
import datetime
import hashlib
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base import clock  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, jbody, login, post, reset_state, start_server, stop_server,
)


# ============ 探针 ⑮：golden 部分预测 ============


def test_golden_partial_predictions_missing_not_keyerror():
    from base.eval.golden import tri_state_compare
    annotations = {"a": "已解决", "b": "未解决"}
    predictions = {"a": "已解决"}  # b 缺预测
    rep = tri_state_compare(annotations, predictions)  # 不抛 KeyError
    assert rep["n"] == 2
    assert {"case_id": "b", "expected": "未解决", "predicted": None} \
        in rep["mismatches"]


def test_factory_golden_partial_predictions_missing_not_keyerror(tmp_path):
    """A 侧消费机制同修：golden_report(path=临时 CSV)+部分预测 → mismatches
    predicted=None，不 KeyError（tri_compare 内联 b=[tri_predictions[c]]）。"""
    from apps.factory import eval_golden
    csv = tmp_path / "ga60_partial.csv"
    csv.write_text(
        "id,session_text,tri_state,answerable\n"
        "a,演示查询,已解决,可答\n"
        "b,演示查询二,未解决,应拒答\n", encoding="utf-8")
    # predictions 值=原始判定态（resolved→三态映射）；b 缺预测=missing
    rep = eval_golden.golden_report(path=str(csv), predictions={"a": "resolved"})
    assert rep["status"] == "ok"
    assert {"case_id": "b", "expected": "未解决", "predicted": None} \
        in rep["mismatches"]


# ============ JSON 类型校验（422+零半写入） ============


@pytest.fixture(scope="module")
def api():
    proc = start_server()
    yield BASE
    stop_server(proc)


def test_inquiry_requirements_type_422(api):
    reset_state()
    ke = login(api, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(api, "/factory/api/inquiries", token=ke,
                   body={"part_no": "TK-2026-0001", "qty": 10,
                         "requirements": {}})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_quote_outcome_actual_minutes_type_422(api):
    reset_state()
    eng = login(api, "knowledge_engineer_1", "KE-Demo-2026")
    appr = login(api, "approver_1", "AP-Demo-2026")
    st, raw = post(api, "/factory/api/inquiries", token=eng,
                   body={"part_no": "TK-2026-0001", "qty": 10})
    inq = jbody(raw)["id"]
    st, raw = post(api, "/factory/api/quotes", token=eng,
                   body={"inquiry_id": inq})
    qid = jbody(raw)["id"]
    st, _ = post(api, f"/factory/api/quotes/{qid}/issue", token=appr)
    st, raw = post(api, f"/factory/api/quotes/{qid}/outcome", token=eng,
                   body={"won": True, "actual_minutes": {}})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_auth_username_non_string_422(api):
    reset_state()
    st, raw = post(api, "/api/auth/login",
                   body={"username": 123, "password": "x"})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_knowledge_valid_to_list_422_no_orphan(api):
    """效期止=[] → 422+零半写入（孤儿 doc 反题=ext 失败则 doc 不入库）。"""
    reset_state()
    ke = login(api, "knowledge_engineer_1", "KE-Demo-2026")
    import sqlite3 as _sq
    fdb = _sq.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                   "factory_demo.db"))
    try:
        n_before = fdb.execute("SELECT COUNT(*) FROM knowledge_docs"
                               ).fetchone()[0]
    finally:
        fdb.close()
    st, raw = post(api, "/factory/api/knowledge/documents", token=ke,
                   body={"title": "类型反题", "content": "工序路线：下料",
                         "fields": {"工序路线": "下料", "效期止": []}})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    fdb = _sq.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                   "factory_demo.db"))
    try:
        assert fdb.execute("SELECT COUNT(*) FROM knowledge_docs"
                           ).fetchone()[0] == n_before  # 零半写入
    finally:
        fdb.close()


# ============ 探针 ⑫：seed 两次 created_at 恒定 ============


def test_seed_knowledge_timestamps_constant():
    import subprocess as _sp
    import tempfile as _tf

    import data.synthetic.seed as seed_mod
    with _tf.TemporaryDirectory() as td:
        seed_mod.TENANT_DIR = td
        seed_mod.seed_tenant("retail_demo_1", None) if False else None
        # 直接重建租户库两次，diff=0 严断言（探针⑫：README"两次一致"恢复成立）
        from scripts.gen_data import build_tenant_data
        p1 = seed_mod.seed_tenant("retail_demo_1", build_tenant_data("retail_demo_1"))
        db1 = sqlite3.connect(p1)
        rows1 = db1.execute("SELECT id, created_at, updated_at FROM knowledge_docs"
                            " ORDER BY id").fetchall()
        db1.close()
        p2 = seed_mod.seed_tenant("retail_demo_1", build_tenant_data("retail_demo_1"))
        db2 = sqlite3.connect(p2)
        rows2 = db2.execute("SELECT id, created_at, updated_at FROM knowledge_docs"
                            " ORDER BY id").fetchall()
        db2.close()
    assert rows1 == rows2 and rows1
    assert all(r[1] == "2026-11-14T00:00:00" and r[2] == "2026-11-14T00:00:00"
               for r in rows1)  # FIXED_TS 恒定（严断言）


# ============ 签名覆盖 qty/part_no 反题 ============


def test_quote_signature_covers_qty_and_part_no(tmp_path):
    from apps.factory.quotes import quote_signature
    base_row = {"id": "Q-1-0001", "rate_card_version": "v1.0",
                "total_cents": 4200, "part_no": "TK-A", "qty": 10}
    layers = [{"layer": "L1", "amount_cents": 4200}]
    s1 = quote_signature(base_row, layers)
    other_qty = quote_signature({**base_row, "qty": 11}, layers)
    other_part = quote_signature({**base_row, "part_no": "TK-B"}, layers)
    assert s1 != other_qty    # qty 覆盖（变更即失效语义完整）
    assert s1 != other_part   # part_no 覆盖
    assert quote_signature(base_row, layers) == s1  # 确定性


def test_latest_published_natural_order(tmp_path):
    from apps.factory.ratecard import ensure_ratecard_schema, latest_published
    db = sqlite3.connect(str(tmp_path / "t.db"))
    ensure_ratecard_schema(db)
    now = "2026-11-14T00:00:00"
    for v in ("v1.9", "v1.10"):
        db.execute("INSERT INTO factory_rate_cards(version, tenant_id, status,"
                   " params, published_at, synthetic) VALUES(?,?,?,?,?,1)",
                   (v, "factory_demo", "published", "{}", now))
    db.commit()
    assert latest_published(db) == "v1.10"  # 自然排序（v1.9<v1.10，非字典序）
    db.close()


# ============ 探针 ⑬：数字溯源单位边界 ============


def test_validate_numbers_unit_boundary():
    from base.security.validate import validate_numbers
    sources = {"订单 SO-1-001 已发货 2400", "2400", "24.00 元", "已发货"}
    assert validate_numbers("退款将在 3 天内到账。", sources)["ok"] is False
    assert validate_numbers("赔付 1 元。", sources)["ok"] is False
    assert validate_numbers("价格 24.00 元。", sources)["ok"] is True  # 合法单位值
    assert validate_numbers("订单 SO-1-001 已发货。", sources)["ok"] is True


# ============ 探针 ⑭：损坏 PDF ============


def test_parse_pdf_corrupt_returns_text_layer_false(tmp_path):
    from apps.factory.parse import parse_pdf
    p = tmp_path / "corrupt.pdf"
    p.write_bytes(b"not a pdf at all")
    out = parse_pdf(str(p))
    assert out["text_layer"] is False
    assert out.get("error") == "corrupt"


def test_corrupt_pdf_upload_422(api):
    import base64

    ke = login(api, "knowledge_engineer_1", "KE-Demo-2026")
    b64 = base64.b64encode(b"not a pdf at all").decode()
    st, raw = post(api, "/factory/api/knowledge/documents", token=ke,
                   body={"content_b64": b64, "filename": "corrupt.pdf"})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"


# ============ Should 15（D3）：审批状态守卫 ============


def test_approve_state_guard_rejects_executed(tmp_path):
    from base.workflow.approval import ApprovalError, approve_refund
    from base.workflow.closure import ensure_schema
    db = sqlite3.connect(str(tmp_path / "t.db"))
    ensure_schema(db)
    db.execute("INSERT INTO refunds(request_id, after_sales_id, order_id,"
               " amount_cents, status, initiator, created_at)"
               " VALUES('req-t09-ap1', 'AS-X', 'SO-1-001', 5000, 'executed',"
               " 'U-1-001', '2026-11-14T12:00:00')")
    db.commit()
    approver = {"principal_type": "user", "role": "admin",
                "principal_id": "U-1-002"}
    with pytest.raises(ApprovalError):
        approve_refund(db, "req-t09-ap1", approver, clock.now())
    assert db.execute("SELECT status FROM refunds WHERE request_id='req-t09-ap1'"
                      ).fetchone()[0] == "executed"  # 状态守卫零改写
    db.close()


def test_approve_state_guard_disputed_allowed(tmp_path):
    from base.workflow.approval import approve_refund
    from base.workflow.closure import ensure_schema
    db = sqlite3.connect(str(tmp_path / "t.db"))
    ensure_schema(db)
    db.execute("INSERT INTO refunds(request_id, after_sales_id, order_id,"
               " amount_cents, status, initiator, created_at)"
               " VALUES('req-t09-ap2', 'AS-X', 'SO-1-001', 5000, 'disputed',"
               " 'U-1-001', '2026-11-14T12:00:00')")
    db.commit()
    result = approve_refund(db, "req-t09-ap2",
                            {"principal_type": "user", "role": "admin",
                             "principal_id": "U-1-002"}, clock.now())
    assert result["status"] == "approved"
    db.close()
