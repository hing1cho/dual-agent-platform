"""T07 知识 API + RBAC 测试（B-S5 specs.md S4/S5，server 级）。

manage 端点全流程（导入/PUT/publish/deprecate）、检索端点、RBAC 403 全组合
（denied 审计）、CSV 脏行混合 per-row 结果、422 校验、跨租户结构性不可见。
"""
import json
import os
import sys
import urllib.parse

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    audit_rows, get, http, jbody, login, post, reset_state, start_server,
    stop_server,
)


@pytest.fixture()
def fresh():
    reset_state()
    proc = start_server()
    yield f"http://127.0.0.1:8000"
    stop_server(proc)


def _tokens(base):
    return {
        "admin": login(base, "admin_1", "Admin-Demo-2026"),
        "agent": login(base, "agent_1", "Agent-Demo-2026"),
        "viewer": login(base, "viewer_1", "Viewer-Demo-2026"),
    }


def _svc_token(base):
    st, raw = post(base, "/api/auth/login", body={
        "type": "service", "client_id": "svc_after_sales_1",
        "client_secret": "Svc-Demo-2026"})
    assert st == 200
    return jbody(raw)["token"]


def _create_doc(base, token, title="物流咨询", content="Q: 发货多久？\nA: 2-4 天。",
                doc_type="faq"):
    st, raw = post(base, "/api/knowledge/documents", token=token,
                   body={"doc_type": doc_type, "title": title, "content": content})
    return st, jbody(raw)


def test_create_document_draft_v1(fresh):
    st, body = _create_doc(fresh, _tokens(fresh)["admin"])
    assert st == 200
    assert body["id"].startswith("KB-1-")
    assert body["status"] == "draft" and body["version"] == 1
    assert body["synthetic"] is True


def test_publish_then_search_hit(fresh):
    t = _tokens(fresh)["admin"]
    _, body = _create_doc(fresh, t)
    st, raw = post(fresh, f"/api/knowledge/documents/{body['id']}/publish", token=t)
    assert st == 200 and jbody(raw)["status"] == "published"
    st, raw = get(fresh, "/api/knowledge/search?q=" + urllib.parse.quote("发货"), token=t)
    assert st == 200
    results = jbody(raw)["results"]
    assert len(results) >= 1
    assert {"doc_id", "doc_title", "version", "seq", "text", "injection_flag",
            "score"} <= set(results[0].keys())


def test_new_version_old_content_zero_recall(fresh):
    t = _tokens(fresh)["admin"]
    _, doc = _create_doc(fresh, t, title="退货政策", doc_type="policy",
                         content="第一条 签收后 7 天内可退。")
    post(fresh, f"/api/knowledge/documents/{doc['id']}/publish", token=t)
    _, v2raw = http(fresh, f"/api/knowledge/documents/{doc['id']}", token=t,
                    body={"content": "第一条 签收后 15 天内可退。", "change_note": "延长"},
                    method="PUT")
    v2 = jbody(v2raw)
    assert v2.get("version") == 2 and v2.get("status") == "draft", v2
    post(fresh, f"/api/knowledge/documents/{doc['id']}/publish", token=t)
    st2, raw2 = get(fresh, "/api/knowledge/search?q=" + urllib.parse.quote("签收"), token=t)
    results = jbody(raw2)["results"]
    mine = [h for h in results if h["doc_id"] == doc["id"]]
    assert mine and all(h["version"] == 2 for h in mine)  # 旧版本内容零召回


def test_deprecate_zero_recall(fresh):
    t = _tokens(fresh)["admin"]
    _, doc = _create_doc(fresh, t, title="运费政策", doc_type="policy",
                         content="第一条 满 99 元包邮。")
    post(fresh, f"/api/knowledge/documents/{doc['id']}/publish", token=t)
    st, raw = post(fresh, f"/api/knowledge/documents/{doc['id']}/deprecate", token=t)
    assert st == 200 and jbody(raw)["status"] == "deprecated"
    st2, raw2 = get(fresh, "/api/knowledge/search?q=" + urllib.parse.quote("包邮"), token=t)
    ids = [h["doc_id"] for h in jbody(raw2)["results"]]
    assert doc["id"] not in ids  # 废止文档即刻零召回（种子内其他包邮文档不受影响）


def test_illegal_transition_422(fresh):
    t = _tokens(fresh)["admin"]
    _, doc = _create_doc(fresh, t)
    st, raw = post(fresh, f"/api/knowledge/documents/{doc['id']}/deprecate", token=t)
    assert st == 422
    assert jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_document_list_admin_only_sees_all_states(fresh):
    t = _tokens(fresh)["admin"]
    _, doc = _create_doc(fresh, t)  # draft
    st, raw = get(fresh, "/api/knowledge/documents", token=t)
    assert st == 200
    ids = [d["id"] for d in jbody(raw)["documents"]]
    assert doc["id"] in ids  # 管理可见≠检索可见


