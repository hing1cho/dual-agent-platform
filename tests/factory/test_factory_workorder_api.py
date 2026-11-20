"""T04 设备工单 API+检索处置+回填治理测试（specs/a-m4-2-ops-team-roi S2/S3/
design §2；TDD 先写先红）。

六端点（POST create/suggest/confirm-fix/close-visit/backfill+GET 列表）×RBAC
workorder:manage（knowledge_engineer/admin ✓、approver ✗ 403+denied 1 行、B 租户
域守卫 404=D-A1 同款）；跨租户/不存在 404 逐字节（存在性不泄漏）；422 零审计
（双步门反题=未 confirm 直接 close 422）。

检索处置（S2）：suggest=search_factory 谓词下推复用，带引用 doc_id/version/seq/
process；零命中=refused+自动建补录工单（replenish.open_ticket 幂等复用，**两域
工单衔接点仅此一处**——MW 行 replenish_ticket_id 引用 WO- 补录单 id）。

回填治理（S3）：backfill 仅限 closed（未办结 422）；经 base.knowledge.store
版本链创建 doc_type=policy 新文档（draft 态，chunk metadata 携带 equipment_id/
fault_mode/source=workorder/wo_id）；**无旁路端点**（publish 走既有知识端点
治理链）；draft 零召回（base 机制）→publish 后同故障检索命中（飞轮闭环双态
亲测）。成功路径零常规审计行（知识操作零审计先例）；denied 仅越权/跨租户路径。
"""
import json
import os
import sqlite3
import sys
from urllib.parse import quote

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, get, reset_state,
    start_server, stop_server,
)

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
NOW = "2026-11-21T09:00:00"  # 回填流程不依赖端点钟（端点经 base.clock）——仅断言载体列形态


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


def _wo_row(workorder_id):
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT id, status, fix_plan, fix_citations, fix_summary,"
            " replenish_ticket_id FROM factory_workorders WHERE id=?",
            (workorder_id,)).fetchone()
    finally:
        conn.close()
    return row


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _norm(raw: bytes) -> bytes:
    import re
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


# ---------- 创建+列表 ----------


def test_create_and_list(fresh):
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-001", "fault_desc": "进给轴温升异常（合成演示）"})
    assert st == 200
    body = jbody(raw)
    assert body["id"].startswith("MW-0-") and body["status"] == "reported"
    assert body["synthetic"] is True and "request_id" in body
    wo_id = body["id"]
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "", "fault_desc": "x"})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-001", "fault_desc": ""})
    assert st == 422
    st, raw = get(BASE, "/factory/api/workorders", token=token)
    assert st == 200
    ids = [r["id"] for r in jbody(raw)["workorders"]]
    assert wo_id in ids and len(ids) >= 16  # 种子 15+新建
    st, raw = post(BASE, "/factory/api/workorders", token=token, body={})
    assert st == 422


# ---------- RBAC 与域守卫 ----------


def test_rbac_matrix_and_domain_guard(fresh):
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-001", "fault_desc": "x"})
    wo_id = jbody(raw)["id"]
    before = _denied_count()
    st, raw = post(BASE, "/factory/api/workorders", token=_ap(BASE),
                   body={"equipment_id": "EQ-M-001", "fault_desc": "x"})
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    assert _denied_count() == before + 1  # denied 恰 1 行
    st, raw = get(BASE, "/factory/api/workorders", token=_ap(BASE))
    assert st == 403
    # B 租户 admin（持 workorder:manage）→ 域守卫 404 E_CROSS_TENANT+denied
    bt = login(BASE, "admin_1", "Admin-Demo-2026")
    before = _denied_count()
    st, raw = post(BASE, "/factory/api/workorders", token=bt,
                   body={"equipment_id": "EQ-M-001", "fault_desc": "x"})
    assert st == 404 and jbody(raw)["error"]["code"] == "E_CROSS_TENANT"
    assert _denied_count() == before + 1


def test_cross_tenant_not_found_byte_identical(fresh):
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders/MW-0-9999/suggest",
                   token=token, body={})
    b1 = raw
    assert st == 404 and jbody(raw)["error"]["code"] == "E_CROSS_TENANT"
    st, raw = post(BASE, "/factory/api/workorders/MW-9-0001/suggest",
                   token=token, body={})
    assert st == 404 and _norm(raw) == _norm(b1)  # 存在性不泄漏逐字节


