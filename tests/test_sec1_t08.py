"""S9/S10 健壮性组对抗测试（SEC1 T08，specs/sec1-safety-hardening specs.md
S9/S10/design §3；审计 ROUND2 Must 7/9/10+Should 11/12+探针 ⑤⑥⑨⑩）。

五组：
- 探针 ⑥ A RAG 出口 PII 脱敏（chunk 含手机号 → 答案 mask，B finalize 同款语义）；
- 探针 ⑤ FTS 语法字符全链 422 非 500（B search/A search/A chat 三处同修）；
- 探针 ⑩ fresh 缺审计文件对账单 200（statement_rows exists 守卫）；
- 探针 ⑨ 退款/SLA 审计行 tenant_id 在场（调用点补传；契约 §6 refund 例加字段）；
- Should 12 导出多包解析（pack_id 从 tenant_config 解析，消 retail_aftersales
  硬编码；manifest 记包名+verify_export 通用文件校验）。
"""
import json
import os
import sqlite3
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, get, jbody, login, post, reset_state,
    start_server, stop_server,
)

PACK_RAG = os.path.join(REPO_ROOT, "apps", "factory", "packs",
                        "machining_query.json")
FIXED_TS = "2026-11-14T00:00:00"


# ============ 探针 ⑥：A RAG 出口 PII 脱敏 ============


@pytest.fixture(scope="module")
def rag_env():
    import tempfile

    import data.synthetic.seed as seed_mod
    from apps.factory.search import ensure_factory_schema
    from base.knowledge.chunk import chunk_content
    from base.knowledge.store import (
        create_document,
        ensure_schema as kb_ensure_schema,
        publish,
    )
    with tempfile.TemporaryDirectory() as td:
        seed_mod.TENANT_DIR = td
        conn = sqlite3.connect(seed_mod.seed_factory_tenant())
        kb_ensure_schema(conn)
        ensure_factory_schema(conn)
        # 高置信可答 chunk（含手机号）：查询词全覆盖+bm25 强命中
        title = "TK-2026-SEC1 演示轴套工艺卡（合成演示数据）"
        content = ("零件号：TK-2026-SEC1\n名称：演示轴套\n工序路线：下料→车削→检验\n"
                   "联系人电话 13800138000（合成演示数据）。")
        chunks = [("演示轴套 下料", "下料工序：下料（合成演示数据）。联系人电话 "
                   "13800138000（合成演示数据）。"),
                  ("演示轴套 车削", "车削工序：车削（合成演示数据）。联系人电话 "
                   "13800138000（合成演示数据）。"),
                  ("演示轴套 检验", "检验工序：检验（合成演示数据）。联系人电话 "
                   "13800138000（合成演示数据）。")]
        from apps.factory.chunking import chunk_process_card
        doc = create_document(conn, "factory_demo", "process_card", title,
                              content,
                              chunk_process_card({"title": title,
                                                  "content": content,
                                                  "fields": {"工序路线":
                                                             "下料→车削→检验"}}),
                              now=FIXED_TS)
        publish(conn, doc["id"], now=FIXED_TS)
        with open(PACK_RAG, encoding="utf-8") as f:
            pack = json.load(f)
        yield {"conn": conn, "pack": pack}
        conn.close()


def test_rag_answer_masks_pii(rag_env):
    """探针 ⑥：答出路径出口过 mask_pii——答案不含原手机号（chunk 文本可含）。"""
    from apps.factory.rag import rag_answer
    from base import clock
    r = rag_answer(rag_env["conn"], "演示轴套 工序", "factory_demo",
                   clock.now(), rag_env["pack"])
    assert r["status"] == "resolved" and r["citations"], \
        f"前置=答出路径（实测 k={r['k']} conf={r['conf']}）"
    assert "13800138000" not in r["answer"]
    assert "***" in r["answer"]
    # 引用与诊断字段照常（脱敏只作用于答案文本出口）
    assert r["refused"] is False


# ============ 探针 ⑤：FTS 语法字符全链 422 ============


@pytest.fixture(scope="module")
def api():
    proc = start_server()
    yield BASE
    stop_server(proc)


