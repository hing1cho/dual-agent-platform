"""T03 补录工单机制测试（specs/a-m3-qa-eval S3/design §3；TDD 先写先红）。

- 纯函数层：open 建单（WO- 契约 §1 前缀）/同租户同 query 幂等复用/retest 绿→
  resolved+resolution=retest_green+resolved_doc_id+resolved_at/retest 仍拒→open 保持；
- 状态机唯一出口=retest 机器判据（无人工关闭端点——路由表穷举+grep 双证）；
- 时钟注入：created_at/resolved_at=注入 now（契约 §3，apps/factory 零本地钟）；
- 端点层：RBAC=A M1 矩阵（admin_f1/knowledge_engineer_1 ✓，approver_1 ✗ 403+denied
  1 行——**D-T03-1**：S3 括注"knowledge_engineer 越权=403"与 A M1 矩阵
  （knowledge_engineer 有 knowledge:manage）冲突，按 S7/D-T07-1 控制口径
  "RBAC=A M1 矩阵"执行=ke 放行/approver 403，交审计定性（M-2 同构先例））；
  跨租户 retest=404 E_CROSS_TENANT 与未知工单逐字节一致（存在性不泄漏）；
  retest 成功路径审计恰 1 行 step=retested（detail={ticket_id,resolution}，
  design §3——列表/建单零额外行）。
"""
import json
import os
import sqlite3
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from apps.factory import replenish  # noqa: E402  （T03a 红拍期 ImportError=自然红）
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, get, reset_state,
    start_server, stop_server)

FIXED_NOW = "2026-11-19T00:00:00"
TENANT = "factory_demo"
PACK_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs", "machining_query.json")
QA_CASES = os.path.join(REPO_ROOT, "data", "factory", "qa_eval", "cases.json")


# ---------- 纯函数层（scratch 库+注入钟） ----------


@pytest.fixture()
def conn(tmp_path):
    import data.synthetic.seed as seed_mod
    saved = seed_mod.TENANT_DIR
    seed_mod.TENANT_DIR = str(tmp_path)
    c = sqlite3.connect(seed_mod.seed_factory_tenant())
    replenish.ensure_tickets_schema(c)
    seed_mod.TENANT_DIR = saved
    yield c
    c.close()


def test_open_ticket_creates_open_row(conn):
    t = replenish.open_ticket(conn, TENANT, "TK-2026-9999 等离子喷涂", "req-x1", FIXED_NOW)
    assert t["id"].startswith("WO-0-")  # 契约 §1 工单前缀（factory_demo 租户号=0 同 KB 先例）
    row = conn.execute("SELECT tenant_id, query_text, status, created_request_id,"
                       " created_at FROM factory_replenish_tickets WHERE id=?",
                       (t["id"],)).fetchone()
    assert row[0] == TENANT and row[2] == "open"
    assert row[3] == "req-x1" and row[4] == FIXED_NOW  # 时钟注入（非本地钟）


def test_same_query_idempotent_reuse(conn):
    a = replenish.open_ticket(conn, TENANT, "同一查询", "req-a", FIXED_NOW)
    b = replenish.open_ticket(conn, TENANT, "同一查询", "req-b", "2026-11-20T00:00:00")
    assert b["id"] == a["id"] and b["reused"] is True
    assert conn.execute("SELECT COUNT(*) FROM factory_replenish_tickets"
                        ).fetchone()[0] == 1  # 不重复建行
    c = replenish.open_ticket(conn, TENANT, "另一查询", "req-c", FIXED_NOW)
    assert c["id"] != a["id"] and c["reused"] is False


