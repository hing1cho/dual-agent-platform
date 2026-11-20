"""T07 ROI 看板测试（specs/a-m4-2-ops-team-roi S5/design §4；TDD 先写先红）。

四指标全重算（billable_events/quotes/inquiries/audit 行重算推导，accept 亲测对
账误差 0）+口径文档同源（definition/denominator/window/source per 指标）：
①报价端到端时效中位（INQ created→quote issued 配对；**未签发按观察窗上限截尾
计入中位样本+截尾计数单列**；unpaired 历史报价不入时效样本=如实 n）+**签发率
同屏**（防放弃难单刷时效）；
②报价采纳率="未修改直接签发"÷草稿总数（Demo 口径：报价行金额/工艺路线不可变，
未修改=逐层引擎重算零 diff——篡改反题亲测；措辞不计；编辑日志生产口径留生产
设计，诚实矩阵登记）；
③拒答率=refused chat÷chat 总请求（**runtime 口径**，audit 行重算；与评测口径
#19 两口径并记不互算——0011 课一，definition 字段注明）；
④知识命中率=**恒挂起不填估计值**（{"status":"suspended"}，分母=剔除应拒答题，
待 G-A60 标注——#8/#19 先例）。
跨租户隔离（本租户谓词+他租户 absence）；RBAC=dashboard:view；HTML=cpq_views
先例（string.Template+合成标注+截尾/挂起/draft 口径页内明示）。
"""
import json
import os
import sqlite3
import statistics
import sys
from datetime import datetime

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


def _ke(base):
    return login(base, "knowledge_engineer_1", "KE-Demo-2026")


def _ap(base):
    return login(base, "approver_1", "AP-Demo-2026")


def _craft_paired_quotes(base, ke, ap):
    """构造配对样本：1 询盘→草稿（未签发=截尾样本）+1 询盘→草稿→签发（时效
    样本）。返回 (draft_id, issued_id)。"""
    ids = []
    for part, issue in (("TK-2026-0001", False), ("TK-2026-0002", True)):
        st, raw = post(BASE, "/factory/api/inquiries", token=ke,
                       body={"part_no": part, "qty": 5,
                             "requirements": "ROI 配对样本（合成演示数据）"})
        inq_id = jbody(raw)["id"]
        st, raw = post(BASE, "/factory/api/quotes", token=ke,
                       body={"inquiry_id": inq_id})
        qid = jbody(raw)["id"]
        if issue:
            st, raw = post(BASE, f"/factory/api/quotes/{qid}/issue", token=ap,
                           body={})
            assert st == 200
        ids.append(qid)
    return ids[0], ids[1]


