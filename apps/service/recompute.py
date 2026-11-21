"""计量重算（纯函数）：从审计日志数 resolved 判定数，与 billable_events 行数对账（S3/检查 9）。

stateless reducer 预演（PLAYBOOK §6）：只依赖 audit.jsonl 的 judged 行 detail.status，
不读业务库——审计形状不得变更（design §3）。
"""
import datetime
import json
import os


def recompute(audit_path: str, tenant_id: str, exclude_requests=None) -> int:
    """数 audit.jsonl 中 step=judged 且 detail.status=resolved、tenant_id 匹配的记录数。

    B-S8 T02（specs/m3-batch-bs8s9 specs.md S2）：exclude_requests（可选，集合）——
    办结重开回滚的 request_id 集合，对应计费事件已回滚，重算同样排除，保证
    "办结计数=重算计数"误差 0；排除粒度=request_id（同会话重放后的新办结仍计入）。
    缺省 None 与旧口径完全一致（既有调用零改动）。
    """
    excluded = set(exclude_requests or ())
    count = 0
    if not os.path.exists(audit_path):  # SEC1 S10：fresh 部署缺文件=零计数（不抛）
        return 0
    with open(audit_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if (row.get("step") == "judged"
                    and row.get("tenant_id") == tenant_id
                    and row.get("detail", {}).get("status") == "resolved"):
                if row.get("request_id") in excluded:
                    continue
                count += 1
    return count


# ============ M4 T02 可计费重算器（specs/m4-batch specs.md S1/design §1） ============
# 授权链=specs/m4-batch tasks T02。可计费口径（FR-B09 收紧/F-08 平台加严）：
# judged resolved（tenant 匹配）∧ 计量行存在（audit step=metered——影子期零计量
# 的会话无 metered 行，重算天然排除，对账误差 0 保持）∧ 计量时点+24h≤now
# （严格 ≥：恰 24h00m00s 计入，23h59m59s 不计，与 M3 重开窗边界同构）
# ∧ request 不在重开回滚集合。注入 now（契约 §3 时钟注入铁律）。

BILLABLE_MATURITY = datetime.timedelta(hours=24)


def _parse_local(ts: str) -> datetime.datetime:
    """audit ts → naive 本地 datetime（契约 §3：Demo 不做时区换算，本地墙钟对齐）。"""
    dt = datetime.datetime.fromisoformat(ts)
    if dt.tzinfo is not None:
        dt = dt.replace(tzinfo=None)  # .astimezone() 本地时区墙钟值原样保留
    return dt


def billable_count(audit_path: str, tenant_id: str, now: datetime.datetime,
                   reopen_rolled_back=None) -> int:
    """可计费数重算（纯函数，注入 now）：只依赖 audit.jsonl，不读业务库。

    判定链重算口径：judged resolved → 查同 request_id 的 metered 行（计量行存在，
    影子期零计量=无 metered 行即不计）→ metered ts+24h≤now 才认账；
    reopen_rolled_back（重开回滚 request_id 集合）排除——与计量表"行删除"口径对齐，
    可计费数（重算）=计量表认账行数（created_at+24h≤now 剩余行）误差 0。
    """
    deadline = now - BILLABLE_MATURITY
    metered_ts = {}   # request_id → metered 行 ts（audit）
    resolved = []     # judged resolved 且 tenant 匹配的 request_id（保序）
    if not os.path.exists(audit_path):  # SEC1 S10：fresh 部署缺文件=零计数（不抛）
        return 0
    with open(audit_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            rid = row.get("request_id")
            if row.get("tenant_id") != tenant_id or rid is None:
                continue
            step = row.get("step")
            if step == "metered":
                metered_ts.setdefault(rid, row.get("ts"))
            elif (step == "judged"
                  and row.get("detail", {}).get("status") == "resolved"):
                resolved.append(rid)
    excluded = set(reopen_rolled_back or ())
    count = 0
    for rid in resolved:
        if rid in excluded or rid not in metered_ts:
            continue  # 回滚排除 / 影子零计量（无计量行）
        ts = metered_ts[rid]
        if ts and _parse_local(ts) <= deadline:  # 严格 ≥（+24h00m00s 即认账）
            count += 1
    return count


# ============ M4 T03 对账单四态推导（specs/m4-batch specs.md S1/design §1） ============
# 授权链=specs/m4-batch tasks T03。四态状态机：
# - billable：计量表行存在 ∧ created_at+24h≤now（严格 ≥，与 billable_count 同口径）；
# - pending_24h：表行存在 ∧ 未到期；
# - rolled_back：audit 有 metered 行而计量表行已删（重开回滚=行删除口径）——audit
#   append-only 保留计量痕迹，BE id 不可复原如实空；
# - disputed：disputes 表关联（PRD-B §10②：标记 disputed 暂不计入结算）。
# 月份窗口=计量时点（表 created_at，回滚行=audit metered ts）所在自然月；影子期
# 零计量会话（judged resolved 无 metered 行）不入单（零计量=免费）。

STATEMENT_STATUSES = ("billable", "pending_24h", "rolled_back", "disputed")


def statement_rows(audit_path: str, tenant_id: str, month: str,
                   now: datetime.datetime, table_rows,
                   disputed_request_ids=None) -> list:
    """对账单逐条推导（纯函数）：audit 计量痕迹 × 计量表现存行 × disputes 关联。

    table_rows：计量表现存行 dict 列表（billing_id/request_id/session_id/created_at）。
    返回按计量时点排序的 dict 列表（billing_id/session_id/request_id/judged_ts/
    metered_created_at/ack_at/status）。
    """
    judged_ts = {}
    metered_ts = {}
    if not os.path.exists(audit_path):  # SEC1 S10：fresh 部署缺文件=空报表（不抛）
        return []
    with open(audit_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            rid = row.get("request_id")
            if row.get("tenant_id") != tenant_id or rid is None:
                continue
            step = row.get("step")
            if step == "judged":
                judged_ts.setdefault(rid, row.get("ts"))
            elif step == "metered":
                metered_ts.setdefault(rid, row.get("ts"))
    table = {r["request_id"]: r for r in table_rows}
    disputed = set(disputed_request_ids or ())
    deadline = now - BILLABLE_MATURITY
    out = []
    for rid, mts in metered_ts.items():
        if not mts:
            continue
        mdt = _parse_local(mts)
        if mdt.strftime("%Y-%m") != month:
            continue  # 月份窗口=计量时点所在自然月
        jts = judged_ts.get(rid) or mts
        session_id = None
        if rid in table:
            tr = table[rid]
            created = tr["created_at"]
            session_id = tr.get("session_id")
            billing_id = tr.get("billing_id")
            cdt = _parse_local(created)
            if rid in disputed:
                status = "disputed"  # 暂不计入结算（PRD §10②）
            elif cdt <= deadline:
                status = "billable"
            else:
                status = "pending_24h"
        else:
            # 表行已删=重开回滚（audit append-only 留痕）；BE id 不可复原如实空
            created = mts
            billing_id = None
            status = "rolled_back"
            session_id = None
        out.append({"billing_id": billing_id, "session_id": session_id,
                    "request_id": rid, "judged_ts": jts,
                    "metered_created_at": created,
                    "ack_at": (mdt + BILLABLE_MATURITY).isoformat(timespec="seconds"),
                    "status": status})
    out.sort(key=lambda r: r["metered_created_at"])
    return out


# ============ M4 T04 看板指标重算（specs/m4-batch specs.md S2/design §2） ============
# 授权链=specs/m4-batch tasks T04。四指标+原因分布全部由审计重算推导（看板数=
# 重算数）；比率带分母 n（契约 §4：1 位小数百分比）；首响中位=统计量纯计算
# （design：注入 now 不需要——取审计 ts 差值）；CSAT=口径标注（D4=A）。

ESCALATION_REASON_CLASSES = ("拦截词", "超权限", "低置信", "客户主动")

# 指标口径文档（FR-B08 验收=口径文档化带分母；/api/dashboard/metrics 与看板页
# 同源渲染——单一来源防两套口径）
METRICS_DOC = [
    {"key": "resolution_rate", "name": "自动办结率",
     "definition": "judged resolved 数 ÷ judged 判定总数",
     "denominator": "judged 判定总数（审计 judged 行全量）",
     "window": "当前审计日志全量（demo 口径，无时间窗裁剪；生产=T+1 窗）",
     "source": "logs/audit.jsonl judged 行重算"},
    {"key": "escalation_rate", "name": "转人工率",
     "definition": "judged escalated 数 ÷ judged 判定总数",
     "denominator": "judged 判定总数（与自动办结率同分母）",
     "window": "当前审计日志全量（demo 口径）",
     "source": "logs/audit.jsonl judged 行重算"},
    {"key": "session_volume", "name": "会话量",
     "definition": "sessions 表会话总数（计数指标，无分母）",
     "denominator": "——（计数指标）",
     "window": "业务库全量（demo 口径）",
     "source": "租户库 sessions 表 COUNT(*)"},
    {"key": "first_response_median", "name": "首响时长中位",
     "definition": "received→judged 审计 ts 差（秒）的中位数",
     "denominator": "同时具有 received 与 judged 审计行的请求数 n",
     "window": "当前审计日志全量（demo 口径）",
     "source": "logs/audit.jsonl received/judged 行 ts 差重算（统计量纯计算）"},
    {"key": "escalation_reasons", "name": "转人工原因分布",
     "definition": "judged escalated 行 detail.escalation_reason 四类分组计数"
                   "（拦截词/超权限/低置信/客户主动；写侧缺省=客户主动）",
     "denominator": "judged escalated 总数（四类计数之和）",
     "window": "当前审计日志全量（demo 口径）",
     "source": "logs/audit.jsonl judged escalated 行 detail 重算"},
    {"key": "csat", "name": "CSAT 满意度",
     "definition": "demo 无采集机制（D4=A 口径标注；FR-B08 验收=口径文档化，"
                   "采集机制不做）",
     "denominator": "——（demo 无采集）",
     "window": "——",
     "source": "无（诚实矩阵标注）"},
]


def metrics_document() -> dict:
    """口径文档（同源单一出口）：synthetic_notice + metrics 定义数组。"""
    return {"synthetic_notice": "合成演示数据 · 规则替身（非模型判定）· "
                                "只计量不收费 · 指标全部由审计/业务库重算推导",
            "metrics": METRICS_DOC}


def dashboard_metrics(audit_path: str, tenant_id: str, n_sessions: int) -> dict:
    """看板指标重算（纯函数，只依赖 audit.jsonl + 注入的会话量）。

    返回：judged_total/resolution_rate{num,den,value}/escalation_rate/
    session_volume/first_response_median{median_s,n}/reasons{四类}。
    原因缺省=客户主动（与写侧组装层口径一致——无法归类缺省，契约 §6 条件字段）。
    """
    import statistics
    judged_total = 0
    resolved = 0
    escalated = 0
    reasons = {k: 0 for k in ESCALATION_REASON_CLASSES}
    received_ts = {}
    deltas = []
    if os.path.exists(audit_path):  # 缺文件=零计数（与 render_dashboard 同口径）
        with open(audit_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("tenant_id") != tenant_id:
                    continue
                rid = row.get("request_id")
                step = row.get("step")
                if step == "received":
                    received_ts.setdefault(rid, row.get("ts"))
                elif step == "judged":
                    judged_total += 1
                    detail = row.get("detail", {})
                    status = detail.get("status")
                    if status == "resolved":
                        resolved += 1
                    elif status == "escalated":
                        escalated += 1
                        reasons[detail.get("escalation_reason") or "客户主动"] += 1
                    if rid in received_ts and received_ts[rid]:
                        deltas.append((_parse_local(row["ts"])
                                       - _parse_local(received_ts[rid])).total_seconds())
    rate = (lambda num: {"num": num, "den": judged_total,
                         "value": round(num / judged_total * 100, 1)
                         if judged_total else None})
    median = None
    if deltas:
        median = {"median_s": float(statistics.median(deltas)), "n": len(deltas)}
    return {"judged_total": judged_total,
            "resolution_rate": rate(resolved),
            "escalation_rate": rate(escalated),
            "session_volume": n_sessions,
            "first_response_median": median,
            "reasons": reasons}
