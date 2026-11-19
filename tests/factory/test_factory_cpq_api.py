"""T07 CPQ 端点+审计行+解释页测试（specs/a-m4-1-cpq specs.md S1/S5–S8/design §5；
TDD 先写先红）。

- 端点×RBAC 四向矩阵（quote:write=knowledge_engineer/quote:approve=approver/
  admin 两不沾/跨产品 principal 域守卫 404——D-A1 同款）；
- 询盘建单 INQ-<租户号>-<4位序>（part 不在本体照常建单）；匹配失败 422
  process_match_failed 拒答不编造；草稿五层明细+latest_published；
- issue 双重防线：RBAC 403（knowledge_engineer 发起人签发自身报价=角色分离
  结构性阻断）+denied 1 行；审计恰 2 行 cpq_event→metered(quote_issued)（状态
  先行计量随后）；billable_events 落行（session_id=null+BE- billing_id）；
- 重复 issue 422 幂等（零审计零状态变更）；publish 审计 1 行/outcome UPSERT+
  审计 1 行；cpq_event detail 形状=契约 §6 第 11 例逐字（五键恰集）；
- 解释页逐层下钻字段+历史报价引用+HTML 合成标注+draft"草稿未签发"明示；
- 跨租户/不存在 404 逐字节一致（存在性不泄漏）。
取证注记：cpq_event/metered(quote_issued) 审计行不写 trace（retested 先例）——
verify_traces 全量对账由 T11 取证序列承载（runner 清场后跑，0013 课三）。
"""
import json
import os
import re
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, get, reset_state,
    start_server, stop_server,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _rows_of(rid):
    return [r for r in audit_rows() if r["request_id"] == rid]


def _steps_of(rid):
    return [r["step"] for r in _rows_of(rid)]


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _norm(raw: bytes) -> bytes:
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def _ke(fresh):
    return login(fresh, "knowledge_engineer_1", "KE-Demo-2026")


def _ap(fresh):
    return login(fresh, "approver_1", "AP-Demo-2026")


def _ad(fresh):
    return login(fresh, "admin_f1", "Admin-Demo-2026")


def _make_inquiry(fresh, token, part_no="TK-2026-0001", qty=10):
    st, raw = post(fresh, "/factory/api/inquiries", token=token,
                   body={"part_no": part_no, "qty": qty,
                         "requirements": "验收询盘（合成演示数据）"})
    assert st == 200, raw
    return jbody(raw)["id"]


def _make_draft(fresh, ke_token, part_no="TK-2026-0001", qty=10):
    inq = _make_inquiry(fresh, ke_token, part_no, qty)
    st, raw = post(fresh, "/factory/api/quotes", token=ke_token,
                   body={"inquiry_id": inq})
    assert st == 200, raw
    return jbody(raw)


# ---------- RBAC 四向矩阵（quote:write/quote:approve 互斥跨行） ----------


def test_rbac_four_way_matrix(fresh):
    ke, ap, ad = _ke(fresh), _ap(fresh), _ad(fresh)
    # knowledge_engineer：write ✓（建询盘/草稿），approve ✗（issue 403）
    inq = _make_inquiry(fresh, ke)
    assert inq == "INQ-0-0011"  # 语料已占 0001–0010，序号只增不复用
    st, raw = post(fresh, "/factory/api/quotes", token=ke,
                   body={"inquiry_id": inq})
    assert st == 200
    qid = jbody(raw)["id"]
    st, raw = post(fresh, f"/factory/api/quotes/{qid}/issue", token=ke)
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    # approver：approve ✓，write ✗（建询盘 403）
    st, raw = post(fresh, "/factory/api/inquiries", token=ap,
                   body={"part_no": "TK-2026-0001", "qty": 5,
                         "requirements": "x"})
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    # admin：两不沾（write/approve 均 403）
    st, raw = post(fresh, "/factory/api/inquiries", token=ad,
                   body={"part_no": "TK-2026-0001", "qty": 5,
                         "requirements": "x"})
    assert st == 403
    st, raw = post(fresh, f"/factory/api/quotes/{qid}/issue", token=ad)
    assert st == 403
    # denied 审计行数=403 次数（KE issue 1+AP write 1+admin 2）
    assert _denied_count() == 4