def _independent_roi(db_path, tenant_id):
    """独立 SQL 复算（accept 对账同款方法）：时效样本/截尾/签发/采纳/拒答。"""
    from apps.factory.costing import compute_layers
    conn = sqlite3.connect(db_path)
    try:
        quotes = conn.execute(
            "SELECT id, inquiry_id, status, created_at, issued_at, total_cents,"
            " rate_card_version, qty FROM factory_quotes WHERE tenant_id=?"
            " ORDER BY id", (tenant_id,)).fetchall()
        inq_created = {r[0]: r[1] for r in conn.execute(
            "SELECT id, created_at FROM factory_inquiries WHERE tenant_id=?",
            (tenant_id,)).fetchall()}
    finally:
        conn.close()
    leads, censored = [], 0
    for q in quotes:
        inq_ts = inq_created.get(q[1]) if q[1] else None
        if not inq_ts:
            continue  # unpaired 历史报价不入时效样本
        if q[2] == "issued":
            leads.append((datetime.fromisoformat(q[4])
                          - datetime.fromisoformat(inq_ts)).total_seconds())
        else:
            leads.append(None)  # 截尾样本（until=now 由调用方替换）
    issued = sum(1 for q in quotes if q[2] == "issued")
    # 采纳=issued 且逐层引擎重算零 diff（rate_card 用自身版本参数）
    adopted = 0
    for q in quotes:
        if q[2] != "issued":
            continue
        conn = sqlite3.connect(db_path)
        try:
            params = json.loads(conn.execute(
                "SELECT params FROM factory_rate_cards WHERE version=?",
                (q[6],)).fetchone()[0])
            prow = conn.execute(
                "SELECT part_no, name, blank_l_mm, blank_w_mm, blank_h_mm,"
                " material_grade FROM factory_parts WHERE part_no=(SELECT"
                " part_no FROM factory_quotes WHERE id=?)", (q[0],)).fetchone()
            part = dict(zip(("part_no", "name", "blank_l_mm", "blank_w_mm",
                             "blank_h_mm", "material_grade"), prow))
            route = [dict(zip(("seq", "name", "equipment_id", "minutes_per_piece",
                               "outsourced"), r)) for r in conn.execute(
                "SELECT seq, name, equipment_id, minutes_per_piece, outsourced"
                " FROM factory_processes WHERE part_no=? ORDER BY seq",
                (part["part_no"],))]
            equip = {r[0]: {"equipment_id": r[0], "name": r[1],
                            "rate_cents_per_hour": r[2]} for r in conn.execute(
                "SELECT equipment_id, name, rate_cents_per_hour FROM"
                " factory_equipment")}
            mat = conn.execute(
                "SELECT grade, unit_price_cents_per_kg, density_g_cm3 FROM"
                " factory_materials WHERE grade=?",
                (part["material_grade"],)).fetchone()
            l3 = json.loads(conn.execute(
                "SELECT inputs FROM factory_quote_layers WHERE quote_id=? AND"
                " layer='L3'", (q[0],)).fetchone()[0])
            stored = {r[0]: r[1] for r in conn.execute(
                "SELECT layer, amount_cents FROM factory_quote_layers"
                " WHERE quote_id=?", (q[0],)).fetchall()}
            qty = conn.execute("SELECT qty FROM factory_quotes WHERE id=?",
                               (q[0],)).fetchone()[0]
        finally:
            conn.close()
        material = dict(zip(("grade", "unit_price_cents_per_kg", "density_g_cm3"),
                            mat))
        result = compute_layers(part, route, equip, material,
                                {"version": q[6], "params": params},
                                qty, l3["season_flag"], l3["repeat_flag"])
        eng = {l["layer"]: l["amount_cents"] for l in result["layers"]}
        if eng == stored:
            adopted += 1
    # 拒答（runtime 口径）：audit 行重算
    received = [r for r in audit_rows()
                if r.get("tenant_id") == tenant_id and r["step"] == "received"]
    refused = [r for r in audit_rows()
               if r.get("tenant_id") == tenant_id and r["step"] == "responded"
               and (r.get("detail") or {}).get("refused") is True]
    return {"leads": leads, "censored": censored, "issued": issued,
            "total": len(quotes), "adopted": adopted,
            "refused": len(refused), "chat_total": len(received)}


# ---------- ④恒挂起 + 口径文档同源 ----------


def test_knowledge_hit_rate_suspended_no_estimate(fresh):
    ke = _ke(BASE)
    st, raw = get(BASE, "/factory/api/roi", token=ke)
    assert st == 200
    body = jbody(raw)
    khr = body["metrics"]["knowledge_hit_rate"]
    assert khr["status"] == "suspended"
    assert "G-A60" in khr["reason"]
    assert "value" not in khr and "estimate" not in json.dumps(khr)


def test_definitions_documented_per_metric(fresh):
    ke = _ke(BASE)
    st, raw = get(BASE, "/factory/api/roi", token=ke)
    body = jbody(raw)
    defs = body["definitions"]
    for key in ("quote_lead_time", "issue_rate", "adoption_rate",
                "refusal_rate", "knowledge_hit_rate"):
        d = defs[key]
        assert {"definition", "denominator", "window", "source"} <= set(d), key
    assert "#19" in defs["refusal_rate"]["definition"]  # 两口径并记不互算注明
    assert "截尾" in defs["quote_lead_time"]["definition"]
    assert "未修改" in defs["adoption_rate"]["definition"]


# ---------- ①时效+截尾+签发率同屏 ----------


def test_lead_time_truncation_and_issue_rate_same_screen(fresh):
    ke, ap = _ke(BASE), _ap(BASE)
    draft_id, issued_id = _craft_paired_quotes(BASE, ke, ap)
    st, raw = get(BASE, "/factory/api/roi", token=ke)
    body = jbody(raw)
    m = body["metrics"]
    lt = m["quote_lead_time"]
    assert lt["censored_count"] == 1  # 草稿截尾单列
    assert lt["n_samples"] == lt["censored_count"] + lt["issued_count_paired"]
    assert lt["issued_count_paired"] == 1
    # 中位=可独立重算（含截尾样本；until=now 注入）
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT q.inquiry_id, q.status, q.issued_at, i.created_at"
            " FROM factory_quotes q JOIN factory_inquiries i ON i.id=q.inquiry_id"
            " WHERE q.tenant_id='factory_demo'").fetchall()
        now_iso = body["window"]["until"]
    finally:
        conn.close()
    leads = []
    for inq_id, status, issued_at, inq_ts in rows:
        base_ts = datetime.fromisoformat(inq_ts)
        end_ts = datetime.fromisoformat(issued_at if status == "issued"
                                        else now_iso)
        leads.append((end_ts - base_ts).total_seconds())
    assert statistics.median(leads) == pytest.approx(lt["median_seconds"])
    ir = m["issue_rate"]
    assert ir["numerator"] == 21 and ir["denominator"] == 22  # 种子 20 issued+新 1 issued+1 draft
    assert abs(ir["value"] - 21 / 22) < 1e-9  # 签发率同屏
    assert ir["denominator"] > ir["numerator"]  # 放弃难单不可刷满（口径在位）


