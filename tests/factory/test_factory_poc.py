"""POC 工作台测试（A M5 T03，specs/a-m5-privatization-poc specs.md S3/design §3；
TDD 先写先红）。

端点（/factory/api/poc/*）：POST install-template（machining|maintenance 一键装载=
pack 注册确认+seed 对应 section 装载，幂等复用）、GET checklist（开箱四判据机器
判据逐项）、RBAC=knowledge:manage（admin/knowledge_engineer ✓；approver/agent/
viewer ✗=403+denied 1 行；B 租户=404 E_CROSS_TENANT 逐字节）。

审计=poc_installed 第 13 例形状（变更单②）：每成功安装恰 1 行，detail 恰两键
{template,tenant_id}，session_id=null，不写 trace；错模板名 422 零审计行。

checklist ④ 形态=D-T03-1 偏差登记（specs S3"草稿创建冒烟"vs design §3 只读形态，
AskUserQuestion 未获回复→按 design §3 明文倾向"CPQ 草稿接口可达（权限/表存在
校验）非真实创建，避免污染"执行；零写库、一行可回滚、交审计定性——0013 课：
超时≠批准，不追认为默认）。
"""
import json
import os
import re
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state,
    start_server, stop_server,
)

FACTORY_TENANT = "factory_demo"
TENANT_DB = os.path.join(REPO_ROOT, "data", "tenants", f"{FACTORY_TENANT}.db")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
KE = ("knowledge_engineer_1", "KE-Demo-2026")
APPROVER = ("approver_1", "AP-Demo-2026")


@pytest.fixture(scope="module")
def server():
    proc = start_server()
    yield proc
    stop_server(proc)


@pytest.fixture()
def clean():
    reset_state()
    yield


def _flogin(username, password):
    st, raw = post(BASE, "/factory/api/auth/login",
                   body={"username": username, "password": password})
    assert st == 200, f"登录失败: {st} {raw[:200]!r}"
    return jbody(raw)["token"]


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _poc_rows():
    return [r for r in audit_rows() if r["step"] == "poc_installed"]


