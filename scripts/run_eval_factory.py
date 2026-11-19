#!/usr/bin/env python3
"""A 评测 runner（specs/a-m3-qa-eval S6/design §4；FR-A06 平台增量）。

合成演示数据 · 规则替身评测（非模型判定）· B run_eval.py 零改动（本文件独立实现，
run_eval.py 形状模板同构）。

执行规则（0013 课三 runner 清场职责 + 0005/0009 净态纪律）：
- 步骤 0：重建种子 + 清空自身产物日志（audit+trace）+ 端口净态探针（SO_REUSEADDR
  与 uvicorn 绑定条件一致，占用报错退出）+ 评测语料导入（gen_factory_qa_eval.
  import_truth_corpus 与 T01 生成器同函数）+ 活映射==kb_map.json 冻结值校验
  （不符=语料漂移 FAIL，不判不假绿）；
- sys.executable -m uvicorn 自起自停（端口 8000，try/finally 必杀）；health 轮询
  10 秒超时；
- admin_f1 登录取 token 后逐题 POST /factory/api/chat；逐题比对 expected_status/
  refused/citations（引用判定=base/eval/golden.citation_compare 集合口径）+审计行
  序列分支（A M4-1 T09：answered=received→judged→retrieved→metered【D-A2 解除=
  方案 B，变更单②】/refused=received→judged→retrieved→responded）+拒答
  ticket_id+答出 citations 非空+桩标注（mode/synthetic，铁律 9/1）；失败逐条打印
  `FAIL case_id=<id> request_id=<rid> ...`（可定位到具体 case）；
- 结尾指标报告：引用正确率（答出题中引用集合全对比例，分母=答出题数）/拒答率
  （应拒答题中 refused 比例，分母=应拒答题数）/误拒率（可答题中被拒比例，**反向
  指标成对展示**，分母=可答题数）各带 n 与分母定义；分母纪律=A-EVAL60（仓内）与
  G-A60（仓外黄金集）分母不得互用；断言 passed==60+引用正确率 ≥0.95+拒答率 ≥0.90
  （#19 provisional）；全过 exit 0，任一 FAIL exit 1；
- --golden：G-A60 黄金集消费（T07 接线；接线前挂起不判不假绿）；--external：公开
  集派生集消费（T06 接线，checksum 校验失败=挂起不判）。

仅标准库+本仓依赖；出站调用点=127.0.0.1 自起自停重放（check_network 白名单登记，
T05 授权=0007 判定式：同类先例 run_eval.py 白名单先行登记 ∧ 只增不减 ∧ 可一行
回滚 ∧ RETURN 申报；登记≠豁免语义变更）。
"""
import argparse
import hashlib
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)  # 脚本方式直跑自举（需 import scripts/gen_factory_qa_eval）

AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
QAEVAL_DIR = os.path.join(REPO_ROOT, "data", "factory", "qa_eval")
DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
LOGIN = ("admin_f1", "Admin-Demo-2026")
TENANT = "factory_demo"
# 纯函数层（T09 自纠拆分：check_health files_over_400=0 不削弱）——re-export 保持
# R.EXPECTED_CASES/R.compare_case/R.compute_metrics 等引用形状（单测/accept 兼容）
from scripts.eval_factory_metrics import (  # noqa: E402
    ANSWERED_STEPS,
    EXPECTED_CASES,
    REFUSED_STEPS,
    THRESH_CITATION,
    THRESH_REFUSAL,
    citation_verdict,
    compare_case,
    compute_metrics,
    format_report,
    threshold_gate,
)


# ---------- 步骤 0 与净态 ----------


def clear_artifacts(logs_dir: str) -> None:
    """清空 runner 自身产物日志（audit+trace，0013 课三：不依赖调用顺序）。"""
    for name in ("audit.jsonl", "trace.jsonl"):
        p = os.path.join(logs_dir, name)
        if os.path.exists(p):
            os.remove(p)


def port_probe(port: int = 8000) -> None:
    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", port))
    except OSError:
        print(f"端口 {port} 被占用，请释放后重跑")
        sys.exit(2)
    finally:
        probe.close()


def verify_live_map(live: dict, frozen: dict) -> bool:
    """活库导入映射==kb_map.json 冻结值（语料漂移即 RuntimeError，不判不假绿）。"""
    if live != frozen["map"]:
        drift = {k: (live.get(k), frozen["map"].get(k))
                 for k in sorted(set(live) | set(frozen["map"]))
                 if live.get(k) != frozen["map"].get(k)}
        raise RuntimeError(f"语料漂移：活导入映射 != kb_map.json 冻结值 {drift}")
    return True