# ---------- 检索处置（S2） ----------


def test_suggest_with_citation(fresh):
    """已发布处置记录在库 → suggest 带引用 → diagnosed（fix_plan+citations 落库）。"""
    from base.knowledge.chunk import chunk_content
    from base.knowledge.store import create_document, publish
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-003", "fault_desc": "主轴异响"})
    wo_id = jbody(raw)["id"]
    before = _denied_count()
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/suggest", token=token,
                   body={})
    assert st == 200
    body = jbody(raw)
    # 冷启动（无已发布处置记录）→ refused+转补录工单（飞轮入口）
    assert body["refused"] is True and body["ticket_id"].startswith("WO-")
    assert _wo_row(wo_id)[5] == body["ticket_id"]  # MW 行引用 WO- 补录单 id
    assert _denied_count() == before  # 零 denied（正常业务路径）
    # 治理链铺库：发布一条同故障处置记录（base.store 同链，非旁路——与 backfill
    # 同一 create_document 入口；测试铺库用）
    conn = sqlite3.connect(DB_PATH)
    try:
        content = "设备 EQ-M-003 主轴异响处置记录：检查动平衡并更换主轴轴承（合成演示数据）"
        chunks = [dict(c, metadata={"equipment_id": "EQ-M-003", "fault_mode": "主轴异响",
                                    "source": "workorder", "wo_id": "MW-0-0013"})
                  for c in chunk_content("policy", "EQ-M-003 主轴异响处置记录（合成演示数据）", content)]
        doc = create_document(conn, "factory_demo", "policy",
                              "EQ-M-003 主轴异响处置记录（合成演示数据）", content, chunks,
                              now="2026-11-21T09:00:00")
        publish(conn, doc["id"], now="2026-11-21T09:05:00")
    finally:
        conn.close()
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/suggest", token=token,
                   body={})
    assert st == 200
    body = jbody(raw)
    assert body["refused"] is False and body["status"] == "diagnosed"
    cits = body["citations"]
    assert cits and {"doc_id", "version", "seq", "process"} <= set(cits[0])
    row = _wo_row(wo_id)
    assert row[1] == "diagnosed" and row[3]  # fix_citations JSON 列落库


def test_suggest_refusal_ticket_idempotent(fresh):
    """零命中拒答转补录：同工单重复 suggest 拒答 → 同一 WO- 补录单幂等复用
    （replenish.open_ticket 语义，两域衔接唯一出口）。"""
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-005", "fault_desc": "张力轮摆动异常（合成演示）"})
    wo_id = jbody(raw)["id"]
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/suggest", token=token, body={})
    t1 = jbody(raw)["ticket_id"]
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/suggest", token=token, body={})
    t2 = jbody(raw)["ticket_id"]
    assert t1 == t2 and t1.startswith("WO-")
    st, raw = get(BASE, "/factory/api/replenish", token=token)
    assert any(t["id"] == t1 for t in jbody(raw)["tickets"])


# ---------- 双步门+回访（S2 API 面） ----------


def test_two_step_gate_on_api(fresh):
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-002", "fault_desc": "冷却不足报警"})
    wo_id = jbody(raw)["id"]
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/close-visit", token=token, body={})
    assert st == 422 and "非法迁移" in jbody(raw)["error"]["message"]  # 未 confirm 不闭合
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/confirm-fix", token=token,
                   body={"fix_summary": "清洗水箱更换水泵（合成演示数据）"})
    assert st == 200 and jbody(raw)["status"] == "fix_confirmed"
    assert jbody(raw)["fix_confirmed_at"]  # 注入钟载体
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/close-visit", token=token, body={})
    assert st == 200 and jbody(raw)["status"] == "closed"
    assert jbody(raw)["closed_at"]
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/confirm-fix", token=token,
                   body={"fix_summary": "x"})
    assert st == 422  # closed 终态
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/confirm-fix", token=token,
                   body={})
    assert st == 422  # 摘要必填 fail closed


# ---------- 回填治理（S3：双态亲测+无旁路） ----------


