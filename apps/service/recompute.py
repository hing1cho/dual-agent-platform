"""计量重算（纯函数）：从审计日志数 resolved 判定数，与 billable_events 行数对账（S3/检查 9）。

stateless reducer 预演（PLAYBOOK §6）：只依赖 audit.jsonl 的 judged 行 detail.status，
不读业务库——审计形状不得变更（design §3）。
"""
import datetime
import json


def recompute(audit_path: str, tenant_id: str, exclude_requests=None) -> int:
    """数 audit.jsonl 中 step=judged 且 detail.status=resolved、tenant_id 匹配的记录数。

    B-S8 T02（specs/m3-batch-bs8s9 specs.md S2）：exclude_requests（可选，集合）——
    办结重开回滚的 request_id 集合，对应计费事件已回滚，重算同样排除，保证
    "办结计数=重算计数"误差 0；排除粒度=request_id（同会话重放后的新办结仍计入）。
    缺省 None 与旧口径完全一致（既有调用零改动）。
    """
    excluded = set(exclude_requests or ())
    count = 0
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
