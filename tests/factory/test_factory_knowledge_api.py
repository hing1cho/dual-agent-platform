"""T07 A 知识 API+RBAC 测试（specs/a-m2-knowledge S7/design §4；TDD 先写先红）。

端点（/factory/api/knowledge/*）：POST documents（JSON 直存|base64 PDF 上传→解析）、
PUT documents/{id}（新版本）、POST publish（可选 published_processes）、
POST deprecate、GET search（S6 谓词下推检索）。
RBAC=A M1 矩阵（S7 控制口径）：manage=knowledge:manage（admin/knowledge_engineer；
approver ✗）、search=knowledge:search（admin/knowledge_engineer；approver ✗——
S7 括注与 A M1 签收矩阵冲突，按矩阵执行=D-T07-1 申报）；越权=403+denied 1 行。
时钟注入：CLOCK_SOURCE=fixed 端到端（效期双边界 API 级）。
知识操作零审计常规行（B-S5 先例=A M2 同口径，design §4）；404/422 零 denied。
"""
import base64
import os
import sqlite3
import sys

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, http, jbody, login, post, reset_state,
    start_server, stop_server,
)
from urllib.parse import quote  # noqa: E402  # 中文 q 参数须 URL 编码（http 客户端 ASCII 编码约束）

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

FACTORY_TENANT = "factory_demo"
SAMPLE_PDF = os.path.join(REPO_ROOT, "data", "factory", "parse_samples",
                          "kv_00.pdf")
FIXED_NOW_ENV = {"CLOCK_SOURCE": "fixed", "CLOCK_FIXED_TS": "2026-11-19T00:00:00"}

JSON_FIELDS = {"零件号": "TK-2026-2001", "名称": "测试法兰", "版本": "A",
               "工序路线": "下料→粗车→精车→检验", "材料": "45钢",
               "数量": "120件", "效期止": "2027-06-30"}
JSON_CONTENT = ("【下料】下料参数：锯床 G4025，留量 3mm\n"
                "【粗车】粗车参数：CA6140，单边 1.5mm\n"
                "【精车】精车参数：CK6150，公差 ±0.02mm\n"
                "【检验】检验要求：三坐标全检")


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _doc_count(db_path=None):
    path = db_path or os.path.join(REPO_ROOT, "data", "tenants",
                                   f"{FACTORY_TENANT}.db")
    conn = sqlite3.connect(path)
    try:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "knowledge_docs" not in tables:
            return 0
        return conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
    finally:
        conn.close()


def _b64_pdf(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _blank_pdf_bytes(tmp_path):
    """无文本层 PDF（扫描件形态代理）：纯图形零文本。"""
    path = tmp_path / "blank.pdf"
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    c.rect(50, 50, 200, 200)
    c.save()
    return _b64_pdf(str(path))


def _pdf_bytes_no_route(tmp_path):
    """有文本层但缺工序路线字段的 PDF（解析面部分成功形态）。"""
    path = tmp_path / "partial.pdf"
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    c.setFont("STSong-Light", 11)
    c.drawString(60, 700, "零件号：TK-2026-9009")
    c.drawString(60, 676, "名称：无路线卡")
    c.save()
    return _b64_pdf(str(path))


@pytest.fixture(scope="module")
def base():
    old = {k: os.environ.get(k) for k in FIXED_NOW_ENV}
    os.environ.update(FIXED_NOW_ENV)  # 固定时钟端到端（效期双边界 API 级）
    proc = start_server()
    yield BASE
    stop_server(proc)
    for k, v in old.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


@pytest.fixture()
def fresh(base):
    reset_state()
    return base


def _ke(fresh):
    return login(fresh, "knowledge_engineer_1", "KE-Demo-2026")


def _admin(fresh):
    return login(fresh, "admin_f1", "Admin-Demo-2026")


def _create_json(fresh, token, fields=None, content=None, title=None):
    body = {"title": title or "测试工艺卡（合成演示数据）",
            "content": content or JSON_CONTENT,
            "fields": dict(JSON_FIELDS if fields is None else fields)}
    return post(fresh, "/factory/api/knowledge/documents", token=token, body=body)


# ---------- 导入两形态（S7 ①JSON 直存 ②base64 上传→解析） ----------


def test_json_direct_create_draft(fresh):
    st, raw = _create_json(fresh, _ke(fresh))
    assert st == 200
    body = jbody(raw)
    assert body["status"] == "draft" and body["version"] == 1
    assert body["id"].startswith("KB-")
    assert body["synthetic"] is True
    assert _doc_count() == 3 + 1  # T08 种子预置 3 份+draft 1（0013 课二同步）
    # draft 检索不可见（S6：draft 永不入索引——base 机制）
    st2, raw2 = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=_ke(fresh))
    assert st2 == 200 and jbody(raw2)["results"] == []