def test_issue_by_approver_end_to_end(fresh):
    ke, ap = _ke(fresh), _ap(fresh)
    q = _make_draft(fresh, ke)
    st, raw = post(fresh, f"/factory/api/quotes/{q['id']}/issue", token=ap)
    assert st == 200, raw
    body = jbody(raw)
    assert body["status"] == "issued" and body["billable"] is True
    assert body["issued_at"] and body["signature"]
    # 审计恰 2 行：cpq_event→metered（状态先行计量随后，S6）
    assert _steps_of(body["request_id"]) == ["cpq_event", "metered"]
    ev = _rows_of(body["request_id"])[0]
    assert ev["step"] == "cpq_event"
    assert ev["detail"] == {"event": "quote_issued", "quote_id": q["id"],
                            "rate_card_version": "v1.0", "from": "draft",
                            "to": "issued"}  # 契约 §6 第 11 例逐字
    assert ev["session_id"] is None
    mt = _rows_of(body["request_id"])[1]
    assert mt["step"] == "metered" and mt["detail"] == {"event_type": "quote_issued"}
    assert mt["session_id"] is None
    # billable_events 落行（白嫖迁移 billing_id+session_id=null）
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT event_type, session_id, billing_id FROM billable_events"
            " WHERE request_id=?", (body["request_id"],)).fetchone()
        assert row[0] == "quote_issued" and row[1] is None
        assert row[2].startswith("BE-") and len(row[2]) == 15
    finally:
        conn.close()
    # 签发后 verify=valid（S6）
    st, raw = get(fresh, f"/factory/api/quotes/{q['id']}/verify", token=ap)
    assert st == 200 and jbody(raw) == {"valid": True}


def test_issue_repeated_422_idempotent(fresh):
    ke, ap = _ke(fresh), _ap(fresh)
    q = _make_draft(fresh, ke)
    st, _ = post(fresh, f"/factory/api/quotes/{q['id']}/issue", token=ap)
    assert st == 200
    before = len(audit_rows())
    st, raw = post(fresh, f"/factory/api/quotes/{q['id']}/issue", token=ap)
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    after = audit_rows()
    assert len(after) == before  # 零审计（幂等保护防刷，S6）
    conn = sqlite3.connect(DB_PATH)
    try:
        n = conn.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
        assert n == 1  # 零计量（防刷口径）
    finally:
        conn.close()


def test_draft_verify_not_issued_red_line(fresh):
    ke = _ke(fresh)
    q = _make_draft(fresh, ke)
    st, raw = get(fresh, f"/factory/api/quotes/{q['id']}/verify", token=ke)
    assert st == 200
    assert jbody(raw) == {"valid": False, "reason": "not_issued"}  # 红线


# ---------- 询盘/快估/匹配失败 ----------


def test_inquiry_create_with_unknown_part_still_builds(fresh):
    ke = _ke(fresh)
    st, raw = post(fresh, "/factory/api/inquiries", token=ke,
                   body={"part_no": "TK-2026-9999", "qty": 3,
                         "requirements": "应拒单询盘（合成演示数据）"})
    assert st == 200
    body = jbody(raw)
    assert body["id"] == "INQ-0-0011" and body["status"] == "open"  # 序号只增不复用
    assert _steps_of(body["request_id"]) == []  # 询盘零审计行（行自身=trail）


def test_quick_estimate_two_directions(fresh):
    ke = _ke(fresh)
    easy = _make_inquiry(fresh, ke, "TK-2026-0001", 10)
    st, raw = post(fresh, f"/factory/api/inquiries/{easy}/quick-estimate",
                   token=ke)
    assert st == 200
    body = jbody(raw)
    assert body["tier"] == "small_easy" and body["quick_estimate"] == 1041163
    assert body["quick_estimate_cents_label"] == "快估参考价，非正式报价，不进签发"
    assert body["synthetic"] is True
    assert "layers" not in body and "signature" not in body  # 快估不进签发
    hard = _make_inquiry(fresh, ke, "TK-2026-0003", 20)
    st, raw = post(fresh, f"/factory/api/inquiries/{hard}/quick-estimate",
                   token=ke)
    assert st == 200
    assert jbody(raw) == {"refused": True,
                          "reason": "difficult_tier_quick_track_disabled",
                          "synthetic": True}  # 难档不给假数（design §5 形状逐字）
    assert _denied_count() == 0  # 快估/询盘零审计零 denied


def test_quick_estimate_refusal_inquiry_match_failed(fresh):
    ke = _ke(fresh)
    inq = _make_inquiry(fresh, ke, "TK-2026-9999", 5)
    st, raw = post(fresh, f"/factory/api/inquiries/{inq}/quick-estimate",
                   token=ke)
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    assert "process_match_failed" in jbody(raw)["error"]["message"]