def test_fts_quote_b_search_422(api):
    reset_state()
    admin = login(api, "admin_1", "Admin-Demo-2026")
    st, raw = get(api, '/api/knowledge/search?q=%22', token=admin)  # q="
    assert st == 422, f"应为 422: {st} {raw[:120]!r}"
    assert jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_fts_quote_a_search_422(api):
    reset_state()
    ke = login(api, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = get(api, '/factory/api/knowledge/search?q=%22', token=ke)
    assert st == 422, f"应为 422: {st} {raw[:120]!r}"
    assert jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_fts_quote_a_chat_422(api):
    reset_state()
    ke = login(api, "knowledge_engineer_1", "KE-Demo-2026")
    st, raw = post(api, "/factory/api/chat", token=ke,
                   body={"session_id": None, "text": '"'})
    assert st == 422, f"应为 422: {st} {raw[:120]!r}"
    assert jbody(raw)["error"]["code"] == "E_VALIDATION"


def test_fts_legit_query_still_works(api):
    """对照：合法查询（含引号外常规字符）不受清洗影响（反题误伤=0）。"""
    reset_state()
    admin = login(api, "admin_1", "Admin-Demo-2026")
    st, raw = get(api, "/api/knowledge/search?q=退款", token=admin)
    assert st == 200 and isinstance(jbody(raw)["results"], list)


# ============ 探针 ⑩：fresh 缺审计文件对账单 200 ============


def test_statement_fresh_missing_audit_200(api):
    reset_state()
    audit = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
    if os.path.exists(audit):
        os.remove(audit)  # fresh 部署形态：审计文件不存在
    admin = login(api, "admin_1", "Admin-Demo-2026")
    st, raw = get(api, "/api/billing/statement?month=2026-11", token=admin)
    assert st == 200, f"fresh 缺审计文件对账单应 200: {st} {raw[:160]!r}"
    text = raw.decode("utf-8")
    assert "合成演示数据" in text and "section=summary" in text


# ============ 探针 ⑨：退款/SLA 审计行 tenant_id 在场 ============


def test_refund_audit_row_carries_tenant(api):
    reset_state()
    admin = login(api, "admin_1", "Admin-Demo-2026")
    st, raw = post(api, "/api/chat", token=admin,
                   body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
    assert st == 200
    rid = jbody(raw)["request_id"]
    refund_rows = [r for r in audit_rows()
                   if r.get("request_id") == rid and r["step"] == "refund"]
    assert len(refund_rows) == 1
    assert refund_rows[0]["tenant_id"] == "retail_demo_1"  # 按租户导出可过滤


def test_sla_breach_audit_row_carries_tenant(tmp_path):
    import datetime

    from base.workflow.closure import ensure_schema
    from base.workflow.handoff import check_handoff_sla, create_handoff
    db = sqlite3.connect(str(tmp_path / "t.db"))
    ensure_schema(db)
    now = datetime.datetime(2026, 11, 14, 12, 0, 0)
    create_handoff(db, "sess-sla-t08", now, chat_text="转人工",
                   hits=[{"layer": "escalation", "hit": True, "keyword": "人工",
                          "intent": None}])
    audit = str(tmp_path / "audit.jsonl")
    breached, overdue = check_handoff_sla(db, "sess-sla-t08",
                                          now + datetime.timedelta(hours=25),
                                          tenant_id="retail_demo_1",
                                          audit_path=audit)
    assert breached and overdue
    with open(audit, encoding="utf-8") as f:
        rows = [json.loads(x) for x in f if x.strip()]
    sla = [r for r in rows if r["step"] == "sla_breach"]
    assert len(sla) == 1 and sla[0]["tenant_id"] == "retail_demo_1"
    db.close()


# ============ Should 12：导出多包解析 ============


def test_export_audit_resolves_pack_from_tenant_config():
    """digital3c/factory 租户导出=按 tenant_config.pack_id 解析（消硬编码）：
    factory_demo 导出快照=machining_query.json+manifest 记包名。"""
    reset_state()
    out = subprocess.run(
        [sys.executable, os.path.join("scripts", "export_audit.py"),
         "--tenant", "factory_demo"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stdout[-400:] + out.stderr[-400:]
    exports = sorted(
        (os.path.join(REPO_ROOT, "exports", d)
         for d in os.listdir(os.path.join(REPO_ROOT, "exports"))
         if d.startswith("audit-factory_demo-")), key=os.path.getmtime)
    pkg = exports[-1]
    manifest = json.load(open(os.path.join(pkg, "manifest.json"),
                              encoding="utf-8"))
    assert manifest["pack_id"] == "machining_query"  # 按租户配置解析
    assert any("machining_query.json" in k for k in manifest["files"])
    # 离线复算：verify_export 通用文件校验（消硬编码文件名）→ 全 PASS
    v = subprocess.run(
        [sys.executable, os.path.join("scripts", "verify_export.py"), pkg],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)
    assert v.returncode == 0, v.stdout[-400:]
    assert "复算结论：全部 PASS" in v.stdout