def test_retest_green_closes_ticket(conn):
    """拒答建单→补录发布→同题复测绿→resolved+retest_green（飞轮机器判据语义层）。"""
    t = replenish.open_ticket(conn, TENANT, "TK-2026-9999 等离子喷涂 氦气保护",
                              "req-x1", FIXED_NOW)
    pack = json.load(open(PACK_PATH, encoding="utf-8"))
    refused = replenish.retest(conn, t["id"], TENANT, FIXED_NOW,
                               rag_fn=lambda q: {"status": "unresolved",
                                                 "refused": True, "citations": []})
    assert refused["ticket_status"] == "open"  # 仍拒→保持 open，响应如实
    row = conn.execute("SELECT status, resolution, resolved_doc_id, resolved_at"
                       " FROM factory_replenish_tickets WHERE id=?",
                       (t["id"],)).fetchone()
    assert row[0] == "open" and row[1] is None
    # 补录后复测绿：rag_fn 返回 resolved+citations 非空
    green = replenish.retest(conn, t["id"], TENANT, "2026-11-19T01:00:00",
                             rag_fn=lambda q: {"status": "resolved",
                                               "refused": False,
                                               "citations": [{"doc_id": "KB-0-004"}]})
    assert green["ticket_status"] == "resolved"
    row = conn.execute("SELECT status, resolution, resolved_doc_id, resolved_at"
                       " FROM factory_replenish_tickets WHERE id=?",
                       (t["id"],)).fetchone()
    assert row == ("resolved", "retest_green", "KB-0-004", "2026-11-19T01:00:00")


def test_retest_refused_citation_empty_keeps_open(conn):
    """resolved 但 citations 空=不构成答案（S1）→ 不关闭。"""
    t = replenish.open_ticket(conn, TENANT, "查询 A", "req-x1", FIXED_NOW)
    out = replenish.retest(conn, t["id"], TENANT, FIXED_NOW,
                           rag_fn=lambda q: {"status": "resolved",
                                             "refused": False, "citations": []})
    assert out["ticket_status"] == "open"


def test_retest_unknown_ticket_raises(conn):
    with pytest.raises(replenish.TicketNotFound):
        replenish.retest(conn, "WO-0-9999", TENANT, FIXED_NOW, rag_fn=lambda q: {})


def test_no_manual_close_exit():
    """S3：工单唯一关闭出口=retest 机器判据——路由表穷举（无 close 端点）+
    模块源零人工关闭字面量（won't-fix 语义不设，design §3）。"""
    from apps.factory.routers import replenish as rr
    paths = sorted({r.path for r in rr.router.routes})
    assert paths == ["/api/replenish", "/api/replenish/{ticket_id}/retest"]
    methods = {r.path: sorted(r.methods) for r in rr.router.routes}
    assert methods["/api/replenish"] == ["GET"]
    assert methods["/api/replenish/{ticket_id}/retest"] == ["POST"]
    src = open(os.path.join(REPO_ROOT, "apps", "factory", "routers",
                            "replenish.py"), encoding="utf-8").read()
    assert "close" not in src.lower().replace("conn.close()", "").replace(
        "db.close()", "").replace("finally", "")
    rsrc = open(os.path.join(REPO_ROOT, "apps", "factory", "replenish.py"),
                encoding="utf-8").read()
    assert "datetime.now" not in rsrc and "utcnow" not in rsrc  # 时钟注入 grep 对偶


# ---------- 端点层（服务+矩阵+审计形状） ----------


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _chat(fresh, token, text):
    st, raw = post(fresh, "/factory/api/chat", token=token,
                   body={"session_id": None, "text": text})
    return st, jbody(raw)