def test_quote_create_process_match_failed_refuses(fresh):
    ke = _ke(fresh)
    inq = _make_inquiry(fresh, ke, "TK-2026-9999", 5)
    st, raw = post(fresh, "/factory/api/quotes", token=ke,
                   body={"inquiry_id": inq})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    assert "process_match_failed" in jbody(raw)["error"]["message"]
    conn = sqlite3.connect(DB_PATH)
    try:
        n = conn.execute("SELECT COUNT(*) FROM factory_quotes").fetchone()[0]
        assert n == 20  # 拒答不编造：零草稿落库
    finally:
        conn.close()


def test_quote_create_draft_with_layers_and_audit(fresh):
    ke = _ke(fresh)
    inq = _make_inquiry(fresh, ke, "TK-2026-0001", 10)
    st, raw = post(fresh, "/factory/api/quotes", token=ke,
                   body={"inquiry_id": inq})
    assert st == 200
    q = jbody(raw)
    assert q["id"] == "Q-0-0021" and q["status"] == "draft"
    assert q["rate_card_version"] == "v1.0"  # latest_published
    assert [l["layer"] for l in q["layers"]] == ["L1", "L2", "L3", "L4", "L5"]
    assert all({"layer", "name", "amount_cents", "inputs", "refs"} ==
               set(l) for l in q["layers"])
    assert sum(l["amount_cents"] for l in q["layers"]) == q["total_cents"]
    ev = _rows_of(q["request_id"])
    assert _steps_of(q["request_id"]) == ["cpq_event"]
    assert ev[0]["detail"] == {"event": "quote_created", "quote_id": q["id"],
                               "rate_card_version": "v1.0", "from": None,
                               "to": "draft"}  # 第 11 例逐字（创建 None→draft）


# ---------- 费率卡端点（S1） ----------


def test_rate_cards_read_and_publish(fresh):
    ke, ap = _ke(fresh), _ap(fresh)
    st, raw = get(fresh, "/factory/api/rate-cards", token=ap)
    assert st == 200
    rows = jbody(raw)["rate_cards"]
    assert [r["version"] for r in rows] == ["v1.0", "v1.1"]  # 版本升序确定性
    v10 = rows[0]
    assert v10["status"] == "published"
    assert v10["params"]["overhead_rate"] == 0.12   # 逐字（读端点直证）
    assert v10["params"]["profit_rate"] == 0.25
    assert v10["params"]["quick_estimate_factor"] == 2.5
    before = len(audit_rows())
    st, raw = post(fresh, "/factory/api/rate-cards/v1.1/publish", token=ke)
    assert st == 200
    body = jbody(raw)
    assert body["version"] == "v1.1" and body["status"] == "published"
    ev = _rows_of(body["request_id"])
    assert _steps_of(body["request_id"]) == ["cpq_event"]  # publish 审计 1 行
    assert ev[0]["detail"] == {"event": "rate_card_published",
                               "quote_id": None, "rate_card_version": "v1.1",
                               "from": "draft", "to": "published"}
    # 已 published=422；不存在=404 存在性不泄漏（逐字节一致跨资源）
    st, raw = post(fresh, "/factory/api/rate-cards/v1.1/publish", token=ke)
    assert st == 422
    st, raw = post(fresh, "/factory/api/rate-cards/v9.9/publish", token=ke)
    assert st == 404 and jbody(raw)["error"]["code"] == "E_CROSS_TENANT"
    # 读操作零审计行；写侧新增=publish 1 行 cpq_event+404 1 行 denied（存在性不泄漏先例）
    st, raw = get(fresh, "/factory/api/rate-cards", token=ap)
    assert st == 200
    added = audit_rows()[before:]
    assert [r["step"] for r in added] == ["cpq_event", "denied"]


# ---------- 解释页（S8 逐层下钻+HTML 标注） ----------


