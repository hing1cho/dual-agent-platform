#!/usr/bin/env python3
"""一条命令验收——A 知识管道行业化（specs/a-m2-knowledge design §7，EXPECTED_CHECKS=9）。

执行规则沿用 accept_skeleton §9/scripts/_accept_lib：步骤 0 重建种子（A M2 起
factory_demo.db 含 knowledge 系表+3 份工艺卡种子）+清空 logs；自起自停（端口 8000
占用报错退出，SO_REUSEADDR 探针）；try/finally 必杀；连跑两次一致；逐项 PASS/FAIL。

检查项（design §7）：
1. 样本生成确定性：gen_factory_parse_samples 两次运行逐字节 diff=0+30×7 计数；
2. 解析达标：冻结样本集 210 字段 ≥90%（分版式各 n=70 ≥80%，带分母报告）；
3. 效期双边界：API 级固定钟——过期卡零召回/未来卡命中/效期恢复（新版本）重见；
4. 工序级发布态：published_processes 子集→未发布工序段零召回+已发布段命中；
   缺省发布=全部工序；
5. 废止零召回+版本回溯：deprecate 即刻零召回+knowledge_versions 历史行保留；
6. 导入校验/脏数据反题：invalid 行零入库+per-row 报告+stderr 告警+dup skipped
   +dry-run 零入库（CSV/Excel 同一校验函数）；
7. RBAC 越权矩阵：approver×manage/publish/search=403+denied 各 1 行；匿名=401；
   admin/knowledge_engineer search=200（D-T07-1：A M1 矩阵口径）；
8. 跨租户 absence：他租户检索零召回（谓词下推同语句）；
9. 时钟 grep：apps/factory 零 datetime.now（now 走 base/clock 注入）。

本脚本经 _accept_lib 出站（白名单承载）；pdfplumber 经 apps.factory.parse 间接
使用（check_deps 白名单内）；固定钟经 env CLOCK_SOURCE=fixed 端到端注入。
"""
import contextlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import (  # noqa: E402
    api,
    audit_rows,
    check,
    clear_logs,
    finish,
    login,
    reset_state,
    set_expected,
    start_server,
    stop_server,
)

BASE = "http://127.0.0.1:8000"
SAMPLES = os.path.join(REPO_ROOT, "data", "factory", "parse_samples")
FIELDS = ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]
FIXED_NOW = "2026-11-19"
JSON_FIELDS_FUTURE = {"零件号": "TK-2026-8001", "名称": "验收法兰", "版本": "A",
                      "工序路线": "下料→粗车→精车→检验", "材料": "45钢",
                      "数量": "120件", "效期止": "2027-06-30"}
CARD_CONTENT = ("【下料】下料参数：锯床 G4025，留量 3mm\n"
                "【粗车】粗车参数：CA6140，单边 1.5mm\n"
                "【精车】精车参数：CK6150，公差 ±0.02mm\n"
                "【检验】检验要求：三坐标全检")


def _ke():
    return login("knowledge_engineer_1", "KE-Demo-2026")


def _admin():
    return login("admin_f1", "Admin-Demo-2026")


def _approver():
    return login("approver_1", "AP-Demo-2026")


def _denied_delta(before):
    return len([r for r in audit_rows() if r["step"] == "denied"]) - before


def _search(token, q):
    from urllib.parse import quote
    return api(f"/factory/api/knowledge/search?q={quote(q)}", token=token)


def _quote(s):
    from urllib.parse import quote
    return quote(s)


def _make_card(token, fields, title):
    st, body = api("/factory/api/knowledge/documents", token=token,
                   payload={"title": title, "content": CARD_CONTENT,
                            "fields": fields}, method="POST")
    assert st == 200, (st, body)
    return body["id"]