def import_corpus() -> None:
    """评测语料导入（与 T01 生成器同函数=T01 自检同保证）；映射校验随行。"""
    from base.knowledge.store import ensure_schema as kb_ensure_schema
    from scripts.gen_factory_qa_eval import import_truth_corpus

    conn = sqlite3.connect(DB_PATH)
    try:
        kb_ensure_schema(conn)
        live = import_truth_corpus(conn, TENANT)
    finally:
        conn.close()
    frozen = json.load(open(os.path.join(QAEVAL_DIR, "kb_map.json"),
                            encoding="utf-8"))
    verify_live_map(live, frozen)


# ---------- 重放客户端 ----------


def api(path, payload=None, token=None, timeout=12):
    url = f"http://127.0.0.1:8000{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def audit_rows(rid):
    rows = []
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    row = json.loads(line)
                    if row.get("request_id") == rid:
                        rows.append(row)
    return rows
# 逐题比对/三指标/阈值门=scripts/eval_factory_metrics.py（T09 自纠拆分：
# check_health files_over_400=0 不削弱；本模块 re-export 保持引用形状）。


def verify_external_spec(spec_path: str) -> None:
    """S8 checksum 校验：sha256(转录件)==gen 脚本锁定常量；不一致=挂起不判
    （防转录漂移静默改评测）。"""
    from scripts.gen_factory_public_eval import CWRU_SPEC_SHA256
    digest = hashlib.sha256(open(spec_path, "rb").read()).hexdigest()
    if digest != CWRU_SPEC_SHA256:
        raise RuntimeError(
            f"checksum 校验失败（转录件 sha256 {digest[:12]} != 锁定常量 "
            f"{CWRU_SPEC_SHA256[:12]}）——挂起不判不假绿")


def _start_server_and_login():
    """端口探针+uvicorn 自起自停（返回 proc 供 finally 必杀）+登录取 token。"""
    port_probe()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", "8000"],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ready = False
        for _ in range(50):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8000/api/health",
                                            timeout=1) as r:
                    if json.loads(r.read().decode()).get("ok"):
                        ready = True
                        break
            except Exception:
                time.sleep(0.2)
        if not ready:
            print("FAIL 服务 10 秒内未就绪")
            sys.exit(1)
        st, body = api("/factory/api/auth/login",
                       {"username": LOGIN[0], "password": LOGIN[1]})
        if st != 200 or "token" not in body:
            print(f"FAIL 登录步骤 {LOGIN[0]}（rc={st}）")
            sys.exit(1)
        return proc, body["token"]
    except Exception:
        proc.terminate()
        proc.wait(timeout=5)
        raise


def _replay(token: str, cases: list) -> tuple:
    """带鉴权逐题重放+比对（S6）；返回 (passed, results)。"""
    passed, results = 0, []
    for c in cases:
        exp = c
        st, rbody = api("/factory/api/chat",
                        {"session_id": None, "text": c["query_text"]},
                        token=token)
        rid = rbody.get("request_id") if st == 200 else None
        steps = [r["step"] for r in audit_rows(rid)] if rid else []
        errs = compare_case(c["id"], exp, rbody, st, steps)
        cits = [x["doc_id"] for x in (rbody.get("citations") or [])] \
            if st == 200 else []
        results.append({"id": c["id"], "expected_status": exp["expected_status"],
                        "expected_refused": exp["expected_refused"],
                        "expected_citations": exp["expected_citations"],
                        "status": rbody.get("status") if st == 200 else None,
                        "refused": bool(rbody.get("refused")) if st == 200 else None,
                        "citations": cits, "passed": not errs, "errors": errs})
        if errs:
            print(f"FAIL case_id={c['id']} request_id={rid} " + "；".join(errs))
        else:
            passed += 1
            print(f"PASS case_id={c['id']} request_id={rid}")
    return passed, results