def test_explanation_layers_and_historical_refs(fresh):
    ke = _ke(fresh)
    q = _make_draft(fresh, ke, "TK-2026-0001", 10)
    st, raw = get(fresh, f"/factory/api/quotes/{q['id']}/explanation", token=ke)
    assert st == 200
    body = jbody(raw)
    assert body["quote_id"] == q["id"] and body["rate_card_version"] == "v1.0"
    assert body["total_cents"] == q["total_cents"]
    assert body["notice"] == "合成演示数据"
    for l in body["layers"]:
        assert {"layer", "name", "amount_cents", "inputs", "refs"} == set(l)
        assert {"rate_card_version", "hours_source", "process_card"} == \
            set(l["refs"])  # 逐层下钻字段在场（费率卡版本/工时来源/工艺卡可 null）
        assert l["inputs"]  # 公式回放（输入值逐项）非空
    assert set(body["layers"][0]["inputs"]) >= {"blank_l_mm", "margin_mm",
                                                "blank_weight_g"}
    hist = body["historical_refs"]
    assert q["id"] not in hist and len(hist) >= 4  # 同零件 issued 报价引用（语料 4 条）
    assert all(h.startswith("Q-0-") for h in hist)


def test_explanation_page_html_labels(fresh):
    ke = _ke(fresh)
    q = _make_draft(fresh, ke, "TK-2026-0001", 10)
    st, raw = get(fresh, f"/factory/api/quotes/{q['id']}/explanation/page",
                  token=ke)
    assert st == 200
    html = raw.decode("utf-8")
    assert "合成演示数据" in html  # 铁律 1 界面全覆盖
    assert "草稿未签发" in html  # draft 明示
    assert "TK-2026-0001" in html
    # 签发后页面不再标"草稿未签发"
    ap = _ap(fresh)
    st, _ = post(fresh, f"/factory/api/quotes/{q['id']}/issue", token=ap)
    assert st == 200
    st, raw = get(fresh, f"/factory/api/quotes/{q['id']}/explanation/page",
                  token=ke)
    html2 = raw.decode("utf-8")
    assert "草稿未签发" not in html2 and "合成演示数据" in html2


# ---------- outcome（S7 回流） ----------


def test_outcome_upsert_and_audit(fresh):
    ke = _ke(fresh)
    q = _make_draft(fresh, ke)
    st, raw = post(fresh, f"/factory/api/quotes/{q['id']}/outcome", token=ke,
                   body={"won": True, "reason": "中标", "actual_minutes": 42,
                         "actual_yield": "0.97"})
    assert st == 200
    body = jbody(raw)
    assert _steps_of(body["request_id"]) == ["cpq_event"]
    assert _rows_of(body["request_id"])[0]["detail"] == \
        {"event": "outcome_recorded", "quote_id": q["id"],
         "rate_card_version": "v1.0", "from": None, "to": None}
    st, raw = post(fresh, f"/factory/api/quotes/{q['id']}/outcome", token=ke,
                   body={"won": False, "reason": "价格未谈拢",
                         "actual_minutes": 38, "actual_yield": "0.99"})
    assert st == 200
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute("SELECT won, reason FROM factory_quote_outcomes"
                            " WHERE quote_id=?", (q["id"],)).fetchall()
        assert len(rows) == 1  # UPSERT 覆盖行数不涨
        assert rows[0] == (0, "价格未谈拢")
    finally:
        conn.close()


# ---------- 跨租户/不存在 404（存在性不泄漏） ----------


def test_quote_404_byte_identical_cross_tenant_and_missing(fresh):
    ke = _ke(fresh)
    q = _make_draft(fresh, ke)
    agent1 = login(fresh, "agent_1", "Agent-Demo-2026")  # 跨产品域
    ke2 = login(fresh, "knowledge_engineer_2", "KE2-Demo-2026")  # 同产品跨租户
    st1, raw1 = get(fresh, f"/factory/api/quotes/{q['id']}", token=agent1)
    st2, raw2 = get(fresh, f"/factory/api/quotes/{q['id']}", token=ke2)
    st3, raw3 = get(fresh, "/factory/api/quotes/Q-0-9999", token=ke)
    assert st1 == st2 == st3 == 404
    assert jbody(raw1)["error"]["code"] == "E_CROSS_TENANT"
    assert _norm(raw1) == _norm(raw2) == _norm(raw3)  # 逐字节一致


def test_quote_read_shapes(fresh):
    ke = _ke(fresh)
    q = _make_draft(fresh, ke)
    st, raw = get(fresh, f"/factory/api/quotes/{q['id']}", token=ke)
    assert st == 200
    body = jbody(raw)
    assert body["id"] == q["id"] and body["status"] == "draft"
    assert body["rate_card_version"] == "v1.0" and body["total_cents"] > 0
    assert len(body["layers"]) == 5
    assert body["issued_by"] is None and body["issued_at"] is None
    assert _steps_of(body["request_id"]) == []  # 读零审计