def test_upload_form_parse_and_ingest(fresh):
    """S7 ②：base64 PDF 上传→S2 解析→字段入库（draft）。"""
    st, raw = post(fresh, "/factory/api/knowledge/documents", token=_ke(fresh),
                   body={"filename": "kv_00.pdf", "content_b64": _b64_pdf(SAMPLE_PDF)})
    assert st == 200, raw[:300]
    body = jbody(raw)
    assert body["status"] == "draft"
    assert body["missing_fields"] == []
    import json as _json
    import re as _re
    truth = _json.load(open(os.path.join(REPO_ROOT, "data", "factory",
                                         "parse_samples", "truth.json"),
                            encoding="utf-8"))["kv_00"]
    for k, v in truth.items():
        assert body["parsed_fields"][k] == _re.sub(r"\s+", "", v), k
    assert _doc_count() == 3 + 1  # T08 种子预置 3 份+draft 1（0013 课二同步）


def test_upload_scanned_pdf_422_field_report_not_ingested(fresh, tmp_path):
    """S7/S2：无文本层（扫描件形态）→ 422 E_VALIDATION+逐字段缺失报告，不入库。"""
    before = _doc_count()
    st, raw = post(fresh, "/factory/api/knowledge/documents", token=_ke(fresh),
                   body={"filename": "blank.pdf",
                         "content_b64": _blank_pdf_bytes(tmp_path)})
    assert st == 422
    body = jbody(raw)
    assert body["error"]["code"] == "E_VALIDATION"
    msg = body["error"]["message"]
    for k in ("零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"):
        assert k in msg, k  # 逐字段缺失报告（包络 message 承载）
    assert _doc_count() == before  # 不入库
    assert _denied_count() == 0  # 422 非安全事件零审计


def test_upload_no_route_422_not_ingested(fresh, tmp_path):
    """解析面部分成功但工序路线缺失 → 422（分块不可能），逐字段缺失报告，不入库。"""
    before = _doc_count()
    st, raw = post(fresh, "/factory/api/knowledge/documents", token=_ke(fresh),
                   body={"filename": "partial.pdf",
                         "content_b64": _pdf_bytes_no_route(tmp_path)})
    assert st == 422
    assert "工序路线" in jbody(raw)["error"]["message"]
    assert _doc_count() == before


def test_upload_bad_b64_422(fresh):
    st, raw = post(fresh, "/factory/api/knowledge/documents", token=_ke(fresh),
                   body={"filename": "x.pdf", "content_b64": "!!!not-b64!!!"})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_json_missing_route_422(fresh):
    fields = dict(JSON_FIELDS)
    fields.pop("工序路线")
    before = _doc_count()
    st, raw = _create_json(fresh, _ke(fresh), fields=fields)
    assert st == 422 and "工序路线" in jbody(raw)["error"]["message"]
    assert _doc_count() == before  # 不入库（种子基线不变）


# ---------- 版本链/发布带 published_processes/废止（S7） ----------


def _publish(fresh, token, doc_id, published_processes=None):
    body = {} if published_processes is None else {
        "published_processes": published_processes}
    return post(fresh, f"/factory/api/knowledge/documents/{doc_id}/publish",
                token=token, body=body)


def test_version_chain_publish_deprecate_flow(fresh):
    token = _ke(fresh)
    st, raw = _create_json(fresh, token)
    doc_id = jbody(raw)["id"]
    # 新版本（S7：base 机制语义——版本+1 回 draft）
    new_content = JSON_CONTENT + "\n【精车】变更：公差 ±0.01mm"
    st, raw = http(fresh, f"/factory/api/knowledge/documents/{doc_id}",
                   token=token, method="PUT",
                   body={"content": new_content, "fields": dict(JSON_FIELDS),
                         "change_note": "公差收紧（合成演示数据）"})
    assert st == 200 and jbody(raw)["status"] == "draft"
    assert jbody(raw)["version"] == 2
    # 发布带 published_processes（S7：可带，持久化于文档 metadata=ext 表）
    st, raw = _publish(fresh, token, doc_id, published_processes=["下料", "检验"])
    assert st == 200 and jbody(raw)["status"] == "published"
    st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=token)
    assert st == 200 and jbody(raw)["results"]
    assert all(r["process"] == "下料" for r in jbody(raw)["results"])
    st, raw = get(fresh, "/factory/api/knowledge/search?q=CK6150", token=token)
    assert jbody(raw)["results"] == []  # 精车段未发布零召回
    # 废止 → 即刻零召回（S7/S6）
    st, raw = post(fresh, f"/factory/api/knowledge/documents/{doc_id}/deprecate",
                   token=token)
    assert st == 200 and jbody(raw)["status"] == "deprecated"
    st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=token)
    assert jbody(raw)["results"] == []


def test_publish_default_all_processes(fresh):
    token = _ke(fresh)
    _, raw = _create_json(fresh, token)
    doc_id = jbody(raw)["id"]
    st, raw = _publish(fresh, token, doc_id)  # 缺省=全部工序（S6）
    assert st == 200
    for kw in ("锯床", "CA6140", "CK6150", "三坐标"):
        st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote(kw)}", token=token)
        assert jbody(raw)["results"], kw