def main():
    set_expected(9)
    clear_logs()
    reset_state()
    os.environ["CLOCK_SOURCE"] = "fixed"
    os.environ["CLOCK_FIXED_TS"] = "2026-11-19T00:00:00"
    proc = start_server()
    try:
        # 检查 1：样本生成确定性（两次 diff=0+计数 30×7）
        ok1 = _check_samples()
        check(1, "样本生成 diff=0+30×7 计数", ok1)

        # 检查 2：解析达标（210 分母 ≥90%+分版式各 70 ≥80%）
        ok2, detail2 = _check_parse_acceptance()
        check(2, f"解析达标 ≥90%（{detail2}）", ok2)

        ke = _ke()
        admin = _admin()
        approver = _approver()

        # 检查 3：效期双边界（API 级固定钟）
        ok3, detail3 = _check_valid_to_boundary(ke)
        check(3, f"效期双边界（{detail3}）", ok3)

        # 检查 4：工序级发布态（published_processes 子集/缺省全工序）
        ok4, detail4 = _check_published_processes(ke)
        check(4, f"工序级发布态（{detail4}）", ok4)

        # 检查 5：废止零召回+版本回溯
        ok5, detail5 = _check_deprecate_and_history(ke)
        check(5, f"废止零召回+版本回溯（{detail5}）", ok5)

        # 检查 6：导入校验/脏数据反题
        ok6, detail6 = _check_import_dirty_rows()
        check(6, f"导入校验/脏数据反题（{detail6}）", ok6)

        # 检查 7：RBAC 越权矩阵（A M1 矩阵口径）
        ok7, detail7 = _check_rbac(ke, admin, approver)
        check(7, f"RBAC 越权矩阵（{detail7}）", ok7)

        # 检查 8：跨租户 absence（谓词下推同语句）
        ok8 = _check_cross_tenant_absence()
        check(8, "跨租户 absence", ok8)

        # 检查 9：时钟 grep（apps/factory 零 datetime.now）
        ok9, detail9 = _check_clock_grep()
        check(9, f"时钟 grep（{detail9}）", ok9)
    finally:
        stop_server(proc)
        os.environ.pop("CLOCK_SOURCE", None)
        os.environ.pop("CLOCK_FIXED_TS", None)
    finish()


def _check_samples() -> bool:
    d1 = tempfile.mkdtemp(prefix="am2_s1_")
    d2 = tempfile.mkdtemp(prefix="am2_s2_")
    gen = os.path.join(REPO_ROOT, "scripts", "gen_factory_parse_samples.py")
    for out in (d1, d2):
        r = subprocess.run([sys.executable, gen, "--out", out], cwd=REPO_ROOT,
                           capture_output=True, text=True)
        if r.returncode != 0:
            return False
    import hashlib
    def digest(d):
        return {p: hashlib.sha256(open(os.path.join(d, p), "rb").read()).hexdigest()
                for p in sorted(os.listdir(d))}
    if digest(d1) != digest(d2):
        return False
    truth = json.load(open(os.path.join(d1, "truth.json"), encoding="utf-8"))
    manifest = json.load(open(os.path.join(d1, "manifest.json"),
                              encoding="utf-8"))
    return (len(truth) == 30
            and sum(len(v) for v in truth.values()) == 210
            and manifest["seed"] == 20261119 and manifest["synthetic"] is True)


def _check_parse_acceptance():
    from apps.factory.parse import parse_pdf
    truth = json.load(open(os.path.join(SAMPLES, "truth.json"),
                           encoding="utf-8"))
    per_layout = {"kv": [0, 0], "table": [0, 0], "drawing": [0, 0]}
    norm = lambda s: re.sub(r"\s+", "", s or "")
    for name in sorted(truth):
        out = parse_pdf(os.path.join(SAMPLES, f"{name}.pdf"))
        layout = name.split("_")[0]
        for k, v in truth[name].items():
            per_layout[layout][1] += 1
            if out["fields"].get(k) == norm(v):
                per_layout[layout][0] += 1
    total = sum(v[1] for v in per_layout.values())
    ok_n = sum(v[0] for v in per_layout.values())
    layout_ok = all(v[0] / v[1] >= 0.8 for v in per_layout.values())
    detail = (f"{ok_n}/{total}={ok_n / total:.1%}；"
              + "，".join(f"{k} {v[0]}/{v[1]}" for k, v in per_layout.items()))
    return (total == 210 and ok_n / total >= 0.9 and layout_ok), detail


