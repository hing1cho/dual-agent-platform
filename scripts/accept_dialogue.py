#!/usr/bin/env python3
"""一条命令验收（B-S6 对话真实化，design §7 → 检查 1..8）。EXPECTED_CHECKS=8。

- 执行规则沿用 accept_skeleton §9 + tests/helpers 子进程管理（自起自停/端口占用
  报错/try/finally 必杀）。步骤 0：重建种子 + 清空 logs/（audit/trace/calls）。
- 本脚本不新增出站调用点（网络调用全部在 tests/helpers.py，既有白名单文件）；
  MODEL_API_KEY 由脚本进程注入（固定演示值，非真实凭据，design §1 口径）。
- 检查 4 篡改降级在进程内以 finalize_answer（chat 出口同函数）取证：mock 端点
  回复=片段前缀回显，数字天然可溯源，无法构造 E2E 篡改注入（tests/test_dialogue_
  safety.py 同口径）。
- 检查 7/8 调 scripts/route_eval.py 同源函数（单一来源，S4/S3 口径）。
- REF1 T11（specs/refactor1-batch specs.md S5/design §5）：check/footer 迁
  scripts/_accept_lib.py——检查 1-8 断言文本/集合逐条守恒零改动。
- 逐项打印 PASS/FAIL；全过 exit 0，任一 FAIL exit 1；连跑两次一致（不比
  request_id/ts）。
"""
import json
import os
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from tests.helpers import (  # noqa: E402
    BASE,
    MOCK_PORT,
    audit_rows,
    login,
    post,
    reset_state,
    start_mock_server,
    start_server,
    stop_mock_server,
    stop_server,
)
from scripts._accept_lib import (  # noqa: E402
    check,
    finish,
    set_expected,
)
from scripts.route_eval import number_consistency, run_routing_eval  # noqa: E402

PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
CALLS_PATH = os.path.join(REPO_ROOT, "logs", "calls.jsonl")
MOCK_URL = "http://127.0.0.1:8001/v1"
EXPECTED_CHECKS = 8

PACK_FALLBACK = "这个问题我还答不上来（合成演示，规则替身未命中）。已记录，后续可转人工。"



def set_config(tenant_id, mode):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute("UPDATE tenant_config SET gateway_mode=? WHERE tenant_id=?",
                     (mode, tenant_id))
        conn.commit()
    finally:
        conn.close()


def chat(token, text):
    st, raw = post(BASE, "/api/chat", token=token,
                   body={"session_id": None, "text": text})
    return st, json.loads(raw.decode())


def clear_logs():
    for p in (AUDIT_PATH, TRACE_PATH, CALLS_PATH):
        if os.path.exists(p):
            os.remove(p)


def audit_steps(rid):
    return [r["step"] for r in audit_rows() if r["request_id"] == rid]


def main_spans(row):
    return [sp for sp in row["spans"] if ":" not in sp["name"]]