def test_search_dual_boundary_clock_api(fresh):
    """S6 API 级：效期止 < now（固定钟）零召回；效期恢复（新版本未来效期）可见。"""
    token = _ke(fresh)
    past_fields = dict(JSON_FIELDS, 效期止="2026-01-01")
    _, raw = _create_json(fresh, token, fields=past_fields,
                          title="过期卡（合成演示数据）")
    doc_id = jbody(raw)["id"]
    _publish(fresh, token, doc_id)
    st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=token)
    assert jbody(raw)["results"] == []  # 效期外零召回（now=2026-11-19 固定钟）
    # 新版本效期恢复 → 可见（S5：metadata 随版本走）
    st, raw = http(fresh, f"/factory/api/knowledge/documents/{doc_id}",
                   token=token, method="PUT",
                   body={"content": JSON_CONTENT,
                         "fields": dict(JSON_FIELDS, 效期止="2027-12-31"),
                         "change_note": "效期恢复"})
    assert st == 200
    _publish(fresh, token, doc_id)
    st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=token)
    assert jbody(raw)["results"]
    assert all(r["version"] == 2 for r in jbody(raw)["results"])


# ---------- 错误映射（与 B 同构独立实现） ----------


def test_unknown_doc_404_existence_not_leaked(fresh):
    token = _ke(fresh)
    for path in (f"/factory/api/knowledge/documents/{'KB-9-999'}",
                 f"/factory/api/knowledge/documents/{'KB-9-999'}/publish",
                 f"/factory/api/knowledge/documents/{'KB-9-999'}/deprecate"):
        if path.endswith("documents/KB-9-999"):
            st, raw = http(fresh, path, token=token, method="PUT",
                           body={"content": JSON_CONTENT,
                                 "fields": dict(JSON_FIELDS)})
        else:
            st, raw = post(fresh, path, token=token)
        assert st == 404 and jbody(raw)["error"]["code"] == "E_CROSS_TENANT", path
    assert _denied_count() == 0  # 404 不写审计


def test_illegal_transition_422(fresh):
    token = _ke(fresh)
    _, raw = _create_json(fresh, token)
    doc_id = jbody(raw)["id"]
    _publish(fresh, token, doc_id)
    st, raw = _publish(fresh, token, doc_id)  # 重复发布
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    st, raw = post(fresh, f"/factory/api/knowledge/documents/{doc_id}/deprecate",
                   token=token)
    assert st == 200
    st, raw = _publish(fresh, token, doc_id)  # 废止后再发布
    assert st == 422


# ---------- RBAC=A M1 矩阵（端点级穷举，D-T07-1） ----------


def test_rbac_matrix_endpoint_exhaustive(fresh):
    """manage/search × 3 A 角色+匿名：矩阵放行/403/denied 1 行逐项断言。

    D-T07-1：S7 括注"knowledge:search=knowledge_engineer/approver/admin_f1"与
    A M1 签收矩阵（rbac.py/test_factory_rbac.py EXPECTED_A 逐字：approver 无
    knowledge:search）冲突——按 S7 控制口径"RBAC=A M1 矩阵"执行（approver
    search=403），矩阵改动零授权，申报交审计定性。
    """
    token = _ke(fresh)
    _, raw = _create_json(fresh, token)
    doc_id = jbody(raw)["id"]
    approver = login(fresh, "approver_1", "AP-Demo-2026")
    admin = _admin(fresh)
    # manage 端点矩阵：admin ✓ / ke ✓ / approver ✗ / 匿名 ✗
    assert _create_json(fresh, admin)[0] == 200
    st, raw = post(fresh, "/factory/api/knowledge/documents", token=approver,
                   body={"title": "t", "content": JSON_CONTENT,
                         "fields": dict(JSON_FIELDS)})
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    st, _ = post(fresh, "/factory/api/knowledge/documents",
                 body={"title": "t", "content": JSON_CONTENT,
                       "fields": dict(JSON_FIELDS)})
    assert st == 401
    # search 端点矩阵：admin ✓ / ke ✓ / approver ✗（D-T07-1）/ 匿名 ✗
    for tok in (admin, token):
        st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=tok)
        assert st == 200
    st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=approver)
    assert st == 403 and jbody(raw)["error"]["code"] == "E_FORBIDDEN"
    st, raw = get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}")
    assert st == 401
    # approver 对 manage 端点也 ✗（publish 越权组合，S7"approver×导入=403 等"）
    st, raw = _publish(fresh, approver, doc_id)
    assert st == 403
    # denied 计数：approver manage 1+search 1+publish 1+匿名 2 = 恰 5 行（403/401 各 1 行）
    assert _denied_count() == 5, _denied_count()


def test_knowledge_ops_no_regular_audit(fresh):
    """知识操作不写审计常规行（B-S5 先例=A M2 同口径，design §4）。"""
    token = _ke(fresh)
    before = len(audit_rows())
    _, raw = _create_json(fresh, token)
    doc_id = jbody(raw)["id"]
    _publish(fresh, token, doc_id)
    get(fresh, f"/factory/api/knowledge/search?q={quote('锯床')}", token=token)
    post(fresh, f"/factory/api/knowledge/documents/{doc_id}", token=token,
         body={"content": JSON_CONTENT, "fields": dict(JSON_FIELDS)})
    assert len(audit_rows()) == before  # 常规行零新增（denied/422 亦零）