def test_backfill_governance_flywheel(fresh):
    """S3 飞轮闭环双态：closed → backfill（draft 态+metadata 素材）→ 检索零召回
    →publish（治理链端点）→ 同故障 suggest 命中回填记录（引用 doc_id=回填文档）。"""
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-004", "fault_desc": "油雾回收不畅"})
    wo_id = jbody(raw)["id"]
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/confirm-fix", token=token,
                   body={"fix_summary": "更换油雾回收滤芯并清堵管路（合成演示数据）"})
    assert st == 200
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/close-visit", token=token, body={})
    assert st == 200
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/suggest", token=token, body={})
    assert jbody(raw)["refused"] is True  # 回填前检索不命中（双态第一态）
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/backfill", token=token, body={})
    assert st == 200
    body = jbody(raw)
    doc_id, status = body["doc_id"], body["status"]
    assert doc_id.startswith("KB-0-") and status == "draft"  # draft 态（治理链）
    # draft 零召回（base 机制：FTS 仅含 published 版本）
    st, raw = get(BASE, "/factory/api/knowledge/search?q=" + quote("油雾回收不畅"), token=token)
    assert st == 200 and jbody(raw)["results"] == []
    # publish 走既有知识端点（无旁路端点）
    st, raw = post(BASE, f"/factory/api/knowledge/documents/{doc_id}/publish",
                   token=token, body={})
    assert st == 200 and jbody(raw)["status"] == "published"
    st, raw = get(BASE, "/factory/api/knowledge/search?q=" + quote("油雾回收不畅"), token=token)
    assert st == 200 and jbody(raw)["results"]  # 回填后命中（双态第二态）
    st, raw = post(BASE, f"/factory/api/workorders/{wo_id}/suggest", token=token, body={})
    assert st == 200 and jbody(raw)["refused"] is False
    assert jbody(raw)["citations"][0]["doc_id"] == doc_id  # 引用=回填文档（飞轮闭环）
    # 回填素材结构（chunk metadata 携带 equipment/fault_mode/source/wo_id）
    conn = sqlite3.connect(DB_PATH)
    try:
        mds = [json.loads(r[0]) for r in conn.execute(
            "SELECT metadata FROM knowledge_chunks WHERE doc_id=? AND metadata"
            " IS NOT NULL", (doc_id,)).fetchall()]
    finally:
        conn.close()
    assert mds and all(m.get("source") == "workorder" and m.get("wo_id") == wo_id
                       and m.get("equipment_id") == "EQ-M-004" for m in mds)


def test_backfill_requires_closed(fresh):
    """回填仅限 closed（未办结 422；reported/diagnosed/fix_confirmed 均不可）。"""
    token = _ke(BASE)
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-005", "fault_desc": "导轮磨损"})
    wo_reported = jbody(raw)["id"]
    st, raw = post(BASE, f"/factory/api/workorders/{wo_reported}/backfill",
                   token=token, body={})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    st, raw = post(BASE, f"/factory/api/workorders/{wo_reported}/confirm-fix",
                   token=token, body={"fix_summary": "y"})
    wo_fixconf = jbody(raw)["id"]
    st, raw = post(BASE, f"/factory/api/workorders/{wo_fixconf}/backfill",
                   token=token, body={})
    assert st == 422


def test_no_bypass_write_endpoint_absent(fresh):
    """无旁路直写端点（S3）：路由面仅六端点——grep 路由注册=6，无 backfill-publish
    合体端点/无知识直写口。"""
    src = open(os.path.join(REPO_ROOT, "apps", "factory", "routers", "workorder.py"),
               encoding="utf-8").read()
    assert src.count("@router.") == 6
    assert "/publish" not in src  # 无 publish 路由（publish 仅经既有知识端点治理链）


def test_workorder_success_zero_audit_rows(fresh):
    """成功路径零常规审计行（知识/工单操作零审计先例；denied 仅拒绝路径）。"""
    token = _ke(BASE)
    before = _denied_count()
    st, raw = post(BASE, "/factory/api/workorders", token=token,
                   body={"equipment_id": "EQ-M-001", "fault_desc": "x"})
    rid = jbody(raw)["request_id"]
    rows = [r for r in audit_rows() if r.get("request_id") == rid]
    assert rows == []  # 零常规审计行
    assert _denied_count() == before
