#!/usr/bin/env python3
"""一条命令验收（B-S10 计费，specs/m4-batch specs.md S1 → 检查 1..9）。EXPECTED_CHECKS=9。

- 检查 1-2 委托 TDD 测试文件（BE- ID/迁移/防刷/24h 边界/重算器四态——测试即规格
  符合性单一来源，同 accept_closure 家族口径）；
- 检查 3 可计费对账误差 0（runtime 种子注入 matured/pending/回滚/shadow 四态，
  billable_count vs 计量表认账行数亲算）；
- 检查 4-7 runtime 端点级（对账单 200/四态/跨租户 404 归一逐字节/阶梯计价复算/
  防刷 UNIQUE/影子期免费）；
- 检查 9 零系统取时 grep（workflow/orders/eval/billing 四业务目录，含 billing=审计
  指令口径独立复扫）；
- 端口净态守护（accept_skeleton §9 同口径）；仅标准库；全过 exit 0。
"""
import glob
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import datetime

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import (  # noqa: E402
    check,
    finish,
    port_guard,
    reset_state,
    run_pytest,
    set_expected,
)

EXPECTED_CHECKS = 9
TENANT1 = "retail_demo_1"
TENANT2 = "retail_demo_2"





def main():
    set_expected(EXPECTED_CHECKS)
    # 固定钟注入（design §10 契约 §3）：脚本内种子与查询锚定 2026-11；
    # 服务端审计时钟收拢到 base.clock，子进程继承本进程 env 后取同一固定时刻，
    # 避免跨月后 chat 计量行落入下月窗口被对账单过滤。
    os.environ["CLOCK_SOURCE"] = "fixed"
    os.environ["CLOCK_FIXED_TS"] = "2026-11-18T12:00:00"
    # 步骤 0：净态守护（端口占用直接报错，不换端口；lib port_guard）
    port_guard(8000, 8001)

    ok, tail = run_pytest("tests/test_billing.py", "tests/test_billing_statement.py")
    check(1, "BE- ID/迁移幂等/防刷 UNIQUE/对账单四态/阶梯计价（TDD 判据层）", ok, tail)

    ok, tail = run_pytest("tests/test_clock.py", "-k", "billable or fixed")
    check(2, "24h 窗边界注入 now（23h59m59s/24h00m00s 严格 ≥）+固定钟跨日期边界", ok, tail)

    # 检查 3：可计费对账误差 0（纯函数×runtime 种子四态亲算）
    reset_state()
    from apps.service.recompute import billable_count
    audit = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
    db_path = os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT1}.db")
    now = datetime.datetime(2026, 11, 18, 12, 0, 0)
    old = (now - datetime.timedelta(hours=36)).isoformat(timespec="seconds")
    fresh = (now - datetime.timedelta(hours=16)).isoformat(timespec="seconds")
    rows = []
    for rid, ts in (("req-ab-mat", old), ("req-ab-pend", fresh),
                    ("req-ab-rb", old)):
        rows += [{"ts": ts, "request_id": rid, "tenant_id": TENANT1,
                  "session_id": "s", "step": "judged",
                  "detail": {"status": "resolved", "intent": "refund"}},
                 {"ts": ts, "request_id": rid, "tenant_id": TENANT1,
                  "session_id": "s", "step": "metered",
                  "detail": {"event_type": "resolution"}}]
    rows += [{"ts": old, "request_id": "req-ab-sh", "tenant_id": TENANT1,
              "session_id": "s", "step": "judged",
              "detail": {"status": "resolved", "intent": "faq"}},
             {"ts": old, "request_id": "req-ab-sh", "tenant_id": TENANT1,
              "session_id": "s", "step": "responded",
              "detail": {"status": "resolved"}}]  # 影子：无 metered 行
    with open(audit, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    db = sqlite3.connect(db_path)
    try:
        from base.billing.meter import ensure_schema as _mens
        _mens(db)
        for rid, created in (("req-ab-mat", old), ("req-ab-pend", fresh)):
            db.execute("INSERT INTO billable_events(request_id, session_id,"
                       " event_type, created_at, billing_id)"
                       " VALUES(?, 's', 'resolution', ?, ?)",
                       (rid, created, f"BE-{rid[-8:]}"))
        # req-ab-rb 表行已被重开回滚删除（行删除口径）；req-ab-sh 影子零计量
        db.commit()
        recounted = billable_count(audit, TENANT1, now, reopen_rolled_back={"req-ab-rb"})
        admitted = db.execute("SELECT COUNT(*) FROM billable_events WHERE created_at<=?",
                              ((now - datetime.timedelta(hours=24))
                               .isoformat(timespec="seconds"),)).fetchone()[0]
    finally:
        db.close()
    check(3, "可计费数（重算，24h 窗注入）==计量表认账行数 误差 0"
             "（matured/pending/rolled_back/shadow 四态）",
          recounted == 1 and admitted == 1 and recounted == admitted,
          f"recount={recounted} admitted={admitted}")

    # 检查 4-7：端点级 runtime（自起自停）
    from tests.helpers import (BASE, http, jbody, login, post,
                               start_server, stop_server)
    reset_state()
    proc = start_server()
    try:
        token = login(BASE, "admin_1", "Admin-Demo-2026")
        st, raw = post(BASE, "/api/chat", token=token,
                       body={"session_id": None,
                             "text": "我要退款 订单 SO-1-001"})
        # SEC1 S2=点名订单（未点名=守卫拒绝无计量，pending 条目不存在）
        rid_chat = jbody(raw)["request_id"]
        assert st == 200 and jbody(raw)["status"] == "resolved"
        # 注入一条 matured+disputes 关联
        # 时间锚定（跨月稳定）：与脚本内其它种子（2026-11-18）同月；
        # 原 datetime.now() 在跨月后使 -36h 的 disputed 行落入上月窗口被过滤。
        now_rt = datetime.datetime(2026, 11, 18, 12, 0, 0)
        created = (now_rt - datetime.timedelta(hours=36)).isoformat(timespec="seconds")
        db = sqlite3.connect(db_path)
        try:
            from base.workflow.closure import ensure_schema as _ens
            _ens(db)
            db.execute("INSERT INTO billable_events(request_id, session_id,"
                       " event_type, created_at, billing_id)"
                       " VALUES('req-ab-mat-2', 'sess-ab', 'resolution', ?,"
                       " 'BE-abmat0001')", (created,))
            db.execute("INSERT INTO disputes(id, request_id, reason, created_at)"
                       " VALUES('D-AB-1', 'req-ab-mat-2', '判定争议（合成演示数据）', ?)",
                       (created,))
            db.commit()
        finally:
            db.close()
        with open(audit, "a", encoding="utf-8") as f:
            for step, detail in (("judged", {"status": "resolved", "intent": "refund"}),
                                 ("metered", {"event_type": "resolution"})):
                f.write(json.dumps({"ts": created, "request_id": "req-ab-mat-2",
                                    "tenant_id": TENANT1, "session_id": "sess-ab",
                                    "step": step, "detail": detail},
                                   ensure_ascii=False) + "\n")
        st_s, raw_s = http(BASE, "/api/billing/statement?month="
                           f"{now_rt.strftime('%Y-%m')}", token=token)
        stmt = raw_s.decode("utf-8") if st_s == 200 else ""
        # 阶梯计价复算：缺省单档 99 分 × billable 1（chat 条目 pending 不计、disputed 不计入结算）
        ok4 = (st_s == 200 and "合成演示数据" in stmt
               and "billing_id,session_id,request_id,judged_ts,metered_created_at,ack_at_24h,status" in stmt
               and rid_chat in stmt and "pending_24h" in stmt
               and "disputed" in stmt and "section=disputes" in stmt
               and "影子期免费" in stmt)
        check(4, "对账单端点：CSV 逐条+四态+disputes 关联+影子期说明行", ok4)
        # 阶梯计价汇总复算：runtime 全 pending/disputed → 结算=0（disputed 暂不
        # 计入结算 PRD §10②；chat 条目未到期=pending 不计）——四态计数逐项断言
        ok5 = ("billable,0" in stmt and "disputed,1" in stmt
               and "pending_24h,1" in stmt and "total_cents,0" in stmt)
        check(5, "阶梯计价汇总：disputed 暂不计入结算（PRD §10②）+未到期 pending "
                 "不计 → 结算=0（四态计数逐项）", ok5)
        # 跨租户 404 归一逐字节
        norm = lambda b: re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', b)
        st_a, raw_a = http(BASE, f"/api/billing/statement?month=2026-11"
                           f"&tenant_id={TENANT2}", token=token)
        st_b, raw_b = http(BASE, "/api/billing/statement?month=2026-11"
                           "&tenant_id=no_such_t", token=token)
        check(6, "对账单跨租户 404 存在性不泄漏（归一 request_id 逐字节一致）",
              st_a == 404 and st_b == 404 and norm(raw_a) == norm(raw_b))
        # 防刷 runtime：同 request 双计量→UNIQUE 拦截
        db = sqlite3.connect(db_path)
        try:
            from base.billing.meter import ensure_schema as _m2
            _m2(db)
            try:
                db.execute("INSERT INTO billable_events(request_id, session_id,"
                           " event_type, created_at, billing_id)"
                           " VALUES('req-ab-dup', 's', 'resolution', ?, 'BE-dup1')",
                           (created,))
                db.execute("INSERT INTO billable_events(request_id, session_id,"
                           " event_type, created_at, billing_id)"
                           " VALUES('req-ab-dup', 's', 'resolution', ?, 'BE-dup2')",
                           (created,))
                dup_blocked = False
            except sqlite3.IntegrityError:
                dup_blocked = True
        finally:
            db.close()
        check(7, "防刷：同 request 重复计量 UNIQUE 拦截（runtime 亲测）", dup_blocked)
        # 影子期免费 runtime
        conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                            "platform.db"))
        try:
            from base.workflow.shadow import ensure_shadow_columns
            ensure_shadow_columns(conn)
            conn.execute("UPDATE tenant_config SET shadow_mode=1 WHERE tenant_id=?",
                         (TENANT1,))
            conn.commit()
        finally:
            conn.close()
        st_sh, raw_sh = post(BASE, "/api/chat", token=token,
                             body={"session_id": None, "text": "我要退款"})
        sh_body = jbody(raw_sh)
        db = sqlite3.connect(db_path)
        try:
            n_events = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
        finally:
            db.close()
        check(8, "影子期免费：shadow_mode=1 零计量（billable=false+响应 shadow=true"
                 "+表行数不增）",
              st_sh == 200 and sh_body.get("shadow") is True
              and sh_body["billable"] is False and n_events == 2)
    finally:
        stop_server(proc)

    # 检查 9：零系统取时 grep（四业务目录含 billing）
    violations = []
    for pat in ("base/workflow/**/*.py", "base/orders/**/*.py",
                "base/eval/**/*.py", "base/billing/**/*.py"):
        for p2 in glob.glob(os.path.join(REPO_ROOT, pat), recursive=True):
            with open(p2, encoding="utf-8") as f:
                if "datetime.now" in f.read():
                    violations.append(os.path.relpath(p2, REPO_ROOT))
    check(9, "时钟注入铁律：workflow/orders/eval/billing 零系统取时"
                "（含 billing=审计指令口径独立复扫）",
          violations == [], f"违规={violations}" if violations else "0 命中")

    finish()


if __name__ == "__main__":
    main()
