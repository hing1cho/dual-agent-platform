#!/usr/bin/env python3
"""影子模式报告生成器（specs/m4-batch specs.md S3/design §3，tasks T09）。

合成演示数据 · FR-B10 影子模式（幕 9.5 高潮）。回放仿真库（g2 60 条+AI 边缘库）
走完整 chat 链路 dry-run（复用 run_eval 回放形态，起服务经 HTTP；判定经影子租户
shadow_mode=1 天然零计量/零退款执行），产出反事实统计：
- 自动解决率=判定 resolved 占比（分母=判定产出 case 数 n_judged；422/404 特例
  单列不进比率——分母纪律如实，报告载明）；
- 误判率=判定≠期望占比（分母=有期望标注且有判定的 n_compared）；
- 对照正式期办结率=回放前审计 judged 统计（影子租户）；
- 达标建议=自动解决率≥shadow_threshold 且 误判率≤(1-threshold)（阈值=
  tenant_config.shadow_threshold 可配）；
输出 exports/shadow_report_<YYYY-MM-DD>.md（合成标注+分母+机器行
recommendation=promote|hold，供 POST /api/shadow/promote 前置核验）。
回放期间 shadow_mode=1，结束后复原 0（缺省态）；零对外发送=demo 无真实外发
通道+响应标注（诚实矩阵）。本脚本出站仅 127.0.0.1 自起自停（check_network
白名单登记=T14 授权，accept_* 同类先例）。
"""
import argparse
import datetime
import glob
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.run_eval import (AUDIT_PATH, EXPECTED_PATH, LOGIN, SESSIONS_PATH,
                              THREE_EVENT_SOURCES, write_replay_label)  # noqa: E402
from base.workflow.shadow import ensure_shadow_columns  # noqa: E402

PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
AI_EDGE_PATH = os.path.join(REPO_ROOT, "data", "eval", "ai_edge_cases.json")
EXPORTS_DIR = os.path.join(REPO_ROOT, "exports")
TENANT_ADMIN = {"retail_demo_1": "admin_1", "retail_demo_2": "admin_2"}
THREE_STATE = ("resolved", "escalated", "unresolved")
ANNOTATION = "合成演示数据 · 规则替身/模型判定链路 dry-run（影子期零计量零外发）"


def set_shadow_mode(tenant: str, mode: int) -> None:
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        ensure_shadow_columns(conn)
        conn.execute("UPDATE tenant_config SET shadow_mode=? WHERE tenant_id=?",
                     (mode, tenant))
        conn.commit()
    finally:
        conn.close()


def read_threshold(tenant: str) -> float:
    from base.workflow.shadow import shadow_config
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        return shadow_config(conn, tenant)["threshold"]
    finally:
        conn.close()


