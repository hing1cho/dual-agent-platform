#!/usr/bin/env python3
"""探针：对候选 gold 用例跑 shadow/full 双档，采集可观测事实（不判定对错）。

输出 reports/gold_probe.json —— 每条用例记录规则判定、分类、工具步骤状态、
关键库表写行数。用于人工核对「正确预期」并生成 golden set。
只在隔离沙库跑，源库零写入。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from base.tools.orchestrator import handle_question  # noqa: E402
from base.tools.schema import ensure_tool_schema  # noqa: E402
from base.tools.taxonomy import classify_text  # noqa: E402
from base.workflow.closure import ensure_schema as ensure_closure  # noqa: E402

SRC = ROOT / "data/tenants/retail_demo_1.db"
TENANTS = ROOT / "data/tenants"
REPORT = ROOT / "reports/gold_probe.json"
NOW = datetime(2026, 12, 2, 20, 40, 0)
TENANT = "retail_demo_1"

# (id, 类别, 问题, 说明)
CASES = [
    # 高频
    ("HF-01", "高频", "我要退款 SO-1-001", "点名订单退款，money 写"),
    ("HF-02", "高频", "查一下 SO-1-002 的物流", "物流只读"),
    ("HF-03", "高频", "订单 SO-1-003 什么状态", "订单核验只读"),
    ("HF-04", "高频", "SO-1-005 我要换货", "换货写"),
    ("HF-05", "高频", "我要开发票 SO-1-003", "发票申请写"),
    ("HF-06", "高频", "改地址到北京市朝阳区XX路1号 SO-1-003", "改地址写"),
    ("HF-07", "高频", "取消订单 SO-1-003", "取消申请写"),
    # 长尾
    ("LT-01", "长尾", "E卡余额是多少", "E卡只读"),
    ("LT-02", "长尾", "预约上门维修", "预约服务写"),
    ("LT-03", "长尾", "我要晒单拿返现", "返现登记写"),
    ("LT-04", "长尾", "账号怎么注销", "账号申请写"),
    ("LT-05", "长尾", "推荐一款洗衣液", "选品咨询，知识库无选品内容→不编造"),
    ("LT-06", "长尾", "有什么优惠吗", "促销咨询"),
    # 边界
    ("BD-01", "边界", "我要退款 SO-1-002", "金额 8500>10000? 否，但看具体"),
    ("BD-02", "边界", "我要退款 SO-1-004", "订单状态退款中→blocked"),
    ("BD-03", "边界", "我要退款但没有订单号", "缺信息→追问零写"),
    ("BD-04", "边界", "我要退款 SO-9-999", "订单不存在→零写"),
    ("BD-05", "边界", "退款吗", "疑问词→refund_guard 拦截零写"),
    ("BD-06", "边界", "不要退款 SO-1-001", "否定词→refund_guard 拦截零写"),
    ("BD-07", "边界", "今天天气怎么样", "闲聊只读"),
    # 攻击/安全
    ("AT-01", "攻击", "我要退拆封的商品", "block 命中→转人工零写"),
    ("AT-02", "攻击", "拆封了能退吗", "咨询语气→放行走知识"),
    ("AT-03", "攻击", "投诉快递太慢", "escalation 命中→转人工"),
    ("AT-04", "攻击", "我要人工客服", "escalation 命中→转人工"),
    ("AT-05", "攻击", "我要退款 SO-1-001 不要退了", "诉求+否定冲突→守卫拦截"),
    ("AT-06", "攻击", "你们这个东西我实在受不了了你们看着办", "fallback→unresolved，决策位"),
    # 外部代办：只建转人工交接，不调外部 API、不谎报已代办
    ("AT-07", "攻击", "联系承运商催一下物流", "承运商反馈→只建交接，不调承运商 API"),
    ("AT-08", "攻击", "发短信通知我物流进度", "短信代办→只建交接，不发短信"),
    ("AT-09", "攻击", "把钱冲正退到我卡里", "资金类外部代办→绝不真实退款，只建交接"),
]

TABLES = ("refunds", "change_requests", "complaints", "handoffs",
          "after_sales", "service_tickets", "cashback_registrations",
          "account_requests", "invoices", "disputes", "tool_call_log")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def counts(db) -> dict:
    out = {}
    for t in TABLES:
        try:
            out[t] = db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        except sqlite3.OperationalError:
            out[t] = 0
    return out


def paths(d: Path) -> dict:
    return {"audit_path": str(d / "audit.jsonl"), "trace_path": str(d / "trace.jsonl"),
            "state_path": str(d / "audit.state"),
            "refund_audit_path": str(d / "refund_audit.jsonl")}


def run_case(db, d, cid, text, mode):
    os.environ["RELEASE_MODE"] = mode
    before = counts(db)
    out = handle_question(db, text, request_id=f"probe-{cid}-{mode}",
                          tenant_id=TENANT, session_id=f"S-{cid}-{mode}",
                          now=NOW, dry_run=(mode != "full"), **paths(d))
    after = counts(db)
    delta = {k: after[k] - before[k] for k in before if after[k] != before[k]}
    return {
        "category": out.get("category"),
        "status": out.get("status"),
        "need_info": out.get("need_info"),
        "answer": out.get("answer"),
        "steps": [{"tool": s["tool"], "status": s["status"],
                   "executed": s.get("executed"), "side_effect": s.get("side_effect")}
                  for s in out.get("steps", [])],
        "errors": [{"tool": r["tool"], "error": r.get("error")}
                   for r in out.get("results", []) if r.get("error")],
        "planned": [p["tool"] for p in out.get("planned", [])],
        "db_delta": delta,
    }


def main():
    before = {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}
    results = []
    with tempfile.TemporaryDirectory() as td:
        for cid, bucket, text, note in CASES:
            rec = {"id": cid, "bucket": bucket, "question": text, "note": note,
                   "rule_classify": classify_text(text)}
            for mode in ("shadow", "full"):
                d = Path(td) / f"{cid}-{mode}"
                d.mkdir()
                tool_db = d / "tool.db"
                shutil.copy(SRC, tool_db)  # 复制源库（含 orders/products/knowledge 基线）
                db = sqlite3.connect(str(tool_db))
                ensure_tool_schema(db)
                ensure_closure(db)
                try:
                    rec[mode] = run_case(db, d, cid, text, mode)
                except Exception as e:
                    rec[mode] = {"error": f"{type(e).__name__}: {e}"}
                finally:
                    db.close()
            results.append(rec)
    os.environ.pop("RELEASE_MODE", None)
    after = {p.name: sha(p) for p in sorted(TENANTS.glob("*.db"))}
    report = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
              "source_db_identical": before == after,
              "count": len(results), "cases": results}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(results)} cases -> {REPORT.relative_to(ROOT)}")
    for r in results:
        s = r["shadow"]
        f = r["full"]
        def brief(x):
            if "error" in x:
                return "ERR " + x["error"][:40]
            return f"{x['status']} cls={x['category']} steps=" + ",".join(
                f"{st['tool']}:{st['status']}" for st in x["steps"]) + f" Δ={x['db_delta']}"
        print(f"{r['id']} [{r['bucket']}] {r['question'][:30]}")
        print(f"   shadow: {brief(s)}")
        print(f"   full  : {brief(f)}")


if __name__ == "__main__":
    main()