def _trace_poc_rows():
    rows = []
    if os.path.exists(TRACE_PATH):
        with open(TRACE_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and "poc_installed" in line:
                    rows.append(json.loads(line))
    return rows


def _count(sql, *params):
    conn = sqlite3.connect(TENANT_DB)
    try:
        return conn.execute(sql, params).fetchone()[0]
    finally:
        conn.close()


def _counts():
    return {"parts": _count("SELECT COUNT(*) FROM factory_parts"),
            "workorders": _count("SELECT COUNT(*) FROM factory_workorders"),
            "quotes": _count("SELECT COUNT(*) FROM factory_quotes")}


# ---------- 安装：两模板 + 幂等 ----------


def test_install_both_templates_idempotent(server, clean):
    token = _flogin(*KE)
    before = _counts()
    for template in ("machining", "maintenance"):
        st, raw = post(BASE, "/factory/api/poc/install-template", token=token,
                       body={"template": template})
        assert st == 200, raw[:300]
        body = jbody(raw)
        assert body["installed"] is True
        assert body["checklist_url"] == "/factory/api/poc/checklist"
        assert body["template"] == template
    after = _counts()
    assert after == before  # 种子态全在场 → 幂等复用零新建
    assert len(_poc_rows()) == 2  # 每成功安装恰 1 行


def test_install_maintenance_restores_missing_section(server, clean):
    """工单段清空后安装=maintenance 真实装载路径（复用 seed section）→ 15 行复原；
    重复安装幂等不翻倍（load_workorder_corpus INSERT OR IGNORE）。"""
    token = _flogin(*KE)
    conn = sqlite3.connect(TENANT_DB)
    try:
        conn.execute("DELETE FROM factory_workorders WHERE tenant_id=?",
                     (FACTORY_TENANT,))
        conn.commit()
    finally:
        conn.close()
    st, raw = post(BASE, "/factory/api/poc/install-template", token=token,
                   body={"template": "maintenance"})
    assert st == 200 and jbody(raw)["installed"] is True
    assert jbody(raw)["data_reused"] is False  # 真实装载（非复用）
    assert _count("SELECT COUNT(*) FROM factory_workorders WHERE tenant_id=?",
                  FACTORY_TENANT) == 15
    st, raw = post(BASE, "/factory/api/poc/install-template", token=token,
                   body={"template": "maintenance"})
    assert st == 200 and jbody(raw)["data_reused"] is True  # 二装=幂等复用
    assert _count("SELECT COUNT(*) FROM factory_workorders WHERE tenant_id=?",
                  FACTORY_TENANT) == 15  # 不重复建数据
    assert len(_poc_rows()) == 2


def test_install_bad_template_422(server, clean):
    token = _flogin(*KE)
    before_denied = _denied_count()
    st, raw = post(BASE, "/factory/api/poc/install-template", token=token,
                   body={"template": "bogus"})
    assert st == 422
    body = jbody(raw)
    assert body["error"]["code"] == "E_VALIDATION"
    assert body["error"]["request_id"].startswith("req-")
    assert _denied_count() == before_denied  # 422 非安全事件零 denied
    assert len(_poc_rows()) == 0  # 失败安装零审计行


def test_install_no_body_422(server, clean):
    token = _flogin(*KE)
    st, raw = post(BASE, "/factory/api/poc/install-template", token=token,
                   body={"other": 1})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"


# ---------- checklist：四判据全绿 ----------


def test_checklist_all_green_after_install(server, clean):
    token = _flogin(*KE)
    st, _ = post(BASE, "/factory/api/poc/install-template", token=token,
                 body={"template": "machining"})
    assert st == 200
    st, raw = get(BASE, "/factory/api/poc/checklist", token=token)
    assert st == 200
    body = jbody(raw)
    assert body["tenant_id"] == FACTORY_TENANT
    assert body["all_green"] is True
    criteria = {c["name"]: c for c in body["criteria"]}
    assert set(criteria) == {"login", "widget", "knowledge_search", "cpq"}
    assert all(c["ok"] is True for c in body["criteria"])
    # ① 登录=admin 凭据可认证（本租户 admin 行）
    assert criteria["login"]["detail"]["username"] == "admin_f1"
    # ② widget 可达=200+合成标注
    assert criteria["widget"]["detail"]["status"] == 200
    assert criteria["widget"]["detail"]["synthetic_label"] is True
    # ③ 知识问答可跑=search 冒烟命中 ≥1
    assert criteria["knowledge_search"]["detail"]["hits"] >= 1
    # ④ CPQ 只读形态（D-T03-1）：表在场+费率卡 published+approver 权限校验
    assert criteria["cpq"]["detail"]["form"] == "read_only_reachability"
    assert criteria["cpq"]["detail"]["tables"] is True
    assert criteria["cpq"]["detail"]["rate_card_published"] is True
    assert criteria["cpq"]["detail"]["approver_can_approve"] is True


# ---------- RBAC/域守卫 ----------


def test_rbac_403_and_cross_tenant_404(server, clean):
    ke = _flogin(*KE)
    ap = _flogin(*APPROVER)
    badmin = login(BASE, "admin_1", "Admin-Demo-2026")
    before_denied = _denied_count()
    st, _ = get(BASE, "/factory/api/poc/checklist", token=ap)
    assert st == 403
    st2, _ = get(BASE, "/factory/api/poc/checklist", token=badmin)
    assert st2 == 404
    denied_delta = _denied_count() - before_denied
    assert denied_delta == 2  # 403+404 各 1 行 denied
    # 跨租户 404 逐字节：B 租户 poc checklist 404 与另一 A 端点 B 租户 404
    # 同形状（域守卫同包络，norm request_id 后全等）
    st_b, raw_b = get(BASE, "/factory/api/poc/checklist", token=badmin)
    st_b2, raw_b2 = get(BASE, "/factory/api/knowledge/search?q=%E6%B3%95",
                        token=badmin)  # q=法 URL 编码（http 客户端 ASCII 约束）
    assert st_b2 == 404 and st_b == 404
    norm = lambda b: re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', b)
    assert norm(raw_b) == norm(raw_b2)


def test_poc_installed_audit_shape(server, clean):
    """poc_installed 第 13 例形状：detail 恰两键{template,tenant_id}+session_id
    null+不写 trace（变更单②）。"""
    token = _flogin(*KE)
    st, _ = post(BASE, "/factory/api/poc/install-template", token=token,
                 body={"template": "machining"})
    assert st == 200
    rows = _poc_rows()
    assert len(rows) == 1
    row = rows[0]
    assert set(row["detail"]) == {"template", "tenant_id"}
    assert row["detail"]["template"] == "machining"
    assert row["detail"]["tenant_id"] == FACTORY_TENANT
    assert row["session_id"] is None
    assert row["request_id"].startswith("req-")
    assert row["tenant_id"] == FACTORY_TENANT
    assert _trace_poc_rows() == []  # 旁路操作行不写 trace


def test_poc_view_renders(server, clean):
    """T04 view 页（验证步骤+pytest 承载标注校验=A M1 widget D-T01-2 先例）：
    200+页首合成标注+模板列表+checklist 四行渲染；只读零审计行。"""
    token = _flogin(*KE)
    st, _ = post(BASE, "/factory/api/poc/install-template", token=token,
                 body={"template": "machining"})
    assert st == 200
    before_denied = _denied_count()
    st, raw = get(BASE, "/factory/api/poc/view", token=token)
    assert st == 200
    html = raw.decode("utf-8")
    assert "合成演示数据" in html.splitlines()[3]  # 页首标注（铁律 1）
    assert "非模型判定" in html  # 界面全覆盖两短语
    assert "machining" in html and "maintenance" in html  # 模板列表
    assert "all_green" in html and "全绿" in html  # checklist 结果渲染
    for name in ("①登录", "②widget", "③知识问答", "④CPQ"):
        assert name in html
    assert _denied_count() == before_denied  # 只读零 denied
    assert len(_poc_rows()) == 1  # 安装 1 行，view 零新增审计行
