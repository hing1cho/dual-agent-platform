#!/usr/bin/env python3
"""外部 R- 集端到端评测（自起本地服务；rule/model 双轨，可复算）。

做的事：
1. 从 R-UCIR200 / R-SECOM160 派生知识卡，经既有 import_industry_data 入库；
2. 自起 apps.service.main:app，登录客服/工厂租户；
3. 逐条把 R- 集问题送入真实路由 /api/chat 与 /factory/api/chat；
4. 用 rag_metrics 做三态判定、惩罚分与 retrieval/generation/abstention 归因；
5. --mode model 时临时切租户 gateway_mode=model，评测后复原快照。

诚实边界：
- rule 轨生成是 demo 的 rule_stand_in；model 轨经网关调用硅基流动真模型，二者不混报；
- judge 恒为 rule_proxy，三态判定按 F1 阈值，不冒充 LLM-as-judge 真值；
- KB 与评测题同源行派生，测的是检索定位+答案抽取，不是对未见事实的泛化；
- 原始公开数据派生，不等于线上生产流量。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.eval.rag_metrics import aggregate, score_case, validate_denominator  # noqa: E402
from base.knowledge.search import clean_fts_token, search as fts_search, tokenize  # noqa: E402
from scripts.import_industry_data import import_rows  # noqa: E402
from scripts.run_eval import api as service_api  # noqa: E402
from scripts.run_eval_factory import api as factory_api, port_probe  # noqa: E402

DATA = ROOT / "data" / "external_sim"
REPORTS = ROOT / "reports"
MANIFEST = DATA / "manifest.json"
SERVICE_CASES = DATA / "r_uciretail_service_200.json"
FACTORY_CASES = DATA / "r_secom_factory_eval_160.json"
DB_SERVICE = ROOT / "data" / "tenants" / "retail_demo_1.db"
DB_FACTORY = ROOT / "data" / "tenants" / "factory_demo.db"
PLATFORM_DB = ROOT / "data" / "tenants" / "platform.db"
AUDIT_PATH = ROOT / "logs" / "audit.jsonl"
TRACE_PATH = ROOT / "logs" / "trace.jsonl"
BUILD_DATE = "2026-12-01"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def source_block(manifest: dict[str, Any], key: str) -> dict[str, Any]:
    src = dict(manifest["sources"][key])
    src["transcribed_at"] = BUILD_DATE
    src["note"] = (
        str(src.get("note") or "")
        + "；KB 与评测题同源行派生，测检索定位与答案抽取，不代表未知事实泛化"
    )
    return src


def build_kb_rows(cases: list[dict[str, Any]], manifest: dict[str, Any], side: str) -> list[dict[str, Any]]:
    key = "online_retail" if side == "service" else "secom"
    source = source_block(manifest, key)
    rows: list[dict[str, Any]] = []
    if side == "service":
        for i, case in enumerate(cases, 1):
            rows.append(
                {
                    "doc_id": f"UCIR-E2E-{i:03d}",
                    "title": f"UCI Retail 交易事实卡 {i:03d}",
                    "doc_type": "faq",
                    "content": (
                        f"Q: {case['question']}\n"
                        f"A: {case['answer_truth']}\n"
                        f"类型：{case['kind']}\n"
                        f"源行：{','.join(str(x) for x in case['source_row_numbers'][:8])}"
                    ),
                    "source": source,
                }
            )
        return rows

    for i, case in enumerate(cases, 1):
        ev = case["evidence"]
        readings = ", ".join(
            f"X{col}={value:g}"
            for col, value in zip(ev["selected_feature_columns"], ev["selected_values"])
        )
        rows.append(
            {
                "doc_id": f"SECOM-E2E-{i:03d}",
                "title": f"SECOM 制造批次质量卡 {i:03d}",
                "doc_type": "policy",
                "version": "v1",
                "content": (
                    f"批次编号：SEC-{ev['row_index'] + 1:04d}\n"
                    f"测试时间：{ev['timestamp']}\n"
                    f"关键传感器读数：{readings}\n"
                    f"线内测试结论：{case['answer_truth']}\n"
                    f"原始标签：{ev['raw_label']}（1=fail，-1=pass）\n"
                    f"数据划分：{ev['split']}"
                ),
                "source": source,
            }
        )
    return rows


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def clear_logs() -> None:
    for path in (AUDIT_PATH, TRACE_PATH):
        if path.exists():
            path.unlink()


def retrieval_query(case: dict[str, Any]) -> str:
    """评测侧查询适配：从题面业务键抽取检索词，不改生产检索语义。"""
    ev = case.get("evidence") or {}
    kind = case.get("kind")
    if kind in ("cancellation_invoice", "invoice_total") and ev.get("invoice_mask"):
        return str(ev["invoice_mask"]).replace("-", " ")
    if kind == "unit_price" and ev.get("description"):
        return str(ev["description"])
    if kind == "semiconductor_pass_fail" and "row_index" in ev:
        return f"SEC {int(ev['row_index']) + 1:04d}"
    return case.get("question", "")


def retrieve(db: sqlite3.Connection, question: str, k: int) -> list[dict[str, Any]]:
    # 评测侧查询清洗：FTS5 对 / ' & - 等字符敏感；仅适配查询，不改生产检索语义。
    safe_query = question
    for ch in ("/", "'", "&", "-"):
        safe_query = safe_query.replace(ch, " ")
    tokens = [clean_fts_token(t) for t in tokenize(safe_query).split() if clean_fts_token(t)]
    if not tokens:
        return []
    safe = " ".join(tokens)[:200]
    try:
        return fts_search(db, safe, k=k) or []
    except ValueError:
        return []


def normalize_citations(value: Any) -> list[str]:
    out = []
    for item in value or []:
        if isinstance(item, dict):
            doc_id = item.get("doc_id")
            if doc_id:
                out.append(str(doc_id))
        elif item:
            out.append(str(item))
    return out


def start_server(model_insecure_ssl: bool = False) -> subprocess.Popen:
    port_probe()
    child_env = os.environ.copy()
    if model_insecure_ssl:
        child_env["DEMO_MODEL_INSECURE_SSL"] = "1"
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env=child_env,
    )
    ready = False
    for _ in range(50):
        try:
            st, body = service_api("/api/health")
            if st == 200 and body.get("ok"):
                ready = True
                break
        except Exception:
            time.sleep(0.2)
    if not ready:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise RuntimeError("服务 10 秒内未就绪")
    return proc


def login() -> tuple[str, str]:
    st, body = service_api("/api/auth/login",
                           {"username": "admin_1", "password": "Admin-Demo-2026"})
    if st != 200 or "token" not in body:
        raise RuntimeError(f"客服登录失败（rc={st}）")
    service_token = body["token"]

    st, body = factory_api("/factory/api/auth/login",
                           {"username": "admin_f1", "password": "Admin-Demo-2026"})
    if st != 200 or "token" not in body:
        raise RuntimeError(f"工厂登录失败（rc={st}）")
    return service_token, body["token"]


def _ensure_model_columns(conn: sqlite3.Connection) -> None:
    cols = {row[1] for row in conn.execute("PRAGMA table_info(tenant_config)")}
    for name in ("fast_model", "quality_model"):
        if name not in cols:
            conn.execute(f"ALTER TABLE tenant_config ADD COLUMN {name} TEXT")
    conn.commit()


def configure_model_mode(tenants: tuple[str, ...], base_url: str,
                         key_ref: str, model_name: str) -> dict[str, Any]:
    """把评测租户临时切到 model 轨；返回原配置快照供复原。不读取/打印 key 值。"""
    conn = sqlite3.connect(str(PLATFORM_DB))
    try:
        _ensure_model_columns(conn)
        snapshot = {}
        for tenant in tenants:
            row = conn.execute(
                "SELECT gateway_mode, fast_base_url, quality_base_url, api_key_ref,"
                " rate_limit_rps, fast_model, quality_model"
                " FROM tenant_config WHERE tenant_id=?", (tenant,)).fetchone()
            if row is None:
                raise RuntimeError(f"tenant_config 无租户：{tenant}")
            snapshot[tenant] = dict(zip(
                ("gateway_mode", "fast_base_url", "quality_base_url",
                 "api_key_ref", "rate_limit_rps", "fast_model", "quality_model"),
                row))
            conn.execute(
                "UPDATE tenant_config SET gateway_mode='model', fast_base_url=?,"
                " quality_base_url=?, api_key_ref=?, fast_model=?, quality_model=?,"
                " updated_at=datetime('now') WHERE tenant_id=?",
                (base_url, base_url, key_ref, model_name, model_name, tenant))
        conn.commit()
        return snapshot
    finally:
        conn.close()


def restore_model_mode(snapshot: dict[str, Any] | None) -> None:
    if not snapshot:
        return
    conn = sqlite3.connect(str(PLATFORM_DB))
    try:
        for tenant, row in snapshot.items():
            conn.execute(
                "UPDATE tenant_config SET gateway_mode=?, fast_base_url=?,"
                " quality_base_url=?, api_key_ref=?, rate_limit_rps=?,"
                " fast_model=?, quality_model=?, updated_at=datetime('now')"
                " WHERE tenant_id=?",
                (row["gateway_mode"], row["fast_base_url"],
                 row["quality_base_url"], row["api_key_ref"],
                 row["rate_limit_rps"], row["fast_model"],
                 row["quality_model"], tenant))
        conn.commit()
    finally:
        conn.close()


def evaluate_side(
    side: str,
    cases: list[dict[str, Any]],
    token: str,
    db_path: Path,
    k: int,
    model_sleep: float = 0.0,
    api_timeout: float = 60.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    api_fn = service_api if side == "service" else factory_api
    endpoint = "/api/chat" if side == "service" else "/factory/api/chat"
    rows: list[dict[str, Any]] = []
    db = sqlite3.connect(str(db_path))
    try:
        for case in cases:
            if model_sleep > 0:
                time.sleep(model_sleep)  # 租户 rps=5，控速避免 429
            payload = {"session_id": None, "text": case["question"]}
            for attempt in range(2):
                try:
                    if side == "service":
                        # run_eval.api 超时写死 5 秒（既有冻结脚本零改动）。
                        http_status, body = service_api(endpoint, payload, token=token)
                    else:
                        http_status, body = factory_api(
                            endpoint, payload, token=token, timeout=api_timeout)
                    break
                except (TimeoutError, OSError):
                    if attempt == 1:
                        http_status, body = 0, {"error": "E_CLIENT_TIMEOUT"}
                    else:
                        time.sleep(1.0)
            query = retrieval_query(case)
            contexts = retrieve(db, query, k)
            api_status = body.get("status") if http_status == 200 else None
            answer = body.get("answer") or "" if http_status == 200 else ""
            if side == "service":
                refused = (http_status != 200 or api_status != "resolved"
                           or not answer.strip())
            else:
                refused = (http_status != 200 or bool(body.get("refused"))
                           or api_status != "resolved")
            scored_case = {
                "case_id": case["case_id"],
                "question": case["question"],
                "reference_answer": case["answer_truth"],
                "canary": False,
            }
            score = score_case(
                scored_case,
                retrieve_fn=lambda _q, _k, contexts=contexts: contexts,
                generate_fn=lambda _q, _c, answer=answer, refused=refused: {
                    "answer": answer, "refused": refused
                },
            )
            row = dict(score)
            row["api"] = {
                "http_status": http_status,
                "status": api_status,
                "mode": body.get("mode"),
                "answer_source": body.get("answer_source"),
                "model": body.get("model"),
                "degraded": body.get("degraded"),
                "degrade_reason": body.get("degrade_reason"),
                "billable": body.get("billable"),
                "synthetic": body.get("synthetic"),
                "request_id": body.get("request_id"),
                "citations": normalize_citations(body.get("citations")),
                "answer_full": answer[:500],
            }
            row["retrieved_doc_ids"] = [
                str(c.get("doc_id")) for c in contexts if isinstance(c, dict) and c.get("doc_id")
            ]
            row["retrieval_query"] = query
            row["refused"] = refused
            rows.append(row)
    finally:
        db.close()

    # trace 补证：客服响应体不带 answer_source/model，真模型归属以 trace 为准。
    if TRACE_PATH.exists():
        trace_map = {}
        for line in TRACE_PATH.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if item.get("request_id"):
                trace_map[item["request_id"]] = item
        for row in rows:
            trace = trace_map.get(row["api"]["request_id"])
            if not trace:
                continue
            if not row["api"].get("answer_source"):
                row["api"]["answer_source"] = trace.get("answer_source")
            gateway_span = next(
                (s for s in trace.get("spans", [])
                 if s.get("name") == "gateway:model"), None)
            if gateway_span:
                detail = gateway_span.get("detail") or {}
                if not row["api"].get("model"):
                    row["api"]["model"] = detail.get("model")
                if row["api"].get("degraded") is None:
                    row["api"]["degraded"] = detail.get("degraded")

    summary = {
        "total": len(rows),
        "http_status_distribution": dict(Counter(str(r["api"]["http_status"]) for r in rows)),
        "api_status_distribution": dict(Counter(str(r["api"]["status"]) for r in rows)),
        "mode_distribution": dict(Counter(str(r["api"]["mode"]) for r in rows)),
        "model_distribution": dict(Counter(str(r["api"]["model"]) for r in rows)),
        "answer_source_distribution": dict(
            Counter(str(r["api"]["answer_source"]) for r in rows)),
        "degraded_count": sum(1 for r in rows if r["api"]["degraded"]),
        "citation_coverage": round(
            sum(1 for r in rows if r["api"]["citations"]) / len(rows), 4
        ) if rows else 0.0,
        "retrieval_coverage": round(
            sum(1 for r in rows if r["retrieved_doc_ids"]) / len(rows), 4
        ) if rows else 0.0,
        "e2e_metrics": aggregate(rows),
        "metric_scope": (
            "demo 路由端到端 + rule_proxy judged；KB/Eval 同源派生，"
            "测检索定位与答案抽取，不代表未知事实泛化"
        ),
    }
    return rows, summary


def main() -> int:
    ap = argparse.ArgumentParser(description="外部公开真实数据端到端评测")
    ap.add_argument("--side", choices=("both", "service", "factory"), default="both")
    ap.add_argument("--limit", type=int, default=0, help="每侧用例数上限，0=全部")
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--mode", choices=("rule", "model"), default="rule",
                    help="rule=规则替身；model=真模型生成（需显式 key ref）")
    ap.add_argument("--model-base-url", default="https://api.siliconflow.cn/v1")
    ap.add_argument("--model-key-ref", default="SILICONFLOW_API_KEY")
    ap.add_argument("--model-name",
                    default="openai/deepseek-ai/DeepSeek-V4.1-Flash")
    ap.add_argument("--model-insecure-ssl", action="store_true",
                    help="沙箱代理缺 CA 时跳过模型端点证书校验（生产禁用）")
    ap.add_argument("--model-sleep", type=float, default=0.30,
                    help="真模型模式每次请求间隔秒数（租户 rps=5）")
    ap.add_argument("--api-timeout", type=float, default=60.0,
                    help="工厂评测客户端超时秒数（覆盖网关双档降级最长耗时）")
    ap.add_argument("--out", default=str(REPORTS / "external_e2e_evaluation.json"))
    args = ap.parse_args()

    model_key_present = bool(os.environ.get(args.model_key_ref))
    if args.mode == "model" and not model_key_present:
        raise RuntimeError(
            f"真模型模式需要环境变量 {args.model_key_ref}（值不打印、不入库）")

    manifest = load_json(MANIFEST)
    service_payload = load_json(SERVICE_CASES)
    factory_payload = load_json(FACTORY_CASES)
    service_cases = service_payload["cases"][: args.limit] if args.limit else service_payload["cases"]
    factory_cases = factory_payload["cases"][: args.limit] if args.limit else factory_payload["cases"]
    validate_denominator(service_cases)
    validate_denominator(factory_cases)

    source_hashes = {
        name: {
            "recomputed": sha256(ROOT / source["file"]),
            "manifest": source["sha256"],
            "match": sha256(ROOT / source["file"]) == source["sha256"],
        }
        for name, source in manifest["sources"].items()
    }
    if not all(v["match"] for v in source_hashes.values()):
        raise RuntimeError("原始来源哈希不一致，拒绝端到端评测")

    subprocess.run([sys.executable, str(ROOT / "data" / "synthetic" / "seed.py")],
                   cwd=str(ROOT), check=True)
    clear_logs()

    kb_import: dict[str, Any] = {}
    if args.side in ("both", "service"):
        # KB 必须由全量 cases 构建：--limit 只截断 API 评测子集，不能覆盖 KB 文件，
        # 否则小样本冒烟会把 kb_service_e2e.json 从 200 行截成 N 行（破坏复算基线）。
        rows = build_kb_rows(service_payload["cases"], manifest, "service")
        kb_service_path = DATA / "kb_service_e2e.json"
        write_json(kb_service_path, {"rows": rows})
        rep = import_rows(rows, side="service", tenant="retail_demo_1",
                          db_path=str(DB_SERVICE), apply=True, mark_real=False)
        kb_import["service"] = {"file": str(kb_service_path.relative_to(ROOT)),
                                "imported": len(rep["map"]), "errors": rep["errors"]}
        if rep["errors"]:
            raise RuntimeError(f"客服 KB 导入失败：{rep['errors'][:2]}")
    if args.side in ("both", "factory"):
        rows = build_kb_rows(factory_payload["cases"], manifest, "factory")
        kb_factory_path = DATA / "kb_factory_e2e.json"
        write_json(kb_factory_path, {"rows": rows})
        rep = import_rows(rows, side="factory", tenant="factory_demo",
                          db_path=str(DB_FACTORY), apply=True, mark_real=False)
        kb_import["factory"] = {"file": str(kb_factory_path.relative_to(ROOT)),
                                "imported": len(rep["map"]), "errors": rep["errors"]}
        if rep["errors"]:
            raise RuntimeError(f"工厂 KB 导入失败：{rep['errors'][:2]}")

    tenants: list[str] = []
    if args.side in ("both", "service"):
        tenants.append("retail_demo_1")
    if args.side in ("both", "factory"):
        tenants.append("factory_demo")
    snapshot = None
    if args.mode == "model":
        snapshot = configure_model_mode(
            tuple(tenants), args.model_base_url, args.model_key_ref,
            args.model_name)
    proc = start_server(args.mode == "model" and args.model_insecure_ssl)
    try:
        service_token, factory_token = login()
        results: dict[str, Any] = {}
        sleep = args.model_sleep if args.mode == "model" else 0.0
        if args.side in ("both", "service"):
            rows, summary = evaluate_side("service", service_cases, service_token,
                                          DB_SERVICE, args.k, model_sleep=sleep)
            results["service"] = {"summary": summary, "results": rows}
            print(f"service: {json.dumps(summary, ensure_ascii=False)}")
        if args.side in ("both", "factory"):
            rows, summary = evaluate_side("factory", factory_cases, factory_token,
                                          DB_FACTORY, args.k, model_sleep=sleep,
                                          api_timeout=args.api_timeout)
            results["factory"] = {"summary": summary, "results": rows}
            print(f"factory: {json.dumps(summary, ensure_ascii=False)}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        restore_model_mode(snapshot)

    runtime_mode = "model" if args.mode == "model" else "rule_stand_in"
    report = {
        "name": "外部公开真实数据端到端评测报告",
        "generated_at": BUILD_DATE,
        "evaluator": "scripts/eval_external_e2e.py",
        "runtime_mode": runtime_mode,
        "judge": "rule_proxy",
        "model_config": {
            "base_url": args.model_base_url,
            "model": args.model_name,
            "api_key_ref": args.model_key_ref,
            "api_key_present": model_key_present,
            "insecure_ssl": bool(args.model_insecure_ssl),
            "request_spacing_seconds": args.model_sleep,
            "tenant_config_restored": snapshot is not None,
        } if args.mode == "model" else None,
        "boundary": [
            ("生成链路经硅基流动 DeepSeek-V4.1-Flash 真模型；非 DeepSeek 官方端点"
             if args.mode == "model" else "生成链路是 demo 规则替身，不冒充真模型"),
            "judge 是 rule_proxy 词级近似，三态判定按 F1 阈值；不冒充 LLM-as-judge 真值",
            "检索查询从题面业务键抽取（订单哈希/商品/批次号），评测侧与生产窄路同口径",
            "KB 与评测题同源行派生，测检索定位与答案抽取，不代表未知事实泛化",
            "公开真实数据派生，不等于线上生产流量",
            "R- 分母独立，不与 S-/G- 混用",
        ],
        "source_hashes": source_hashes,
        "kb_import": kb_import,
        "cases": {"service": len(service_cases), "factory": len(factory_cases)},
        "results": results,
    }
    out_path = Path(args.out)
    write_json(out_path, report)
    try:
        shown = out_path.relative_to(ROOT)
    except ValueError:
        shown = out_path
    print(f"报告已写：{shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