def formal_stats(audit_path: str, tenant: str) -> dict:
    """回放前正式期统计（审计 judged 行：resolved 数/判定总数）。"""
    resolved = total = 0
    if os.path.exists(audit_path):
        with open(audit_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if (row.get("step") == "judged"
                        and row.get("tenant_id") == tenant):
                    total += 1
                    if row.get("detail", {}).get("status") == "resolved":
                        resolved += 1
    return {"resolved": resolved, "judged_total": total}


def compute_stats(results, formal: dict, threshold: float,
                  source_meta: dict = None) -> dict:
    """反事实统计（纯函数；分母纪律=比率各自带 n，特例单列）。"""
    n_total = len(results)
    judged = [r for r in results if r.get("judged_status") is not None]
    compared = [r for r in judged if r.get("expected_status") in THREE_STATE]
    n_judged, n_compared = len(judged), len(compared)
    resolved_n = sum(1 for r in judged if r["judged_status"] == "resolved")
    mismatch_n = sum(1 for r in compared
                     if r["judged_status"] != r["expected_status"])
    auto_rate = round(resolved_n / n_judged * 100, 1) if n_judged else None
    mismatch_rate = (round(mismatch_n / n_compared * 100, 1)
                     if n_compared else None)
    f_total = formal.get("judged_total") or 0
    formal_rate = (round(formal.get("resolved", 0) / f_total * 100, 1)
                   if f_total else None)
    rec = recommend(auto_rate, mismatch_rate, threshold)
    out = {"n_total": n_total, "n_judged": n_judged,
           "n_compared": n_compared, "resolved_n": resolved_n,
           "mismatch_n": mismatch_n, "auto_resolve_rate": auto_rate,
           "mismatch_rate": mismatch_rate,
           "formal_resolve_rate": formal_rate,
           "formal_n": f_total, "special_cases": n_total - n_judged,
           "threshold": threshold, "recommendation": rec}
    out.update(source_meta or {})
    return out


def recommend(auto_rate, mismatch_rate, threshold: float) -> str:
    """达标判定（双边恰边界含等号）：auto≥threshold 且 mismatch≤1-threshold。

    1e-9 容差=十进制语义边界的二进制浮点漂移补偿（1-0.8=0.1999…96），
    非阈值放宽——判据语义仍为"恰边界含等号"。
    """
    if auto_rate is None or mismatch_rate is None:
        return "hold"
    auto_ok = auto_rate + 1e-9 >= threshold * 100
    mis_ok = mismatch_rate - 1e-9 <= (1 - threshold) * 100
    return "promote" if (auto_ok and mis_ok) else "hold"


def build_report_text(s: dict, tenant: str, threshold: float,
                      generated_at: str, replay_note: str) -> str:
    """报告文本：合成标注首行+分母+机器行（端点前置核验消费）。"""
    fr = ("n/a（正式期无判定记录）" if s["formal_resolve_rate"] is None
          else f"{s['formal_resolve_rate']}%（n={s['formal_n']}）")
    lines = [
        f"# 影子模式反事实报告（{tenant}）｜{ANNOTATION}",
        "",
        f"- 生成时刻：{generated_at}（注入钟口径见脚本参数）",
        f"- tenant_id={tenant}",
        f"- shadow_threshold={threshold}",
        f"- 回放规模：n_total={s['n_total']}"
        f"（判定产出 n_judged={s['n_judged']}，特例单列 special_cases="
        f"{s['special_cases']}——422/404 无判定，不进比率）",
        f"- 可比对（有期望标注且有判定）n_compared={s['n_compared']}",
        f"- 自动解决率=resolved {s['resolved_n']}/{s['n_judged']}"
        f"=auto_resolve_rate={s['auto_resolve_rate']}%",
        f"- 误判率=判定≠期望 {s['mismatch_n']}/{s['n_compared']}"
        f"=mismatch_rate={s['mismatch_rate']}%",
        f"- 对照正式期办结率=formal_resolve_rate={fr}",
        f"- 达标判据=自动解决率≥shadow_threshold 且 误判率≤(1-shadow_threshold)"
        f"（阈值可配，tenant_config.shadow_threshold）",
        f"- recommendation={s['recommendation']}",
        f"- {replay_note}",
        "- 零对外发送=demo 无真实外发通道+响应标注（诚实矩阵，FR-B10）",
        "",
        "## 数据源清单（M4F1 T05，双源预留如实标注——不冒充完整双源）",
        "",
        f"- 仿真库合成（当前唯一数据源）：G2 60 条+AI 边缘 "
        f"{s.get('ai_edge_n', 0)} 条（generator={s.get('generator', 'unknown')}）",
        "- 人工已办结源：**reserved（接入点预留）**——完整双源依赖 labels 批次"
        "（CHANGE-PLAN-REVIEW-2026-11-18-v1 D5 排期），本报告不含人工源数据",
        *(
            [f"- 真模型边缘集：已兑现（D1=A）——generator={s.get('generator', 'unknown')}，"
             f"AI 边缘 {s.get('ai_edge_n', 0)} 条逐条 model/tier/usage【厂商自报】留痕"
             "（旧规则模板集留 raw/）"]
            if str(s.get('generator', '')).startswith('model_generated')
            else ["- 真模型边缘集：D-env 挂起（M4F1 T01 实测 DeepSeek 402 余额不足，"
                  "待 key 恢复后 gen_ai_edge_cases.py --source model 重跑兑现 D1=A）"]
        ),
        "",
        "## 用例级明细（判定≠期望逐条，误判定位）",
        "",
    ]
    return "\n".join(lines) + "\n"


def replay(tenant: str, threshold: float) -> list:
    """全库回放（g2 60+AI 边缘；完整 chat 链路 dry-run，影子租户零计量）。"""
    from scripts.run_eval import api
    admin_user = TENANT_ADMIN[tenant]
    password, _t = LOGIN[admin_user]
    cases = []
    for c in json.load(open(SESSIONS_PATH, encoding="utf-8"))["cases"]:
        exp = json.load(open(EXPECTED_PATH, encoding="utf-8"))["cases"]
        cases.append({"case_id": c["case_id"], "text": c["text"],
                      "expected_status": exp[c["case_id"]].get("expected_status")})
    if os.path.exists(AI_EDGE_PATH):
        for c in json.load(open(AI_EDGE_PATH, encoding="utf-8"))["cases"]:
            cases.append({"case_id": c["case_id"], "text": c["text"],
                          "expected_status": c.get("expected_status")})
    # 端口探针（SO_REUSEADDR 与 uvicorn 绑定条件一致，0005）
    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", 8000))
    except OSError:
        raise SystemExit("端口 8000 被占用，请释放后重跑（排他会话纪律）")
    finally:
        probe.close()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", "8000"],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    results = []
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
            raise SystemExit("FAIL 服务 10 秒内未就绪")
        st, body = api("/api/auth/login",
                       {"username": admin_user, "password": password})
        if st != 200 or "token" not in body:
            raise SystemExit(f"FAIL 登录 {admin_user}")
        token = body["token"]
        for c in cases:
            st, body = api("/api/chat", {"session_id": None, "text": c["text"]},
                           token=token)
            judged = body.get("status") if (st == 200 and isinstance(body, dict)
                                            and "error" not in body) else None
            results.append({"case_id": c["case_id"], "http_status": st,
                            "judged_status": judged,
                            "expected_status": c["expected_status"]})
            # REF1 T02 重放回写（specs/refactor1-batch design §1 消费侧扩展，
            # tasks T02）：三类事件处写 labels(synthetic=1)——影子 dry-run 的
            # 真值留痕（回放行 synthetic=1，labeler 区分回放器；走 run_eval
            # 同一 write_replay_label 单一出口）；回写失败 fail closed。
            if judged in THREE_EVENT_SOURCES:
                rid_ev = body.get("request_id")
                if not rid_ev:
                    raise SystemExit(f"FAIL labels 重放回写缺 request_id "
                                     f"case_id={c['case_id']}（真值必须可溯源）")
                try:
                    write_replay_label(tenant, rid_ev, judged,
                                       labeler="replay:shadow_report")
                except Exception as e:  # noqa: BLE001 —— 真值回写失败不静默
                    raise SystemExit(f"FAIL labels 重放回写失败 "
                                     f"case_id={c['case_id']}: {e}")
            if st == 200 and body.get("shadow") is not True:
                raise SystemExit(f"FAIL 影子标注缺失 case_id={c['case_id']}"
                                 "（回放必须走影子租户 dry-run）")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    return results


def source_meta() -> dict:
    """数据源清单元数据（M4F1 T05 双源预留：当前=仿真库合成，如实标注）。"""
    meta = {"ai_edge_n": 0, "generator": "unknown"}
    if os.path.exists(AI_EDGE_PATH):
        edge = json.load(open(AI_EDGE_PATH, encoding="utf-8"))
        meta["ai_edge_n"] = len(edge.get("cases") or [])
        meta["generator"] = str(edge.get("generator") or "unknown")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description="影子模式反事实报告生成器")
    parser.add_argument("--tenant", default="retail_demo_2",
                        choices=sorted(TENANT_ADMIN))
    parser.add_argument("--threshold", type=float, default=None,
                        help="覆盖 tenant_config.shadow_threshold（可配口径）")
    args = parser.parse_args()
    tenant = args.tenant
    threshold = args.threshold if args.threshold is not None \
        else read_threshold(tenant)
    set_shadow_mode(tenant, 1)
    try:
        formal = formal_stats(AUDIT_PATH, tenant)
        results = replay(tenant, threshold)
    finally:
        set_shadow_mode(tenant, 0)  # 复原缺省态（回放零计量由影子租户保证）
    s = compute_stats(results, formal, threshold, source_meta())
    mismatches = [r for r in results
                  if r.get("judged_status") is not None
                  and r.get("expected_status") in THREE_STATE
                  and r["judged_status"] != r["expected_status"]]
    text = build_report_text(s, tenant, threshold,
                             datetime.datetime.now().isoformat(timespec="seconds"),
                             "回放期间 shadow_mode=1（零计量+零退款执行），"
                             "结束后复原 0（缺省态）")
    if mismatches:
        text += "\n".join(f"- case_id={r['case_id']} 期望={r['expected_status']} "
                          f"判定={r['judged_status']}" for r in mismatches) + "\n"
    else:
        text += "-（判定≠期望：0 条）\n"
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    path = os.path.join(EXPORTS_DIR,
                        f"shadow_report_{datetime.date.today().isoformat()}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"合成演示数据影子报告已导出：{path}")
    print(f"自动解决率={s['auto_resolve_rate']}%（n={s['n_judged']}） "
          f"误判率={s['mismatch_rate']}%（n={s['n_compared']}） "
          f"recommendation={s['recommendation']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
