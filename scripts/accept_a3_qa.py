#!/usr/bin/env python3
"""A 问答评测验收脚本（A M3 T08，specs/a-m3-qa-eval design §6/CHANGE-PLAN-A3-EVAL-v1
飞轮机器判据；EXPECTED_CHECKS=8；_accept_lib 复用 REF1 先例）。

合成演示数据 · 规则替身（非模型判定）· 仅标准库（出站样板经 _accept_lib 白名单）。

检查①–⑧（design §6 逐字）：
① A-EVAL60 生成 diff=0（生成器两跑逐字节+入库冻结集一致）
② runner 60/60×2 两次一致（rc=0×2+指标报告逐行一致）
③ 三指标达标断言（引用正确率 ≥95%/拒答率 ≥90%+误拒率反向在场，#19 provisional）
④ 反向红（临时削弱 CONF_FLOOR→误拒率红→还原+hash 复位核验；加强桩=1.01 高于
   可达上限——D-T05 反向红两拍教训：单点削弱被冗余路径救援）
⑤ 飞轮端到端（种子应拒答题→拒答+工单 open→补录工艺卡导入发布→retest→同题复测
   绿+工单 resolved——路线图 A-S3 出口判据候选升机器判据，变更单第 4 条）
⑥ 公开集（checksum 校验+派生 diff=0+--external 20/20）
⑦ 黄金集挂起（GA60 缺文件→missing 输出；空标注→suspended——不假绿不假红）
⑧ RBAC（replenish 越权矩阵 403+denied 1 行/请求）+judge_lite 零 diff grep
   （对 am2-signoff）
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import (  # noqa: E402
    REPO_ROOT as LIB_ROOT,
    api,
    audit_rows,
    check,
    finish,
    login,
    set_expected,
    start_server,
    stop_server,
)

RAG_PATH = os.path.join(REPO_ROOT, "apps", "factory", "rag.py")
QA_DIR = os.path.join(REPO_ROOT, "data", "factory", "qa_eval")
EXT_DIR = os.path.join(REPO_ROOT, "data", "factory", "external")
DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
JUDGE_LITE_SHA256 = "2610dac0500464e27d01733638bc1e2e7e57f76f7e0f10e43b6f9f929c0cf5c8"
METRIC_RE = re.compile(r"(引用正确率|拒答率|误拒率（反向指标，成对展示）)"
                       r"：(.+?)（n=(\d+)，")


def run_py(args, env=None):
    """子进程跑命令（cwd=仓库根）→ (rc, stdout)。"""
    import copy
    e = copy.deepcopy(os.environ)
    if env:
        e.update(env)
    r = subprocess.run(args, cwd=REPO_ROOT, capture_output=True, text=True, env=e)
    return r.returncode, r.stdout + r.stderr


def _digest_dir(d):
    return {p: hashlib.sha256(open(os.path.join(d, p), "rb").read()).hexdigest()
            for p in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d, p))}


def _metrics_from_output(out):
    """从 runner 输出抽取三指标 [(名称, 值串, n)]。"""
    return METRIC_RE.findall(out)


def main():
    set_expected(8)

    # ---------- ① A-EVAL60 生成 diff=0 ----------
    ok1 = True
    with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
        run_py([sys.executable, "scripts/gen_factory_qa_eval.py", "--out", td1])
        run_py([sys.executable, "scripts/gen_factory_qa_eval.py", "--out", td2])
        d1, d2 = _digest_dir(td1), _digest_dir(td2)
        if d1 == {} or d1 != d2:
            ok1 = False
        d3 = _digest_dir(QA_DIR)
        for name in d1:
            if d3.get(name) != d1[name]:
                ok1 = False
    check(1, "A-EVAL60 生成 diff=0（两跑逐字节+入库冻结集一致）", ok1)

    # ---------- ② runner 60/60×2 两次一致 + ③ 三指标 ----------
    rc1, out1 = run_py([sys.executable, "scripts/run_eval_factory.py"])
    rc2, out2 = run_py([sys.executable, "scripts/run_eval_factory.py"])
    m1, m2 = _metrics_from_output(out1), _metrics_from_output(out2)
    ok2 = rc1 == 0 and rc2 == 0 and m1 and m1 == m2
    check(2, "runner 60/60×2 两次一致（rc=0×2+指标报告逐行一致）", ok2)
    ok3 = False
    if m1 and len(m1) == 3:
        acc = float(m1[0][1].rstrip("%")) / 100
        ref = float(m1[1][1].rstrip("%")) / 100
        falseshow = m1[2][1] if m1[2][0].startswith("误拒率") else ""
        ok3 = (acc >= 0.95 and ref >= 0.90
               and any(x[0].startswith("误拒率") for x in m1)
               and falseshow is not None)
    check(3, "三指标达标（引用正确率 ≥95%/拒答率 ≥90%+误拒率反向在场，#19 provisional）",
          ok3, extra=(f"引用正确率={m1[0][1]} n={m1[0][2]} 拒答率={m1[1][1]} "
                      f"n={m1[1][2]} 误拒率={m1[2][1]} n={m1[2][2]}" if m1 else ""))

    # ---------- ④ 反向红（削弱 CONF_FLOOR→误拒率红→还原+hash 复位核验） ----------
    ok4 = False
    backup = open(RAG_PATH, "rb").read()
    backup_sha = hashlib.sha256(backup).hexdigest()
    src = backup.decode("utf-8")
    if "CONF_FLOOR = 0.55" in src:
        weakened = src.replace("CONF_FLOOR = 0.55", "CONF_FLOOR = 1.01")
        open(RAG_PATH, "w", encoding="utf-8").write(weakened)
        try:
            rcr, outr = run_py([sys.executable, "scripts/run_eval_factory.py"])
            red = rcr != 0 and "误拒率" in outr
        finally:
            open(RAG_PATH, "wb").write(backup)  # 还原
        restore_sha = hashlib.sha256(open(RAG_PATH, "rb").read()).hexdigest()
        ok4 = red and restore_sha == backup_sha
    check(4, "反向红（削弱 CONF_FLOOR→误拒率红→还原+hash 复位核验）", ok4)

    # ---------- ⑤ 飞轮端到端 + ⑧ RBAC（共用一次服务会话） ----------
    import sqlite3
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    from scripts.gen_factory_qa_eval import import_truth_corpus
    conn = sqlite3.connect(DB_PATH)
    try:
        import_truth_corpus(conn, "factory_demo")
    finally:
        conn.close()
    cases = json.load(open(os.path.join(QA_DIR, "cases.json"),
                           encoding="utf-8"))["cases"]
    refused_case = [c for c in cases
                    if c["expected_status"] == "unresolved"][0]
    proc = start_server()
    try:
        admin = login("admin_f1", "Admin-Demo-2026")
        # ⑤-1 拒答→工单 open
        st, body = api("/factory/api/chat",
                       {"session_id": None, "text": refused_case["query_text"]},
                       method="POST", token=admin)
        fly = st == 200 and body.get("refused") is True and body.get("ticket_id")
        tid = body.get("ticket_id")
        db = sqlite3.connect(DB_PATH)
        try:
            row = db.execute("SELECT status, query_text FROM"
                             " factory_replenish_tickets WHERE id=?",
                             (tid,)).fetchone() if tid else None
        finally:
            db.close()
        fly = fly and row and row[0] == "open" and row[1] == refused_case["query_text"]
        # ⑤-2 补录工艺卡导入（JSON 直存）→发布
        fields = {"零件号": "TK-2026-9999", "名称": "超声波清洗头", "版本": "A",
                  "工序路线": "超声波清洗→检验", "材料": "45钢", "数量": "10件",
                  "效期止": "2027-12-31"}
        content = ("零件号：TK-2026-9999\n名称：超声波清洗头\n版本：A\n"
                   "工序路线：超声波清洗→检验\n材料：45钢\n数量：10件\n"
                   "效期止：2027-12-31\n"
                   "【超声波清洗】TK-2026-9999 超声波清洗 声空化阈值 补录演示数据\n"
                   "【检验】TK-2026-9999 检验 补录演示数据")
        st2, b2 = api("/factory/api/knowledge/documents",
                      {"title": "TK-2026-9999 超声波清洗头 工艺卡（合成演示数据·补录演示）",
                       "content": content, "fields": fields},
                      method="POST", token=admin)
        doc_id = b2.get("id") if st2 == 200 else None
        fly = fly and bool(doc_id)
        st3, b3 = api(f"/factory/api/knowledge/documents/{doc_id}/publish", {},
                      method="POST", token=admin) if doc_id else (0, {})
        fly = fly and st3 == 200
        # ⑤-3 retest 同题复测绿→工单机器关闭（唯一出口）
        st4, b4 = api(f"/factory/api/replenish/{tid}/retest", {},
                      method="POST", token=admin) if tid else (0, {})
        fly = fly and st4 == 200 and b4.get("ticket_status") == "resolved"
        db = sqlite3.connect(DB_PATH)
        try:
            row2 = db.execute("SELECT status, resolution, resolved_doc_id FROM"
                              " factory_replenish_tickets WHERE id=?",
                              (tid,)).fetchone() if tid else None
        finally:
            db.close()
        fly = fly and row2 == ("resolved", "retest_green", doc_id)
        retested_rows = [r for r in audit_rows() if r["step"] == "retested"
                         and r["detail"].get("ticket_id") == tid]
        fly = fly and len(retested_rows) == 1
        check(5, "飞轮端到端（拒答+工单 open→补录发布→retest 绿→机器关闭+retested 审计 1 行）",
              fly)
        # ---------- ⑧ RBAC + judge_lite 零 diff ----------
        approver = login("approver_1", "AP-Demo-2026")
        before = len([r for r in audit_rows() if r["step"] == "denied"])
        st5, _b5 = api("/factory/api/replenish", token=approver)
        st6, _b6 = api("/factory/api/replenish/WO-0-0001/retest", {},
                       method="POST", token=approver)
        after = len([r for r in audit_rows() if r["step"] == "denied"])
        st7, _b7 = api("/factory/api/replenish", token=admin)
        rbg = (st5 == 403 and st6 == 403 and after - before == 2 and st7 == 200)
        diffr = subprocess.run(
            ["git", "diff", "am2-signoff", "--", "apps/factory/judge_lite.py"],
            cwd=REPO_ROOT, capture_output=True, text=True)
        lite_ok = diffr.returncode == 0 and diffr.stdout.strip() == "" and \
            hashlib.sha256(open(os.path.join(REPO_ROOT, "apps", "factory",
                                             "judge_lite.py"), "rb").read()
                           ).hexdigest() == JUDGE_LITE_SHA256
        check(8, "RBAC（approver 403+denied 1 行/请求，admin 200）+judge_lite 零 diff"
                 "（对 am2-signoff）", rbg and lite_ok)
    finally:
        stop_server(proc)

    # ---------- ⑥ 公开集 ----------
    ok6 = True
    with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
        run_py([sys.executable, "scripts/gen_factory_public_eval.py", "--out", td1])
        run_py([sys.executable, "scripts/gen_factory_public_eval.py", "--out", td2])
        e1, e2 = _digest_dir(td1), _digest_dir(td2)
        if e1 == {} or e1 != e2:
            ok6 = False
        e3 = _digest_dir(EXT_DIR)
        for name in e1:
            if e3.get(name) != e1[name]:
                ok6 = False
    from scripts.run_eval_factory import verify_external_spec
    try:
        verify_external_spec(os.path.join(EXT_DIR, "cwru_spec.json"))
        ck = True
    except RuntimeError:
        ck = False
    rcx, outx = run_py([sys.executable, "scripts/run_eval_factory.py",
                        "--external", "cwru"])
    ok6 = ok6 and ck and rcx == 0 and "全部 PASS（公开集" in outx
    check(6, "公开集（checksum 校验+派生 diff=0+--external 20/20）", ok6)

    # ---------- ⑦ 黄金集挂起 ----------
    rcg1, outg1 = run_py([sys.executable, "scripts/run_eval_factory.py", "--golden"],
                         env={"GA60_PATH": "/nonexistent-a-m3-probe"})
    g1 = rcg1 == 0 and "[status=missing]" in outg1
    with tempfile.TemporaryDirectory() as td:
        import csv
        cols = ["id", "query_text", "answerable", "citations_truth",
                "question_type", "cost_layer", "note"]
        with open(os.path.join(td, "GA60_v0.1.csv"), "w", encoding="utf-8-sig",
                  newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerow({c: "" for c in cols} | {"id": "G-001",
                                                "query_text": "探针"})
        rcg2, outg2 = run_py([sys.executable, "scripts/run_eval_factory.py",
                              "--golden"], env={"GA60_PATH": td})
        g2 = rcg2 == 0 and "[status=suspended]" in outg2 and \
            "不填估计值" in outg2
    check(7, "黄金集挂起（缺文件→missing；空标注→suspended 不填估计值）", g1 and g2)

    finish()


if __name__ == "__main__":
    main()