def _check_valid_to_boundary(ke):
    from urllib.parse import quote
    # 未来效期卡 → 命中；过期卡 → 零召回；效期恢复（新版本）→ 重见
    doc_future = _make_card(ke, JSON_FIELDS_FUTURE, "验收效期卡（合成演示数据）")
    st, body = api(f"/factory/api/knowledge/documents/{doc_future}/publish",
                   token=ke, payload={}, method="POST")
    if st != 200:
        return False, "publish 失败"
    st, body = _search(ke, "锯床")
    hit_future = st == 200 and any(
        r["doc_id"] == doc_future for r in body.get("results", []))
    past_fields = dict(JSON_FIELDS_FUTURE, 零件号="TK-2026-8002",
                       效期止="2026-01-01")
    doc_past = _make_card(ke, past_fields, "验收过期卡（合成演示数据）")
    api(f"/factory/api/knowledge/documents/{doc_past}/publish", token=ke,
        payload={}, method="POST")
    st, body = _search(ke, "CK6150")
    results = body.get("results", []) if st == 200 else None
    # CK6150 出现在两张卡的精车段：过期卡发布后，其精车段应被效期谓词滤除——
    # 未来卡精车段应命中（同语句过滤的证据=两张卡同查一词，只有未来卡可见）
    expired_hidden = results is not None and all(
        r["doc_id"] != doc_past for r in results) and any(
        r["doc_id"] == doc_future for r in results)
    # 效期恢复：过期卡新版本改未来效期 → 重见
    st, body = api(f"/factory/api/knowledge/documents/{doc_past}",
                   token=ke, method="PUT",
                   payload={"content": CARD_CONTENT,
                            "fields": dict(past_fields, 效期止="2027-12-31"),
                            "change_note": "效期恢复（合成演示数据）"})
    if st != 200:
        return False, "PUT 失败"
    api(f"/factory/api/knowledge/documents/{doc_past}/publish", token=ke,
        payload={}, method="POST")
    st, body = _search(ke, "CK6150")
    restored = st == 200 and any(
        r["doc_id"] == doc_past and r["version"] == 2
        for r in body.get("results", []))
    detail = (f"未来卡命中={hit_future}，过期卡零召回={expired_hidden}，"
              f"效期恢复重见={restored}")
    return (hit_future and expired_hidden and restored), detail


def _check_published_processes(ke):
    fields = dict(JSON_FIELDS_FUTURE, 零件号="TK-2026-8003")
    doc = _make_card(ke, fields, "验收工序卡（合成演示数据）")
    st, body = api(f"/factory/api/knowledge/documents/{doc}/publish", token=ke,
                   payload={"published_processes": ["下料"]}, method="POST")
    if st != 200:
        return False, "publish 失败"
    st, body = _search(ke, "锯床")
    hit_published = st == 200 and any(
        r["doc_id"] == doc and r["process"] == "下料"
        for r in body.get("results", []))
    st, body = _search(ke, "CK6150")
    hidden = st == 200 and all(r["doc_id"] != doc
                               for r in body.get("results", []))
    detail = f"已发布段命中={hit_published}，未发布段零召回={hidden}"
    return (hit_published and hidden), detail


def _check_deprecate_and_history(ke):
    fields = dict(JSON_FIELDS_FUTURE, 零件号="TK-2026-8004")
    doc = _make_card(ke, fields, "验收废止卡（合成演示数据）")
    api(f"/factory/api/knowledge/documents/{doc}/publish", token=ke,
        payload={}, method="POST")
    # 查询词=chunk 正文词（FTS 只索引 chunk text，标题不进索引）；同正文词多卡
    # 并发命中，以 doc_id 判定本卡可见性
    st, body = _search(ke, "锯床")
    hit_before = st == 200 and any(r["doc_id"] == doc
                                   for r in body.get("results", []))
    st, body = api(f"/factory/api/knowledge/documents/{doc}/deprecate",
                   token=ke, payload={}, method="POST")
    if st != 200:
        return False, "deprecate 失败"
    st, body = _search(ke, "锯床")
    zero_after = st == 200 and all(r["doc_id"] != doc
                                   for r in body.get("results", []))
    db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                      "factory_demo.db"))
    try:
        rows = db.execute(
            "SELECT COUNT(*) FROM knowledge_versions WHERE doc_id=?",
            (doc,)).fetchone()[0]
    finally:
        db.close()
    history = rows >= 1
    detail = f"废止前命中={hit_before}，废止零召回={zero_after}，历史版本行={rows}"
    return (hit_before and zero_after and history), detail


