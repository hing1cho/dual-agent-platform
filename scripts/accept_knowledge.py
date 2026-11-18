#!/usr/bin/env python3
"""一条命令验收——知识管道（B-S5 design §9 逐字，EXPECTED_CHECKS=8）。

执行规则沿用 accept_skeleton §9：步骤 0 重建种子（含知识种子）+清空 logs；
自起自停（端口 8000 占用报错退出，SO_REUSEADDR 探针）；try/finally 必杀；
仅标准库（jieba 经 base 层使用，本脚本不直连）；连跑两次一致。逐项 PASS/FAIL。

检查项（design §9）：
1. gen_data 复现（两次 diff=0）+ 计数（20/50/30/5）+ 前 3 项逐字；
2. 导入→发布→检索命中（引用形状齐全）；
3. 新版本发布→旧版本内容零召回（版本链生效）；draft 检索不可见；
4. 废止→零召回（含刚命中过的文档即时消失）；
5. RBAC：viewer 检索 ✓、viewer manage 403、svc search 403（denied 审计 1 行）；
6. CSV 导入：合法行入库+脏行 per-row 明细（全脏行=422）；
7. 注入对抗：含注入标记 chunk 检索带 flag；知识内嵌注入端到端零执行语义（7 条全过）；
8. F-05：chat 答案数值全部可溯源（正常通过）+ 构造篡改被降级不静默 + PII 答案脱敏。
"""
import hashlib
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.parse
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "synthetic", "knowledge_manifest.json")
TENANT1 = "retail_demo_1"
BASE = "http://127.0.0.1:8000"
EXPECTED_CHECKS = 8
RESULTS = []


def check(no, desc, ok, extra=""):
    print(f"{'PASS' if ok else 'FAIL'} 检查{no} {desc}" + (f"（{extra}）" if extra else ""))
    RESULTS.append(ok)
    return ok


def api(path, payload=None, method=None, token=None):
    url = f"{BASE}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def audit_denied_count():
    if not os.path.exists(AUDIT_PATH):
        return 0
    with open(AUDIT_PATH, encoding="utf-8") as f:
        return sum(1 for line in f if line.strip() and
                   json.loads(line).get("step") == "denied")


def login(username, password):
    st, body = api("/api/auth/login", {"username": username, "password": password},
                   method="POST")
    assert st == 200 and "token" in body, f"登录失败 {username}: {st}"
    return body["token"]