def run_default() -> None:
    cases = json.load(open(os.path.join(QAEVAL_DIR, "cases.json"),
                           encoding="utf-8"))["cases"]
    assert len(cases) == EXPECTED_CASES, \
        f"评测集 {len(cases)} 题 != EXPECTED_CASES {EXPECTED_CASES}"
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    clear_artifacts(os.path.join(REPO_ROOT, "logs"))
    import_corpus()
    proc, token = _start_server_and_login()
    try:
        passed, results = _replay(token, cases)
        print()
        metrics = compute_metrics(results)
        print(format_report(metrics))
        if passed != EXPECTED_CASES:
            print(f"FAIL passed={passed}/{EXPECTED_CASES}（存在未通过用例）")
            sys.exit(1)
        if not threshold_gate(metrics):
            print("FAIL 阈值门未达（#19 provisional：引用正确率 ≥0.95/拒答率 ≥0.90）")
            sys.exit(1)
        print("A-EVAL60 回归结论：全部 PASS")
        sys.exit(0)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def run_external_cwru() -> None:
    """--external cwru（S8）：checksum 校验失败=挂起不判 rc=2；语料=CWRU 转录件
    单文档导入（base 通用 JSON 直存链路）；重放 20 题可复现（passed==20）。"""
    from scripts.gen_factory_public_eval import import_cwru_corpus
    spec_path = os.path.join(REPO_ROOT, "data", "factory", "external",
                             "cwru_spec.json")
    try:
        verify_external_spec(spec_path)
    except RuntimeError as e:
        print(f"公开集评测：挂起——{e}")
        sys.exit(2)
    cases = json.load(open(os.path.join(REPO_ROOT, "data", "factory", "external",
                                        "cwru_eval.json"),
                           encoding="utf-8"))["cases"]
    assert len(cases) == 20, f"公开集派生集 {len(cases)} 题 != 20"
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    clear_artifacts(os.path.join(REPO_ROOT, "logs"))
    conn = sqlite3.connect(DB_PATH)
    try:
        doc_id = import_cwru_corpus(conn, TENANT)
    finally:
        conn.close()
    frozen = json.load(open(os.path.join(REPO_ROOT, "data", "factory", "external",
                                         "kb_map.json"), encoding="utf-8"))
    if doc_id != frozen["map"]["cwru_spec"]:
        print("FAIL 语料漂移：活导入 doc_id != kb_map.json 冻结值（不判不假绿）")
        sys.exit(1)
    proc, token = _start_server_and_login()
    try:
        passed, results = _replay(token, cases)
        print()
        metrics = compute_metrics(results)
        print(format_report(metrics, "CWRU-EXT20 指标报告（公开数据集派生，合成 QA；"
                                        "规则替身基线（非模型判定））"))
        if passed != 20:
            print(f"FAIL passed={passed}/20（存在未通过用例）")
            sys.exit(1)
        print("CWRU-EXT20 回归结论：全部 PASS（公开集 ≥1 集接入回归可复现）")
        sys.exit(0)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def run_golden() -> None:
    """--golden（S6/S7）：G-A60 消费——文件缺/qa 行标注列全空=挂起输出 rc=0
    （不假绿不假红，B run_eval 同款）；有标注=同 runner 重放（步骤 0+默认语料
    导入+chat 逐题）+三态/引用比对（base cohens_kappa/citation_compare 复用）。
    黄金集无冻结阈值门（#19=仓内 A-EVAL60 实测；G-A60 复冻待标注，人力项）。"""
    from apps.factory import eval_golden
    p = eval_golden.default_golden_path()
    probe = eval_golden.golden_report(path=p)  # 预检：挂起快路径不赝始化服务
    if probe["status"] in ("missing", "suspended"):
        print(eval_golden.format_report(probe))
        sys.exit(0)
    annotated = eval_golden._annotated(
        [r for r in eval_golden.load_golden(p)
         if (r.get("question_type") or "").strip() != "inquiry"])
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    clear_artifacts(os.path.join(REPO_ROOT, "logs"))
    import_corpus()
    proc, token = _start_server_and_login()
    try:
        predictions, citation_predictions = {}, {}
        for r in annotated:
            st, rbody = api("/factory/api/chat",
                            {"session_id": None, "text": r["query_text"]},
                            token=token)
            predictions[r["id"]] = rbody.get("status") if st == 200 else "unresolved"
            citation_predictions[r["id"]] = [
                x["doc_id"] for x in (rbody.get("citations") or [])]
        rep = eval_golden.golden_report(path=p, predictions=predictions,
                                        citation_predictions=citation_predictions)
        print(eval_golden.format_report(rep))
        sys.exit(0)  # 报告输出（黄金集无冻结阈值门——kappa/一致率如实展示）
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def main() -> None:
    parser = argparse.ArgumentParser(description="A-EVAL60 评测 runner / 黄金集 / 公开集")
    parser.add_argument("--golden", action="store_true",
                        help="G-A60 黄金集评测模式（GA60_PATH 指针，缺文件/空标注=挂起）")
    parser.add_argument("--external", default=None, metavar="SET",
                        help="公开集派生评测模式（如 --external cwru）")
    args = parser.parse_args()
    if args.golden:
        run_golden()  # T07 接线（S7）：挂起语义随 eval_golden 机制
    if args.external:
        if args.external != "cwru":
            print(f"公开集评测：挂起——未知公开集 {args.external}（本片接入=CWRU）")
            sys.exit(2)
        run_external_cwru()
    run_default()


if __name__ == "__main__":
    main()