def _check_import_dirty_rows():
    from apps.factory.importers import import_rows
    tmp = tempfile.mkdtemp(prefix="am2_imp_")
    conn = sqlite3.connect(os.path.join(tmp, "factory.db"))
    from apps.factory.search import ensure_factory_schema
    from base.knowledge.store import ensure_schema
    ensure_schema(conn)
    ensure_factory_schema(conn)
    valid = {"零件号": "TK-2026-8101", "名称": "导入验收", "版本": "A",
             "工序路线": "下料→检验", "材料": "45钢", "数量": "10件",
             "效期止": "2027-06-30"}
    rows = [dict(valid), dict(valid, 零件号=""), dict(valid, 效期止="bad-date")]
    err_cap = io.StringIO()
    try:
        with contextlib.redirect_stderr(err_cap):
            rep = import_rows(conn, "factory_demo", rows,
                              report_dir=os.path.join(tmp, "reports"))
        n_docs = conn.execute(
            "SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        dirty_zero = (rep["ok"] == 1 and rep["invalid"] == 2
                      and n_docs == 1
                      and [r["row"] for r in rep["rows"] if not r["ok"]] == [2, 3])
        warn = "失败" in err_cap.getvalue()
        # dup：同行重导 → skipped；dry-run：零入库
        rep2 = import_rows(conn, "factory_demo", [dict(valid)],
                           report_dir=os.path.join(tmp, "reports"))
        rep3 = import_rows(conn, "factory_demo_2", [dict(valid)], dry_run=True,
                           report_dir=os.path.join(tmp, "reports"))
        n_docs2 = conn.execute(
            "SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        dup_skipped = rep2["skipped"] == 1 and n_docs2 == 1
        dry_zero = rep3["dry_run"] is True
        detail = (f"脏行零入库+报告行号={dirty_zero}，stderr 告警={warn}，"
                  f"dup skipped={dup_skipped}，dry-run 零入库={dry_zero}")
        return (dirty_zero and warn and dup_skipped and dry_zero), detail
    finally:
        conn.close()


def _check_rbac(ke, admin, approver):
    before = len([r for r in audit_rows() if r["step"] == "denied"])
    st, body = api("/factory/api/knowledge/documents", token=approver,
                   payload={"title": "t", "content": CARD_CONTENT,
                            "fields": JSON_FIELDS_FUTURE}, method="POST")
    m403 = st == 403 and body["error"]["code"] == "E_FORBIDDEN"
    st, body = _search(approver, "锯床")
    s403 = st == 403 and body["error"]["code"] == "E_FORBIDDEN"
    st, body = api("/factory/api/knowledge/documents",
                   payload={"title": "t", "content": CARD_CONTENT,
                            "fields": JSON_FIELDS_FUTURE}, method="POST")
    anon401 = st == 401 and body["error"]["code"] == "E_AUTH"
    granted = all(_search(tok, "锯床")[0] == 200 for tok in (admin, ke))
    delta = _denied_delta(before)
    detail = (f"approver manage 403={m403}，search 403={s403}，"
              f"匿名 401={anon401}，granted 200={granted}，denied+{delta}")
    return (m403 and s403 and anon401 and granted and delta == 3), detail


def _check_cross_tenant_absence() -> bool:
    tmp = tempfile.mkdtemp(prefix="am2_xt_")
    conn = sqlite3.connect(os.path.join(tmp, "factory.db"))
    from apps.factory.search import ensure_factory_schema, search_factory
    from base.knowledge.store import ensure_schema, publish
    ensure_schema(conn)
    ensure_factory_schema(conn)
    try:
        fields = dict(JSON_FIELDS_FUTURE)
        content = CARD_CONTENT
        chunks = None
        from apps.factory.chunking import chunk_process_card
        chunks = chunk_process_card({"title": "t", "content": content,
                                     "fields": fields})
        doc = None
        from base.knowledge.store import create_document
        doc = create_document(conn, "factory_demo", "process_card",
                              "跨租户验收卡（合成演示数据）", content, chunks)
        publish(conn, doc["id"])
        hit = search_factory(conn, "锯床", "factory_demo", FIXED_NOW)
        miss = search_factory(conn, "锯床", "factory_demo_2", FIXED_NOW)
        return bool(hit) and miss == []
    finally:
        conn.close()


def _check_clock_grep():
    hits = []
    for root, dirs, files in os.walk(os.path.join(REPO_ROOT, "apps", "factory")):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            if f.endswith(".py"):
                p = os.path.join(root, f)
                for i, line in enumerate(open(p, encoding="utf-8"), 1):
                    if "datetime.now" in line:
                        hits.append(f"{p}:{i}")
    return (not hits), f"apps/factory datetime.now 命中={len(hits)}"


if __name__ == "__main__":
    main()