# ---------- ②采纳率（未修改=引擎重算零 diff；篡改反题） ----------


def test_adoption_rate_engine_faithful_and_tamper_red(fresh):
    ke, ap = _ke(BASE), _ap(BASE)
    draft_id, issued_id = _craft_paired_quotes(BASE, ke, ap)
    st, raw = get(BASE, "/factory/api/roi", token=ke)
    m = jbody(raw)["metrics"]
    ar = m["adoption_rate"]
    assert ar["numerator"] == 21 and ar["denominator"] == 22  # 全部引擎忠实
    # 篡改反题：直接改库一笔 issued 报价的层金额（模拟线下修改）
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("UPDATE factory_quote_layers SET amount_cents=amount_cents+7"
                     " WHERE quote_id=? AND layer='L4'", (issued_id,))
        conn.commit()
    finally:
        conn.close()
    st, raw = get(BASE, "/factory/api/roi", token=ke)
    ar2 = jbody(raw)["metrics"]["adoption_rate"]
    assert ar2["numerator"] == 20  # 篡改行不再"未修改"（重算零 diff 判据承载）
    assert ar2["denominator"] == ar["denominator"]


# ---------- ③拒答率（runtime 口径）+对账误差 0 ----------


def test_refusal_rate_runtime_and_reconcile(fresh):
    ke = _ke(BASE)
    st, raw = post(BASE, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "帮我查图纸"})  # resolved
    assert jbody(raw)["status"] == "resolved"
    st, raw = post(BASE, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": "量子纠缠维修法"})  # refused
    assert jbody(raw)["refused"] is True
    st, raw = get(BASE, "/factory/api/roi", token=ke)
    m = jbody(raw)["metrics"]
    rr = m["refusal_rate"]
    assert rr["numerator"] == 1 and rr["denominator"] == 2
    assert abs(rr["value"] - 0.5) < 1e-9
    # 独立复算误差 0（accept 同款方法）
    ind = _independent_roi(DB_PATH, "factory_demo")
    assert ind["refused"] == rr["numerator"]
    assert ind["chat_total"] == rr["denominator"]


# ---------- 跨租户隔离 + RBAC + HTML ----------


def test_roi_tenant_isolation(fresh):
    ke2 = login(BASE, "knowledge_engineer_2", "KE2-Demo-2026")
    st, raw = get(BASE, "/factory/api/roi", token=ke2)
    assert st == 200
    body = jbody(raw)
    assert body["tenant_id"] == "factory_demo_2"
    m = body["metrics"]
    assert m["refusal_rate"]["denominator"] == 0
    assert m["refusal_rate"]["value"] is None  # 分母 0=不假装（n 如实）
    assert m["issue_rate"]["numerator"] == 20  # 姊妹库种子报价（本租户谓词）
    ke1 = _ke(BASE)
    st, raw = get(BASE, "/factory/api/roi", token=ke1)
    assert jbody(raw)["tenant_id"] == "factory_demo"


def test_roi_rbac_and_domain_guard(fresh):
    ke = _ke(BASE)
    st, raw = get(BASE, "/factory/api/roi", token=ke)
    assert st == 200
    ap = _ap(BASE)
    st, raw = get(BASE, "/factory/api/roi", token=ap)
    assert st == 200  # dashboard:view（approver 持有）
    badmin = login(BASE, "admin_1", "Admin-Demo-2026")  # B 租户 admin
    st, raw = get(BASE, "/factory/api/roi", token=badmin)
    assert st == 404 and jbody(raw)["error"]["code"] == "E_CROSS_TENANT"


def test_roi_view_html_annotations(fresh):
    ke = _ke(BASE)
    st, raw = get(BASE, "/factory/api/roi/view", token=ke, raw=True)
    html = raw.decode("utf-8")
    assert st == 200 and "合成演示数据" in html
    assert "截尾" in html and "挂起" in html  # 口径页内明示