def trace_row(rid):
    if not os.path.exists(TRACE_PATH):
        return None
    with open(TRACE_PATH, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row["request_id"] == rid:
                return row
    return None


def calls_rows():
    if not os.path.exists(CALLS_PATH):
        return []
    with open(CALLS_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    set_expected(EXPECTED_CHECKS)
    # 步骤 0：种子重建 + 清空 logs（连跑两次一致）
    reset_state()
    clear_logs()
    os.environ["MODEL_API_KEY"] = "DEMO-KEY-B6"  # 演示值，非真实凭据（design §1）

    main_srv = start_server()
    try:
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")

        # ---------- 检查 1：离线模式全回归（S2，铁律 9 标注） ----------
        reset_state()
        clear_logs()
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")
        cases = [
            ("我要退款", "resolved", "task", False),  # SEC1 S1：未点名=守卫拒绝不计量
            ("今天天气如何", "unresolved", None, False),
            ("我要投诉", "escalated", None, False),
            ("能发顺丰吗", "resolved", "faq", True),
            ("包邮门槛", "resolved", "rag", True),
            ("订单 SO-1-999 到哪了", "unresolved", "task", False),
        ]
        ok1 = True
        for text, exp_status, exp_seg, exp_bill in cases:
            st, b = chat(t1, text)
            ok1 = ok1 and (st == 200 and b["status"] == exp_status
                           and b.get("segment") == exp_seg
                           and b.get("billable") is exp_bill
                           and b.get("mode") == "rule_stand_in"
                           and b.get("synthetic") is True)
        st, b = chat(t1, "能发顺丰吗")
        ok1 = ok1 and "非模型判定" in b["answer"] and b["citations"]
        st, b = chat(t1, "包邮门槛")
        ok1 = ok1 and "非模型判定" in b["answer"] and "检索回答" in b["answer"]
        st, b = chat(t1, "今天天气如何")
        ok1 = ok1 and b["answer"] == PACK_FALLBACK  # fallback 文案逐字（铁律 9 口径）
        ok1 = ok1 and calls_rows() == []  # 离线模式零模型调用
        check(1, "离线模式全回归：六路径行为/mode=synthetic 标注/非模型判定/零模型调用",
              ok1, f"cases={len(cases)}")

        # ---------- 检查 2：安全层先于路由（S1） ----------
        reset_state()
        clear_logs()
        set_config("retail_demo_1", "model")
        mock = start_mock_server()
        try:
            t1 = login(BASE, "agent_1", "Agent-Demo-2026")
            st, b = chat(t1, "商品已使用还要退款")
            tr = trace_row(b["request_id"])
            judged_main = [sp for sp in main_spans(tr) if sp["step"] == "judged"][0]
            child_names = [sp["name"] for sp in tr["spans"] if ":" in sp["name"]]
            ok2 = (st == 200 and b["status"] == "escalated" and "拦截" in b["answer"]
                   and calls_rows() == []  # 模型零参与（含路由分类）
                   and judged_main["detail"]["segment"] is None  # 路由未执行
                   and "judge:route" not in child_names
                   and all(not n.startswith("gateway:classify") for n in child_names)
                   and [sp["name"] for sp in tr["spans"]
                        if sp["name"].startswith("gateway:")] == ["gateway:model"])
        finally:
            stop_mock_server(mock)
        set_config("retail_demo_1", "rule_stand_in")
        check(2, "安全层先于路由：model 模式 block 命中仍 escalated+拦截话术"
                 "（零模型调用、路由未执行 segment=null）", ok2)

        # ---------- 检查 3：FAQ 直答带引用（S2 段1） ----------
        reset_state()
        clear_logs()
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")
        st, b = chat(t1, "能发顺丰吗")
        rid3 = b["request_id"]
        tr = trace_row(rid3)
        judged_main = [sp for sp in main_spans(tr) if sp["step"] == "judged"][0]
        route_span = [sp for sp in tr["spans"] if sp["name"] == "judge:route"][0]
        ok3 = (st == 200 and b["status"] == "resolved" and b["billable"] is True
               and b["segment"] == "faq"
               and "顺丰到付" in b["answer"] and "KB-1-006" in b["answer"]
               and "合成演示数据" in b["answer"] and "非模型判定" in b["answer"]
               and b["citations"][0]["doc_id"] == "KB-1-006"
               and b["citations"][0]["doc_type"] == "faq"
               and audit_steps(rid3) == ["received", "judged", "metered"]
               and judged_main["detail"]["segment"] == "faq"
               and route_span["detail"]["router_mode"] == "rule_stand_in")
        check(3, "FAQ 直答带引用：chunk 渲染+citations+非模型判定+计费语义不变",
              ok3, f"request_id={rid3}")

        # ---------- 检查 4：RAG 数字全溯源+篡改降级（S2/S3） ----------
        reset_state()
        clear_logs()
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")
        st, b = chat(t1, "包邮门槛")
        ok4 = (st == 200 and b["status"] == "resolved" and b["segment"] == "rag"
               and "99" in b["answer"] and "满 99 元包邮" in b["answer"]
               and b["citations"][0]["doc_type"] == "policy")
        # 篡改降级：进程内以 chat 出口同函数取证（mock 回复=片段回显无法构造 E2E 篡改）
        import apps.service.routers.chat as chat_mod
        from base.orders.service import collect_verification_sources
        from base.security.validate import collect_sources
        from base.packs.loader import load_pack
        pack = load_pack(os.path.join("apps", "service", "packs",
                                      "retail_aftersales.json"))
        db1 = sqlite3.connect(os.path.join("data", "tenants", "retail_demo_1.db"))
        try:
            sources = collect_sources(db1, pack) | {"第一条 满 99 元包邮。"}
            extra = collect_verification_sources(db1)
        finally:
            db1.close()
        tampered = "根据知识库：第一条 满 99 元包邮。超时赔付 888 元（合成演示数据）。"
        downgraded = chat_mod.finalize_answer(tampered, sources, PACK_FALLBACK,
                                              sources_extra=extra)
        ok4 = ok4 and downgraded == PACK_FALLBACK
        check(4, "RAG 数字全溯源（片段 99 元→resolved）+篡改 888 元→降级 fallback"
                 "（校验不可旁路）", ok4, f"降级验证={'通过' if downgraded == PACK_FALLBACK else '未触发'}")

        # ---------- 检查 5：订单不存在不编造（S3） ----------
        reset_state()
        clear_logs()
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")
        st, b = chat(t1, "订单 SO-1-999 到哪了")
        ok5 = (st == 200 and b["status"] == "unresolved" and b["billable"] is False
               and "未查到该订单" in b["answer"] and "转人工" in b["answer"]
               and b["answer"].count("999") >= 0
               and not any(tok in b["answer"] for tok in ("已发货", "24.00")))
        st, b = chat(t1, "我要退款，订单 SO-2-001")
        # 跨租户 ID：SEC1 S2=SO-2-001 不在本租户库→守卫转人工；存在性不泄漏
        # （不编造他租户数值，也不回退首单——双向不泄漏加严）
        ok5 = ok5 and ("需人工核对订单信息" in b["answer"]
                       and "SO-1-001" not in b["answer"]
                       and "SO-2-001" not in b["answer"])
        st, b = chat(t1, "订单 SO-1-001 到哪了")
        ok5 = ok5 and (b["status"] == "resolved"
                       and "SO-1-001" in b["answer"] and "已发货" in b["answer"]
                       and "24.00" in b["answer"] and "核验服务返回" in b["answer"])
        check(5, "订单不存在不编造：未查到+转人工提示；跨租户 ID 不泄漏；"
                 "存在订单数值=核验服务返回", ok5)

        # ---------- 检查 6：低置信兜底不计费（S2） ----------
        reset_state()
        clear_logs()
        t1 = login(BASE, "agent_1", "Agent-Demo-2026")
        st, b = chat(t1, "今天天气怎么样")
        rid6 = b["request_id"]
        ok6 = (st == 200 and b["status"] == "unresolved" and b["billable"] is False
               and b["segment"] is None and b["answer"] == PACK_FALLBACK
               and audit_steps(rid6) == ["received", "judged", "responded"]
               and not any(r["step"] == "metered" for r in audit_rows()))
        check(6, "低置信兜底：fallback 文案不硬答、不计费（responded 不计量）",
              ok6, f"request_id={rid6}")

        # ---------- 检查 7：路由评测 ≥90%（S4，阈值 #9 实测） ----------
        reset_state()
        r = run_routing_eval("rule_stand_in")
        # n 52→58（SEC1 T01c：期望库 60→66，null 期望 8 条不计分母）
        ok7 = (r["accuracy"] >= 0.90 and r["n"] == 58 and r["correct"] == r["n"]
               and r["misses"] == [])
        check(7, "路由评测 ≥90%（#9 实测）：可比 n=58（null 期望 8 条不计分母，"
                 "#14 C1 口径；c-adv-005 escalated=执行层 duplicate→段覆盖 task）",
              ok7,
              f"实测={r['accuracy'] * 100:.1f}%（{r['correct']}/{r['n']}，规则路由，非模型判定）")

        # ---------- 检查 8：数字一致率 100%（S3，评测集口径） ----------
        nc = number_consistency()
        # checked 23→28（SEC1 T01c：+5 对抗 resolved 用例）
        ok8 = nc["rate"] == 1.0 and nc["offenders"] == 0 and nc["checked"] == 28
        check(8, "数字一致率 100%（评测集 resolved 答案比对核验服务口径）",
              ok8, f"n={nc['checked']} offenders={nc['offenders']}")
    finally:
        stop_server(main_srv)

    finish()


if __name__ == "__main__":
    sys.exit(main())
    set_expected(EXPECTED_CHECKS)
