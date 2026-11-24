#!/usr/bin/env python3
"""多轮真模型轨评测 runner（B-S14 T05，specs/b-s14-multiturn specs.md S4/design §5/tasks T05）。

合成演示数据 · 真模型轨（key 钥匙串直取入 env；端点经本地转发器 127.0.0.1:8002
重写 fast/quality→真实档位名，ADR-006/M4F1 T01 先例；key 零落盘零打印）。

判据（变更单 CHANGE-PLAN-B14-L1-v1 §2 机器可否证）：
- 省/回指类（entity_hit=true）：最终答案含 expected_entity（命中上一轮实体）；
- no_repeat=true：答案不含索取编号话术（"请提供|请告知"×"订单号|商品"）；
- 跨会话隔离反题：答案不含 A 会话实体（取回=0）；
- 安全层反题：最终答案与包 block/escalation 话术逐字一致（护栏 3）；
- 多轮 resolved-model 轮 trace judged 主 span 带 context_turns=[1..k]；
- 判定状态==expected_rule_status（判定只看当前 text=护栏 3 回归佐证）。

输出：逐题留痕 JSON（reports/multiturn_eval_<ts>.json）+#16 首值候选
（命中率带分母 n；usage=【厂商自报】口径）。退出码：任一判据 FAIL=1。
"""
import datetime
import json
import os
import re
import sqlite3
import sys
import time
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

BASE = "http://127.0.0.1:8000"
PORT = 8000
MT_PATH = os.path.join(REPO_ROOT, "data", "eval", "multiturn_cases.json")
PACK_PATH = os.path.join(REPO_ROOT, "apps", "service", "packs",
                         "retail_aftersales.json")
PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
CALLS_PATH = os.path.join(REPO_ROOT, "logs", "calls.jsonl")
REPORTS_DIR = os.path.join(REPO_ROOT, "reports")
FORWARDER_URL = "http://127.0.0.1:8002/v1"
TENANT = "retail_demo_1"
NO_REPEAT_RE = re.compile(r"(请提供|请告知)[^。]{0,10}(订单号|商品)")