def test_replenish_list_and_retest_endpoints(fresh):
    admin = login(fresh, "admin_f1", "Admin-Demo-2026")
    # 先经 chat 拒答建单（fallback 态——接线在 T04，本测试期 chat 仍 3 行不建单时
    # 直接调纯函数造数；T04 后该断言仍成立）
    st, body = _chat(fresh, admin, "TK-2026-9999 等离子喷涂 氦气保护")
    if not body.get("refused"):
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                          "factory_demo.db"))
        try:
            replenish.open_ticket(db, TENANT, "TK-2026-9999 等离子喷涂 氦气保护",
                                  "req-manual", FIXED_NOW)
            db.commit()
        finally:
            db.close()
    st, raw = get(fresh, "/factory/api/replenish", token=admin)
    assert st == 200
    body = jbody(raw)
    assert isinstance(body["tickets"], list)
    tid = body["tickets"][0]["id"] if body["tickets"] else "WO-0-0001"
    st2, raw2 = post(fresh, f"/factory/api/replenish/{tid}/retest", token=admin,
                     body={})
    assert st2 == 200
    out = jbody(raw2)
    assert out["ticket_status"] in ("open", "resolved")
    # retest 审计恰 1 行 step=retested（detail={ticket_id,resolution}）
    rows = [r for r in audit_rows() if r["step"] == "retested"]
    assert len(rows) == 1
    assert rows[0]["detail"]["ticket_id"] == tid
    assert "resolution" in rows[0]["detail"]


def test_replenish_rbac_matrix(fresh):
    """RBAC=A M1 矩阵（D-T03-1 控制口径）：admin_f1/knowledge_engineer_1 ✓，
    approver_1 ✗ 403+denied 1 行（矩阵零改动）。"""
    admin = login(fresh, "admin_f1", "Admin-Demo-2026")
    st, raw = get(fresh, "/factory/api/replenish", token=admin)
    assert st == 200
    ke = login(fresh, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = get(fresh, "/factory/api/replenish", token=ke)
    assert st == 200  # A M1 矩阵：knowledge_engineer 有 knowledge:manage
    before = _denied_count()
    ap = login(fresh, "approver_1", "AP-Demo-2026")
    st, raw = get(fresh, "/factory/api/replenish", token=ap)
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    st2, raw2 = post(fresh, "/factory/api/replenish/WO-0-0001/retest", token=ap,
                     body={})
    assert st2 == 403 and jbody(raw2)["error"]["code"] == "E_FORBIDDEN"
    assert _denied_count() - before == 2  # 每请求恰 1 行 denied
    st3, raw3 = get(fresh, "/factory/api/replenish")
    assert st3 == 401 and _denied_count() - before == 3  # 匿名 401+denied


def test_retest_cross_tenant_404_byte_identical(fresh):
    """跨租户/未知工单=404 E_CROSS_TENANT 两响应逐字节一致（存在性不泄漏，
    request_id 归一比较——tests.helpers.norm 先例）。"""
    from scripts._accept_lib import norm  # request_id 归一（存在性不泄漏取证先例）
    db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                      "factory_demo.db"))
    try:
        replenish.ensure_tickets_schema(db)
        t = replenish.open_ticket(db, TENANT, "跨租户探针", "req-ct", FIXED_NOW)
        db.commit()
    finally:
        db.close()
    other = login(fresh, "admin_1", "Admin-Demo-2026")  # retail_demo_1 admin
    admin = login(fresh, "admin_f1", "Admin-Demo-2026")
    st1, raw1 = post(fresh, f"/factory/api/replenish/{t['id']}/retest",
                     token=other, body={})
    st2, raw2 = post(fresh, "/factory/api/replenish/WO-0-9999/retest",
                     token=other, body={})
    assert st1 == st2 == 404
    assert norm(raw1) == norm(raw2)
    st3, raw3 = post(fresh, f"/factory/api/replenish/{t['id']}/retest",
                     token=admin, body={})
    assert st3 == 200  # 本租户可达


def test_list_tenant_predicate(conn):
    """本租户谓词入库查询（单元级双租户行隔离）。"""
    replenish.open_ticket(conn, "factory_demo", "查询 A", "req-a", FIXED_NOW)
    replenish.open_ticket(conn, "retail_demo_1", "查询 B", "req-b", FIXED_NOW)
    a = replenish.list_tickets(conn, "factory_demo")
    b = replenish.list_tickets(conn, "retail_demo_1")
    assert len(a) == 1 and a[0]["query_text"] == "查询 A"
    assert len(b) == 1 and b[0]["query_text"] == "查询 B"