def test_rbac_manage_viewer_403_and_denied_audit(fresh):
    t = _tokens(fresh)["viewer"]
    n_before = len([r for r in audit_rows() if r["step"] == "denied"])
    st, body = _create_doc(fresh, t)
    assert st == 403
    assert body["error"]["code"] == "E_FORBIDDEN"
    n_after = len([r for r in audit_rows() if r["step"] == "denied"])
    assert n_after == n_before + 1  # denied 审计恰 1 行


def test_rbac_service_search_403(fresh):
    t = _svc_token(fresh)
    st, raw = get(fresh, "/api/knowledge/search?q=" + urllib.parse.quote("发货"), token=t)
    assert st == 403


def test_rbac_viewer_search_ok_agent_search_ok(fresh):
    base = fresh
    admin = _tokens(base)["admin"]
    _, doc = _create_doc(base, admin, title="退货咨询", content="Q: 怎么退货？\nA: 未拆封 7 天内。")
    post(base, f"/api/knowledge/documents/{doc['id']}/publish", token=admin)
    for user, pw in (("viewer_1", "Viewer-Demo-2026"), ("agent_1", "Agent-Demo-2026")):
        t = login(base, user, pw)
        st, raw = get(base, "/api/knowledge/search?q=" + urllib.parse.quote("退货"), token=t)
        assert st == 200 and len(jbody(raw)["results"]) >= 1, user


def test_validation_422_bad_bodies(fresh):
    t = _tokens(fresh)["admin"]
    for body in (
        {"doc_type": "faq", "title": "缺内容"},
        {"doc_type": "faq", "content": "缺标题"},
        {"doc_type": "news", "title": "t", "content": "类型非法"},
        {"title": "t", "content": "缺类型"},
    ):
        st, raw = post(fresh, "/api/knowledge/documents", token=t, body=body)
        assert st == 422, body
        assert jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_search_422_empty_and_overlong(fresh):
    t = _tokens(fresh)["admin"]
    st, raw = get(fresh, "/api/knowledge/search?q=", token=t)
    assert st == 422
    st, raw = get(fresh, "/api/knowledge/search?q=" + urllib.parse.quote("字" * 201), token=t)
    assert st == 422


def test_csv_import_mixed_rows_partial_success(fresh):
    t = _tokens(fresh)["admin"]
    csv_text = ('title,type,content\n'
                '"售后 FAQ","faq","Q: 退款多久？\nA: 3 个工作日。"\n'
                '坏行,faq,\n'
                ',policy,缺标题内容但 content 有的行')
    st, raw = post(fresh, "/api/knowledge/import-csv", token=t,
                   body={"doc_type": "faq", "content": csv_text})
    assert st == 200
    payload = jbody(raw)
    results = payload["results"]
    assert len(results) == 3
    ok_rows = [r for r in results if r["ok"]]
    bad_rows = [r for r in results if not r["ok"]]
    assert len(ok_rows) == 1 and ok_rows[0]["doc_id"].startswith("KB-1-")
    assert len(bad_rows) == 2 and all("error" in r for r in bad_rows)


def test_csv_import_all_dirty_422(fresh):
    t = _tokens(fresh)["admin"]
    st, raw = post(fresh, "/api/knowledge/import-csv", token=t,
                   body={"doc_type": "faq", "content": "title,type,content\n,faq,"})
    assert st == 422
    assert jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_cross_tenant_structural_invisible(fresh):
    base = fresh
    admin1 = login(base, "admin_1", "Admin-Demo-2026")
    admin2 = login(base, "admin_2", "Admin-Demo-2026")
    # 租户 2 建文档
    _, doc2 = _create_doc(base, admin2, title="租户2文档", content="Q: 租户2专属？\nA: 是。")
    post(base, f"/api/knowledge/documents/{doc2['id']}/publish", token=admin2)
    # 租户 1 检索与列表均不可见（per-tenant DB 结构性保证）
    st2, raw2 = get(base, "/api/knowledge/search?q=" + urllib.parse.quote("租户2专属"), token=admin1)
    assert all(not h["doc_id"].startswith("KB-2-")
               for h in jbody(raw2)["results"])  # KB-2 结构性不可见
    st2, raw2 = get(base, "/api/knowledge/documents", token=admin1)
    ids = [d["id"] for d in jbody(raw2)["documents"]]
    assert all(not d.startswith("KB-2-") for d in ids)


def test_seed_knowledge_published_counts(fresh):
    """种子知识状态（design §2）：35 published + 1 draft + 1 deprecated 每租户。"""
    t = _tokens(fresh)["admin"]
    st, raw = get(fresh, "/api/knowledge/documents", token=t)
    docs = jbody(raw)["documents"]
    statuses = {}
    for d in docs:
        statuses[d["status"]] = statuses.get(d["status"], 0) + 1
    assert statuses == {"published": 35, "draft": 1, "deprecated": 1}