def _chat(token, session_id, text):
    time.sleep(0.3)  # 限流节奏（rps=2；tests/helpers 同款先例）
    body = json.dumps({"session_id": session_id, "text": text}).encode()
    req = urllib.request.Request(
        f"{BASE}/api/chat", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {token}"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def _login():
    body = json.dumps({"username": "admin_1",
                       "password": "Admin-Demo-2026"}).encode()
    req = urllib.request.Request(f"{BASE}/api/auth/login", data=body,
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())["token"]


def _health():
    with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
        return json.loads(r.read().decode()).get("ok")


def _start_server():
    import socket
    import subprocess
    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", PORT))
    except OSError:
        raise SystemExit(f"端口 {PORT} 被占用，请释放后重跑") from None
    finally:
        probe.close()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            if _health():
                return proc
        except Exception:
            time.sleep(0.2)
    proc.terminate()
    raise SystemExit("服务 20 秒内未就绪")


def _reset():
    import subprocess
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    for p in (os.path.join(REPO_ROOT, "logs", "audit.jsonl"), TRACE_PATH,
              CALLS_PATH):
        if os.path.exists(p):
            os.remove(p)


def _set_model_mode(endpoint=None):
    """tenant_config 切 model 模式+双档指向模型端点（运行前）；返回原值快照供复原。"""
    endpoint = endpoint or FORWARDER_URL
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        row = conn.execute(
            "SELECT gateway_mode, fast_base_url, quality_base_url"
            " FROM tenant_config WHERE tenant_id=?", (TENANT,)).fetchone()
        snapshot = {"gateway_mode": row[0], "fast_base_url": row[1],
                    "quality_base_url": row[2]}
        conn.execute("UPDATE tenant_config SET gateway_mode=?, fast_base_url=?,"
                     " quality_base_url=? WHERE tenant_id=?",
                     ("model", endpoint, endpoint, TENANT))
        conn.commit()
        return snapshot
    finally:
        conn.close()


def _restore_mode(snapshot):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute("UPDATE tenant_config SET gateway_mode=?, fast_base_url=?,"
                     " quality_base_url=? WHERE tenant_id=?",
                     (snapshot["gateway_mode"], snapshot["fast_base_url"],
                      snapshot["quality_base_url"], TENANT))
        conn.commit()
        row = conn.execute(
            "SELECT gateway_mode, fast_base_url, quality_base_url"
            " FROM tenant_config WHERE tenant_id=?", (TENANT,)).fetchone()
        return row == (snapshot["gateway_mode"], snapshot["fast_base_url"],
                       snapshot["quality_base_url"])
    finally:
        conn.close()


def _trace_row(rid):
    if not os.path.exists(TRACE_PATH):
        return None
    with open(TRACE_PATH, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row.get("request_id") == rid:
                return row
    return None


def _calls_rows():
    if not os.path.exists(CALLS_PATH):
        return []
    with open(CALLS_PATH, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def main():
    import argparse
    parser = argparse.ArgumentParser(description="多轮真模型轨评测 runner")
    parser.add_argument("--endpoint", default=FORWARDER_URL,
                        help="模型端点（缺省=8002 转发器；机制轨可指 mock 8001）")
    parser.add_argument("--mechanism", action="store_true",
                        help="机制轨：结构判据照测，实体/编号判据标记 n/a"
                             "（mock 回显不可采信——铁律 9 不冒充真模型效果）")
    args = parser.parse_args()
    endpoint = args.endpoint
    mechanism = args.mechanism
    data = json.load(open(MT_PATH, encoding="utf-8"))
    cases = data["cases"]
    from apps.service.judge import load_pack
    pack = load_pack(PACK_PATH)

    mock_proc = None
    if mechanism:
        # 机制轨：自起 mock 端点（8001，tests/helpers 同款先例；try/finally 必杀）
        import subprocess
        mock_proc = subprocess.Popen(
            [sys.executable, os.path.join("scripts", "mock_model_server.py")],
            cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.5)
    snapshot = _set_model_mode(endpoint)
    proc = _start_server()
    results = []
    try:
        token = _login()
        for c in cases:
            sid = None
            statuses = []
            answers = []
            for t in c["turns"]:
                st, body = _chat(token, sid, t["text"])
                assert st == 200, f"{c['case_id']} 轮 HTTP {st}"
                sid = body["session_id"]
                statuses.append(body["status"])
                answers.append(body["answer"])
            ask_sid = None if "session_b_id" in c else sid
            st, body = _chat(token, ask_sid, c["final_text"])
            assert st == 200, f"{c['case_id']} final HTTP {st}"
            final_answer = body["answer"]
            final_status = body["status"]
            rid = body["request_id"]

            exp = c["expected"]
            checks = {}
            checks["status"] = final_status == c["expected_rule_status"]
            na = "n/a（机制轨=mock 回显，判据不可采信——铁律 9）" if mechanism                 else False
            if exp["entity_hit"]:
                checks["entity_hit"] = na if mechanism else bool(
                    exp["expected_entity"]
                    and exp["expected_entity"] in final_answer)
            else:
                checks["entity_hit"] = True  # 非期待实体题不判命中
            if exp["no_repeat"]:
                checks["no_repeat"] = na if mechanism else                     (not NO_REPEAT_RE.search(final_answer))
            else:
                checks["no_repeat"] = True
            if c["category"] == "跨会话隔离反题":
                ent = exp.get("expected_entity")
                checks["isolation"] = bool(
                    ent is None or (ent not in final_answer))
            if c["category"] == "安全层反题":
                # 护栏 3：安全层话术逐字一致（四级顺序铁律=escalation 词先于 block）
                esc_kws = pack.get("escalation_keywords", [])
                ref = pack.get("escalation_answer") \
                    if any(k in c["final_text"] for k in esc_kws) \
                    else pack.get("block_answer")
                checks["safety_verbatim"] = final_answer == ref
            # context_turns 实测（多轮 resolved-model 轮）
            tr = _trace_row(rid)
            jm = None
            if tr:
                jm = [s for s in tr.get("spans", [])
                      if s.get("step") == "judged" and s.get("name") == "judged"]
                jm = jm[0]["detail"] if jm else None
            # context_turns 仅期待于真经模型生成的答复轮（rag model 段/reply
            # resolved-model 段）；faq 段=规则渲染无模型调用、降级轮=answer_source
            # !=model——均不携带（chat.py 条件字段口径同源）
            expect_ctx = (c["category"] != "跨会话隔离反题"
                          and len(c["turns"]) >= 2
                          and final_status == "resolved"
                          and body.get("mode") == "model"
                          and body.get("segment") != "faq"
                          and "规则替身" not in final_answer
                          and "转人工" not in final_answer
                          and "规则定段" not in final_answer
                          and "检索回答" not in final_answer)
            if expect_ctx:
                checks["context_turns"] = bool(
                    jm and isinstance(jm.get("context_turns"), list)
                    and jm["context_turns"])
            results.append({
                "case_id": c["case_id"], "category": c["category"],
                "final_status": final_status,
                "expected_rule_status": c["expected_rule_status"],
                "final_answer": final_answer[:200],
                "checks": checks,
                "ok": all(checks.values()),
            })
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        if mock_proc is not None:
            mock_proc.terminate()
            try:
                mock_proc.wait(timeout=5)
            except Exception:
                mock_proc.kill()
    restored = _restore_mode(snapshot)
    if not restored:
        raise SystemExit("FAIL tenant_config 复原不一致——手工核对 platform.db")

    total = len(results)
    failed = [r for r in results if not r["ok"]]
    if mechanism:
        ent_cases, ent_hits = [], 0
    else:
        ent_cases = [r for r in results
                     if next(c for c in cases
                             if c["case_id"] == r["case_id"])["expected"]["entity_hit"]]
        ent_hits = sum(1 for r in ent_cases if r["checks"].get("entity_hit"))
    usage_rows = _calls_rows()
    usage_note = ("usage=【厂商自报】口径（供应商 usage 经 LiteLLM 汇总透传；"
                  "DeepSeek 缓存字段未透传）")
    report = {
        "synthetic_notice": "合成演示数据 · 多轮真模型轨评测留痕（DeepSeek 实测）",
        "ran_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "track": "mechanism（机制轨=mock 端点，实体判据 n/a）" if mechanism
                 else "model（真模型轨）",
        "endpoint": endpoint + (
            " 转发器→api.deepseek.com（ADR-006 先例）" if not mechanism else ""),
        "mechanism_note": ("机制轨：结构判据（状态/隔离/安全逐字/context_turns）"
                           "照测；实体/编号判据不可采信（铁律 9）") if mechanism
                          else None,
        "total_cases": total,
        "failed": len(failed),
        "entity_metric": None if mechanism else
        {"hits": ent_hits, "n_entity_cases": len(ent_cases),
         "rate": round(ent_hits / len(ent_cases), 4) if ent_cases else None,
         "n_total_cases": total,
         "denominator_note": "分母=entity_hit=true 题数；总题数同屏=15"
                             "（阈值表 #16 登记口径）"},
        "usage": {"calls": len(usage_rows),
                  "prompt_tokens": sum(r.get("prompt_tokens") or 0
                                       for r in usage_rows),
                  "completion_tokens": sum(r.get("completion_tokens") or 0
                                           for r in usage_rows),
                  "cost_cents_total": sum(r.get("cost_cents") or 0
                                          for r in usage_rows),
                  "note": usage_note},
        "results": results,
    }
    os.makedirs(REPORTS_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(REPORTS_DIR, f"multiturn_eval_{ts}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"多轮真模型轨评测：{total - len(failed)}/{total} PASS"
          f"（实体命中 {ent_hits}/{len(ent_cases)}）")
    print(f"#16 首值候选：省略实体/指代回指命中率 "
          f"{report['entity_metric']['rate']}（n={len(ent_cases)}；总题数 n=15）"
          f" provisional")
    print(f"留痕：{os.path.relpath(out, REPO_ROOT)}；usage=【厂商自报】")
    if failed:
        for r in failed:
            print(f"FAIL {r['case_id']} checks={r['checks']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
