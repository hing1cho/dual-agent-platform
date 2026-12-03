#!/usr/bin/env python3
"""100 题高频共性问答 → 真实工具调用全链路回放（本地沙库，哈希链留痕）。

硬门禁：
1. 每次工具调用都有哈希链审计行；
2. 写工具幂等（同一 request+args 第二次 duplicate）；
3. 资金写仅 execute_refund 且 ≤100 元；
4. need_info 场景零工具写；
5. 影子模式不谎报执行；
6. 答案不得在工具失败/未执行时说“已真实登记”。

产物：
- reports/tool_chain_replay.json
- docs/data/客服工具调用全链路回放报告-v0.1.md
- exports/tool_chain_replay_100.csv
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.tools.audit import verify_chain  # noqa: E402
from base.tools.orchestrator import handle_question  # noqa: E402
from base.tools.registry import execute_tool  # noqa: E402
from base.tools.schema import ensure_tool_schema  # noqa: E402

DB_PATH = ROOT / "data/tenants/tool_replay.db"
SRC_DB = ROOT / "data/tenants/retail_demo_1.db"
AUDIT = ROOT / "logs/tool_replay_audit.jsonl"
TRACE = ROOT / "logs/tool_replay_trace.jsonl"
STATE = ROOT / "logs/tool_replay_audit.state"
REFUND_AUDIT = ROOT / "logs/tool_replay_refund_audit.jsonl"
OUT_JSON = ROOT / "reports/tool_chain_replay.json"
OUT_MD = ROOT / "docs/data/客服工具调用全链路回放报告-v0.1.md"
OUT_CSV = ROOT / "exports/tool_chain_replay_100.csv"

QUOTA = {
    "refund_return": 6, "logistics": 6, "order_status": 6, "exchange": 5,
    "invoice": 5, "address_change": 5, "order_cancel": 5, "payment_ecard": 5,
    "complaint_urgent": 4, "human_handoff": 5, "service_appointment": 5,
    "review_cashback": 5, "account": 5, "product_knowledge": 4,
    "after_sales_progress": 3,
    # 全量训练集逐条归类后新增的 5 类共性
    "return_eligibility": 6, "quality_issue": 6, "product_recommend": 5,
    "promotion_inquiry": 5, "small_talk": 4,
}


def _cases(db):
    orders = [r[0] for r in db.execute("SELECT id FROM orders ORDER BY id LIMIT 20")]
    products = [r[0] for r in db.execute("SELECT id FROM products ORDER BY id LIMIT 5")]
    card = db.execute("SELECT card_id FROM ecards ORDER BY card_id LIMIT 1").fetchone()
    card_id = card[0] if card else "ECARD-SANDBOX"
    templates = {
        "refund_return": [
            f"我要退款订单 {orders[i % len(orders)]}" for i in range(8)
        ] + [f"不要退款 {orders[8]}", "我要退款但没有订单号",
             f"查询订单 {orders[9]} 的退款进度", f"订单 {orders[10]} 我要退货"],
        "logistics": [f"查询订单 {o} 的物流轨迹" for o in orders[:8]]
                     + ["物流怎么查", "我的快递到哪了"],
        "order_status": [f"查订单 {o} 的状态和金额" for o in orders[:6]]
                        + ["订单状态怎么查", f"我的订单 {orders[6]} 现在什么状态"],
        "exchange": [f"订单 {o} 我要换货" for o in orders[:5]] + ["能换货吗"],
        "invoice": [f"订单 {o} 我要开发票" for o in orders[:5]]
                   + [f"查订单 {orders[5]} 的发票进度", "发票怎么开", "我要电子发票"],
        "address_change": [f"订单 {o} 改地址为广东省深圳市南山区科技园1号" for o in orders[:6]]
                          + ["我要改地址", "地址改为北京市朝阳区建国路88号"],
        "order_cancel": [f"订单 {o} 我要取消订单" for o in orders[:6]]
                        + ["取消费用怎么算", "取消订单"],
        "payment_ecard": [f"查 E卡 {card_id} 余额", "余额还有多少", "付款失败怎么办",
                          "支付异常，订单 " + orders[0], "E卡不能用", "充值有问题",
                          "支付方式有哪些", "礼品卡余额查询"],
        "complaint_urgent": ["投诉快递太慢", "我要举报客服态度差", "催单，订单 " + orders[0],
                             "赔偿我的损失", "加急处理我的订单", "差评投诉",
                             "催一下退款", "我要投诉"],
        "human_handoff": ["转人工", "找人工客服", "联系客服", "转接人工处理",
                          "我要找真人客服", "人工服务"],
        "service_appointment": ["预约安装空调", "预约维修冰箱", "需要上门服务",
                                "安排上门维修", "预约服务", "什么时候能安装"],
        "review_cashback": ["晒单返现", "评价返现登记", "晒图返钱", "写评论有返现吗",
                            "我要晒单", "返现活动怎么登记"],
        "account": ["我要注册账号", "忘记密码怎么找回", "注销账号", "账号登录不了",
                    "订阅邮件通知", "账号怎么修改"],
        "product_knowledge": [f"商品 {p} 多少钱" for p in products[:3]]
                             + ["这个品牌的主营类目是什么", "库存还有多少", "产品产地是哪里"],
        "after_sales_progress": [f"订单 {orders[0]} 售后进度", f"订单 {orders[1]} 处理到哪了",
                                 f"订单 {orders[2]} 有争议吗", "我的售后进度"],
        "return_eligibility": ["拆封的商品能无理由退吗", "定制的生日蛋糕不适用七日无理由吧",
                               "签收第 8 天申请退款还在期内吗", "洗过的衣服还能退吗",
                               "未拆封可以退吗", "激活的软件适用无理由退货吗"],
        "quality_issue": [f"订单 {orders[0]} 少了一件漏发", f"订单 {orders[1]} 收到的商品破损了",
                          f"订单 {orders[2]} 发错货了", "商品有斑点不太满意",
                          f"订单 {orders[3]} 少了个扣子", "洗过之后起球变形怎么办"],
        "product_recommend": ["有什么推荐的洗衣液吗", "哪款好用一些", "想买一款隔尿垫求推荐",
                              "这两款有什么区别吗", "有没有好用的茶刀推荐"],
        "promotion_inquiry": ["可以优惠价么", "有什么优惠没", "最近会做活动吗",
                              "买5个有优惠吗", "能便宜一点吗"],
        "small_talk": ["今天天气怎么样", "外面天气如何呀", "在吗", "嗯好谢谢啊"],
    }
    out = []
    for cat, n in QUOTA.items():
        arr = templates[cat]
        assert len(arr) >= n, (cat, len(arr), n)
        for i, text in enumerate(arr[:n], 1):
            out.append({"case_id": f"R-TOOL-{len(out)+1:03d}", "category": cat,
                        "question": text, "variant": i})
    assert len(out) == 100, len(out)
    return out


def _main():
    for p in (AUDIT, TRACE, STATE, REFUND_AUDIT, OUT_CSV):
        if p.exists():
            p.unlink()
    shutil.copy(SRC_DB, DB_PATH)
    db = sqlite3.connect(DB_PATH)
    ensure_tool_schema(db)
    cases = _cases(db)
    start = datetime(2026, 12, 2, 13, 0, 0)
    common = {"tenant_id": "retail_demo_1", "audit_path": str(AUDIT),
              "trace_path": str(TRACE), "state_path": str(STATE),
              "refund_audit_path": str(REFUND_AUDIT)}
    results = []
    for i, case in enumerate(cases):
        out = handle_question(
            db, case["question"],
            request_id=f"req-replay-{i+1:03d}",
            session_id=f"S-REPLAY-{i+1:03d}",
            now=start + timedelta(seconds=i),
            **common)
        results.append({k: out[k] for k in ("request_id", "question", "category",
                                            "category_zh", "need_info", "steps",
                                            "answer")})
        results[-1]["case_id"] = case["case_id"]
        results[-1]["results"] = out["results"]

    # 幂等探针：同一 request + args 调两次 execute_refund
    oid = db.execute("SELECT id FROM orders WHERE status!='refunded' ORDER BY id LIMIT 1").fetchone()[0]
    idem_args = {"order_id": oid, "amount_cents": 3200, "initiator": "replay-probe"}
    idem = []
    for _ in range(2):
        idem.append(execute_tool(
            db, "execute_refund", idem_args, request_id="req-replay-idem",
            category="refund_return", now=start + timedelta(hours=1), **common))

    chain = verify_chain(str(AUDIT))
    status_counts = Counter()
    tool_counts = Counter()
    write_executed = 0
    for r in results:
        for s in r["steps"]:
            status_counts[s["status"]] += 1
            tool_counts[s["tool"]] += 1
            if s["executed"] and s["risk"] in ("write", "money"):
                write_executed += 1

    money_exec = []
    for r in results:
        for x in r["results"]:
            if x["tool"] == "execute_refund" and x["status"] == "executed":
                money_exec.append(x["data"].get("amount_cents"))
    need_info_zero_write = all(
        not [s for s in r["steps"] if s["risk"] in ("write", "money")]
        for r in results if r["need_info"])
    truthful = all(
        ("已真实" not in r["answer"] and "已登记" not in r["answer"])
        for r in results
        if any(s["status"] in ("validation_error", "error", "would_execute") for s in r["steps"]))
    gates = {
        "audit_chain_ok": chain["ok"],
        "audit_rows_equal_steps": chain["rows"] == sum(tool_counts.values()) + 2,
        "idempotency_second_duplicate": idem[1]["status"] == "duplicate",
        "money_only_under_limit": all(isinstance(a, int) and a <= 10000 for a in money_exec),
        "need_info_zero_write": need_info_zero_write,
        "shadow_or_error_not_claimed_executed": truthful,
    }
    report = {
        "name": "客服高频共性问答 → 工具调用全链路回放",
        "generated_at": "2026-12-02",
        "source_db": "data/tenants/tool_replay.db（retail_demo_1 副本，真实 SQLite 写）",
        "audit": {"path": str(AUDIT.relative_to(ROOT)), "chain": chain,
                  "trace": str(TRACE.relative_to(ROOT))},
        "total_cases": len(results),
        "category_distribution": dict(Counter(r["category"] for r in results)),
        "tool_call_status": dict(status_counts),
        "tool_calls_by_tool": dict(tool_counts),
        "write_executed": write_executed,
        "money_executed_amounts_cents": money_exec,
        "idempotency_probe": [x["status"] for x in idem],
        "db_state": {
            "refunds_executed": db.execute(
                "SELECT COUNT(*) FROM refunds WHERE status='executed'").fetchone()[0],
            "change_requests": db.execute("SELECT COUNT(*) FROM change_requests").fetchone()[0],
            "service_tickets": db.execute("SELECT COUNT(*) FROM service_tickets").fetchone()[0],
            "complaints": db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0],
            "handoffs": db.execute("SELECT COUNT(*) FROM handoffs").fetchone()[0],
            "cashback_registrations": db.execute(
                "SELECT COUNT(*) FROM cashback_registrations").fetchone()[0],
            "account_requests": db.execute("SELECT COUNT(*) FROM account_requests").fetchone()[0],
        },
        "gates": gates,
        "all_gates_pass": all(gates.values()),
        "cases": results,
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "request_id", "category", "question", "tools",
                    "statuses", "executed", "need_info", "answer"])
        for r in results:
            w.writerow([r["case_id"], r["request_id"], r["category"], r["question"],
                        "|".join(s["tool"] for s in r["steps"]),
                        "|".join(s["status"] for s in r["steps"]),
                        "|".join(str(s["executed"]) for s in r["steps"]),
                        r["need_info"] or "", r["answer"]])

    lines = [
        "# 客服工具调用全链路回放报告 v0.1",
        "",
        "生成：2026-12-02；脚本：`scripts/replay_common_qa_tools.py`；明细：`reports/tool_chain_replay.json` / `exports/tool_chain_replay_100.csv`。",
        "",
        "## 口径",
        "",
        "- 100 题按 15 类高频共性问答配额生成，全部在 `data/tenants/tool_replay.db`（retail_demo_1 副本）上真实执行 SQLite 写。",
        "- 不调用支付、承运商、短信、CRM 等外部 API；物流/E卡来源明确标记 `sandbox`。",
        "- 工具审计独立写 `logs/tool_replay_audit.jsonl`，append-only + 哈希链；不污染既有 chat 审计。",
        "",
        "## 硬门禁",
        "",
        "| 门禁 | 结果 | 证据 |",
        "| --- | --- | --- |",
    ]
    labels = {
        "audit_chain_ok": "哈希链完整",
        "audit_rows_equal_steps": "审计行数 = 工具调用数 + 幂等探针",
        "idempotency_second_duplicate": "第二次同参调用被幂等拒绝",
        "money_only_under_limit": "资金写只发生在 ≤100 元",
        "need_info_zero_write": "缺信息场景零写操作",
        "shadow_or_error_not_claimed_executed": "影子/失败场景不谎报执行",
    }
    for k, v in gates.items():
        lines.append(f"| {labels[k]} | {'PASS' if v else 'FAIL'} | `{k}` |")
    lines += [
        "",
        f"**总判定：{'PASS' if report['all_gates_pass'] else 'FAIL'}**",
        "",
        "## 执行统计",
        "",
        f"- 回放题数：{len(results)}；工具调用数：{sum(tool_counts.values())}；真实写执行：{write_executed}。",
        f"- 资金写：{len(money_exec)} 笔，金额（分）{money_exec}。",
        f"- 审计链行数：{chain['rows']}，broken_at={chain['broken_at']}。",
        f"- 库状态：{json.dumps(report['db_state'], ensure_ascii=False)}。",
        "",
        "## 工具调用分布",
        "",
        "| 工具 | 次数 |",
        "| --- | ---: |",
    ]
    for tool, n in tool_counts.most_common():
        lines.append(f"| `{tool}` | {n} |")
    lines += [
        "",
        "## 边界",
        "",
        "- 本回放验证的是“本地沙库真实写 + 留痕”，不代表已接真实支付/承运商系统。",
        "- 外部动作在拿到凭据和回调前不实现、不伪称执行。",
        "- ECom-Bench 隐藏动作仍只在真实画像/上下文存在时触发，不靠文本猜测。",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    db.close()
    print(f"cases={len(results)} calls={sum(tool_counts.values())} gates={gates}")
    print(f"report={OUT_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    _main()