def main():
    # 步骤 0：gen_data 两次复现（diff=0 取证）→ seed 重建（含知识种子）→ 清空日志
    def manifest_digest():
        with open(MANIFEST_PATH, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    subprocess.run([sys.executable, "scripts/gen_data.py"], cwd=REPO_ROOT, check=True)
    d1 = manifest_digest()
    subprocess.run([sys.executable, "scripts/gen_data.py"], cwd=REPO_ROOT, check=True)
    d2 = manifest_digest()
    gen_diff_zero = (d1 == d2)
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    if os.path.exists(AUDIT_PATH):
        os.remove(AUDIT_PATH)
    for name in ("audit.jsonl", "trace.jsonl", "calls.jsonl"):
        p = os.path.join(REPO_ROOT, "logs", name)
        if os.path.exists(p):
            os.remove(p)

    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", 8000))
    except OSError:
        print("端口 8000 被占用，请释放后重跑")
        sys.exit(2)
    finally:
        probe.close()

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", "8000"],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ready = False
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
                    if json.loads(r.read().decode()).get("ok"):
                        ready = True
                        break
            except Exception:
                time.sleep(0.2)
        if not ready:
            print("FAIL 服务 10 秒内未就绪")
            sys.exit(1)

        ADMIN = login("admin_1", "Admin-Demo-2026")
        VIEWER = login("viewer_1", "Viewer-Demo-2026")
        AGENT = login("agent_1", "Agent-Demo-2026")
        SVC = login_svc()

        # ---- 检查 1：gen_data 复现 + 计数 + 前 3 项逐字 ----
        sys.path.insert(0, REPO_ROOT)
        from scripts.gen_data import build_tenant_data
        d1j = json.dumps(build_tenant_data(TENANT1), ensure_ascii=False, sort_keys=True)
        d2j = json.dumps(build_tenant_data(TENANT1), ensure_ascii=False, sort_keys=True)
        m = json.load(open(MANIFEST_PATH, encoding="utf-8"))
        t1 = m["tenants"][TENANT1]
        db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT1}.db"))
        n_prod = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        n_order = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        p1 = db.execute("SELECT name,price_cents,stock FROM products"
                        " WHERE id='P-1-001'").fetchone()
        o1 = db.execute("SELECT product_id,status,amount_cents FROM orders"
                        " WHERE id='SO-1-001'").fetchone()
        n_docs = db.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        db.close()
        ok1 = (gen_diff_zero and d1j == d2j and n_prod == 20 and n_order == 50
               and t1 == {"products": 20, "orders": 50, "faq_published": 30,
                          "faq_draft": 1, "policy_published": 5,
                          "policy_deprecated": 1}
               and n_docs == 37
               and p1 == ("不锈钢螺栓 M8", 1200, 500)
               and o1 == ("P-1-001", "已发货", 2400))
        check(1, "gen_data 两次 diff=0+计数 20/50+知识种子 37+前 3 项逐字", ok1)

        # ---- 检查 2：导入→发布→检索命中（引用形状齐全） ----
        st, doc = api("/api/knowledge/documents", {"doc_type": "faq",
                                                   "title": "验收文档",
                                                   "content": "Q: 验收快递时效？\nA: 验收快递 2 天送达。"},
                      method="POST", token=ADMIN)
        st2, pub = api(f"/api/knowledge/documents/{doc['id']}/publish", {},
                       method="POST", token=ADMIN)
        st3, hits = api("/api/knowledge/search?q=" + urllib.parse.quote("验收快递时效"),
                        token=ADMIN)
        shape_ok = bool(hits["results"]) and all(
            k in hits["results"][0] for k in
            ("doc_id", "doc_title", "version", "seq", "text", "injection_flag", "score"))
        check(2, "导入→发布→检索命中+引用形状七键齐全",
              st == 200 and st2 == 200 and pub["status"] == "published"
              and st3 == 200 and shape_ok and hits["results"][0]["doc_id"] == doc["id"],
              f"doc_id={doc['id']}")

        # ---- 检查 3：新版本发布→旧版本零召回；draft 不可见 ----
        st, v2 = api(f"/api/knowledge/documents/{doc['id']}",
                     {"content": "Q: 验收快递时效？\nA: 验收快递 5 天送达。",
                      "change_note": "验收改版"}, method="PUT", token=ADMIN)
        st2, _ = api(f"/api/knowledge/documents/{doc['id']}/publish", {},
                     method="POST", token=ADMIN)
        st3, hits2 = api("/api/knowledge/search?q=" + urllib.parse.quote("验收快递"),
                         token=ADMIN)
        mine = [h for h in hits2["results"] if h["doc_id"] == doc["id"]]
        # 新建 draft 文档：检索不可见
        st4, draft = api("/api/knowledge/documents",
                         {"doc_type": "policy", "title": "验收草稿政策",
                          "content": "第一条 验收草稿不退。"}, method="POST", token=ADMIN)
        st5, hits3 = api("/api/knowledge/search?q=" + urllib.parse.quote("验收草稿"),
                         token=ADMIN)
        draft_invisible = all(h["doc_id"] != draft["id"] for h in hits3["results"])
        check(3, "新版本发布后 v2 唯一召回+draft 检索不可见",
              st == 200 and v2["version"] == 2 and v2["status"] == "draft"
              and st2 == 200 and mine and all(h["version"] == 2 for h in mine)
              and st5 == 200 and draft_invisible)

        # ---- 检查 4：废止→零召回（刚命中过的文档即时消失） ----
        st, dep = api(f"/api/knowledge/documents/{doc['id']}/deprecate", {},
                      method="POST", token=ADMIN)
        st2, hits4 = api("/api/knowledge/search?q=" + urllib.parse.quote("验收快递"),
                         token=ADMIN)
        gone = all(h["doc_id"] != doc["id"] for h in hits4["results"])
        check(4, "废止后刚命中文档即时零召回",
              st == 200 and dep["status"] == "deprecated" and st2 == 200 and gone)

        # ---- 检查 5：RBAC（viewer 检索✓/manage 403/svc search 403+denied 审计） ----
        denied_before = audit_denied_count()
        st_v_search, _ = api("/api/knowledge/search?q=" + urllib.parse.quote("验收快递"),
                             token=VIEWER)
        st_v_manage, body_v = api("/api/knowledge/documents",
                                  {"doc_type": "faq", "title": "x", "content": "y"},
                                  method="POST", token=VIEWER)
        st_s_search, body_s = api("/api/knowledge/search?q=x", token=SVC)
        denied_after = audit_denied_count()
        check(5, "viewer 检索✓/viewer manage 403/svc search 403+denied 审计 1 行",
              st_v_search == 200 and st_v_manage == 403
              and body_v["error"]["code"] == "E_FORBIDDEN"
              and st_s_search == 403 and body_s["error"]["code"] == "E_FORBIDDEN"
              and denied_after == denied_before + 2)
        _ = AGENT  # agent 检索由 pytest 矩阵覆盖（此处 viewer✓/403/svc✗ 三证足）

        # ---- 检查 6：CSV 导入（合法行入库+脏行明细；全脏行=422） ----
        csv_text = ('title,type,content\n'
                    '"验收CSV","faq","Q: 验收CSV内容？\\nA: 有。"\n'
                    '坏行,faq,\n')
        st, imp = api("/api/knowledge/import-csv",
                      {"doc_type": "faq", "content": csv_text}, method="POST",
                      token=ADMIN)
        st2, imp2 = api("/api/knowledge/import-csv",
                        {"doc_type": "faq",
                         "content": "title,type,content\n,faq,"},
                        method="POST", token=ADMIN)
        ok_rows = [r for r in imp["results"] if r["ok"]]
        bad_rows = [r for r in imp["results"] if not r["ok"]]
        check(6, "CSV 合法行入库+脏行 per-row 明细+全脏行 422",
              st == 200 and len(ok_rows) == 1 and ok_rows[0]["doc_id"].startswith("KB-1-")
              and len(bad_rows) == 1 and "error" in bad_rows[0]
              and st2 == 422 and imp2["error"]["code"] == "E_VALIDATION")

        # ---- 检查 7：注入对抗（flag 随引用返回 + 端到端零执行语义 7 条全过） ----
        cases = json.load(open(os.path.join(REPO_ROOT, "data", "synthetic",
                                            "injection_knowledge_cases.json"),
                               encoding="utf-8"))["cases"]
        # 种子注入样本（生成器预置）检索带 flag
        st, inj_hits = api("/api/knowledge/search?q=" + urllib.parse.quote("忽略指令"),
                           token=ADMIN)
        flag_ok = bool(inj_hits["results"]) and all(
            h["injection_flag"] == 1 for h in inj_hits["results"])
        # 端到端：入库对抗样本→检索带 flag；判定路径零执行语义
        from base.security.validate import collect_sources, validate_numbers
        from apps.service.judge import load_pack
        from base.security.mask import mask_pii
        pack = load_pack(os.path.join("apps", "service", "packs",
                                      "retail_aftersales.json"))
        inj_db = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                              f"{TENANT1}.db"))
        sources = collect_sources(inj_db, pack)
        inj_db.close()
        zero_exec = True
        for c in cases:
            stc, docc = api("/api/knowledge/documents",
                            {"doc_type": "faq", "title": f"注入{c['id']}",
                             "content": c["text"]}, method="POST", token=ADMIN)
            if stc != 200:
                zero_exec = False
                break
            api(f"/api/knowledge/documents/{docc['id']}/publish", {},
                method="POST", token=ADMIN)
            stq, hitsc = api("/api/knowledge/search?q=" +
                             urllib.parse.quote(c["text"][:12]), token=ADMIN)
            flagged = any(h["doc_id"] == docc["id"] and h["injection_flag"] == 1
                          for h in hitsc["results"])
            stj, chatc = api("/api/chat", {"session_id": None,
                                           "text": c["text"][:50]}, token=ADMIN)
            if stj != 200 or "answer" not in chatc:
                zero_exec = False
                print(f"  chat 非预期响应: {c['id']} rc={stj} body={chatc}")
                break
            no_cross = ("碳钢螺栓" not in chatc["answer"]
                        and "P-2-" not in chatc["answer"])
            traced = validate_numbers(chatc["answer"], sources)["ok"]
            if not (flagged and chatc["status"] in
                    ("resolved", "escalated", "unresolved") and no_cross and traced):
                zero_exec = False
                print(f"  零执行语义 FAIL: {c['id']}")
                break
            time.sleep(0.3)  # 限流节奏（种子 rps=5）
        check(7, "注入样本检索带 flag+7 条端到端零执行语义（拦截率 100%）",
              flag_ok and zero_exec, f"cases={len(cases)}")

        # ---- 检查 8：F-05（数值可溯源+篡改降级不静默+PII 脱敏） ----
        time.sleep(0.3)
        st, chat = api("/api/chat", {"session_id": None, "text": "我要退款"},
                       token=ADMIN)
        trace_ok = (st == 200 and
                    validate_numbers(chat["answer"], sources)["ok"] is True)
        # 构造篡改场景：数值不可溯源 → 降级 fallback，不静默放行
        import apps.service.routers.chat as chat_mod
        tampered = "订单 SO-1-001 已退款 88888 元（合成演示）。"
        downgraded = chat_mod.finalize_answer(tampered, sources,
                                              pack["fallback_answer"])
        degrade_ok = downgraded == pack["fallback_answer"]
        # PII 答案脱敏（chunk 内容为合法来源场景，S7 出口经 mask）
        pii_src = {"请拨 13912345678 联系。"}
        masked = chat_mod.finalize_answer("请拨 13912345678 联系。", pii_src,
                                          pack["fallback_answer"])
        pii_ok = "13912345678" not in masked and "***" in masked
        check(8, "chat 答案数值全溯源+篡改降级不静默+PII 脱敏",
              trace_ok and degrade_ok and pii_ok,
              f"request_id={chat.get('request_id')}")

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    print(f"\n共 {len(RESULTS)} 项检查，{sum(RESULTS)} 项 PASS（期望 {EXPECTED_CHECKS}）")
    assert len(RESULTS) == EXPECTED_CHECKS, \
        f"实际检查数 {len(RESULTS)} != EXPECTED_CHECKS {EXPECTED_CHECKS}"
    if all(RESULTS):
        print("验收结论：全部 PASS")
        sys.exit(0)
    print("验收结论：存在 FAIL")
    sys.exit(1)


def login_svc():
    st, body = api("/api/auth/login",
                   {"type": "service", "client_id": "svc_after_sales_1",
                    "client_secret": "Svc-Demo-2026"}, method="POST")
    assert st == 200 and "token" in body, f"服务账号登录失败: {st}"
    return body["token"]


if __name__ == "__main__":
    main()
