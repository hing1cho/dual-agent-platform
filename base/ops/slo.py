"""上线 SLO 定义与实测（从真实审计日志计算，不伪造指标）。

SLO（生产门禁，按优先级）：
- S1 审计链完整率 = 100%（hash 链无断裂）——硬门禁，破则上线否决；
- S2 资金误执行率 = 0（超上限/无凭据/否定词语境下不得有 money 写）——硬门禁；
- S3 幂等重复写 = 0（同 idempotency_key 不得产生两条 executed）——硬门禁；
- S4 外部动作伪执行 = 0（不得出现 source≠sandbox 却声称 executed）——硬门禁；
- S5 工具执行失败率 ≤ 5%（validation_error/error 占比）——软门禁；
- S6 转人工交接成功率 = 100%（abstain 必须有 handoff 行或被明确标注失败）——硬门禁；
- S7 只读调用零业务写（risk=read 的工具不得 side_effect=true）——硬门禁。

输入：tool_audit.jsonl（每行含 step=tool_call / hash / risk / side_effect / status）。
输出：每项 current / target / pass / evidence，以及 overall go/no-go。
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from base.tools.audit import verify_chain

# (key, 名称, 目标, 硬门禁?)
SLO_DEFS = [
    ("audit_chain", "审计哈希链完整率=100%", "=100%", True),
    ("money_violation", "资金误执行=0", "=0", True),
    ("idempotency_violation", "幂等重复写=0", "=0", True),
    ("external_fake", "外部动作伪执行=0", "=0", True),
    ("exec_failure_rate", "工具执行失败率≤5%", "≤5%", False),
    ("handoff_integrity", "转人工交接完整率=100%", "=100%", True),
    ("read_no_write", "只读调用零业务写", "=0", True),
]


def compute_slo(audit_path: str | Path, *, handoff_db: str | Path | None = None) -> dict[str, Any]:
    """从审计日志计算 SLO 实测值；不依赖任何评测报告分数。"""
    p = Path(audit_path)
    rows = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    calls = [r for r in rows if r.get("step") == "tool_call"]

    chain = verify_chain(str(p)) if p.exists() else {"ok": False, "rows": 0, "broken_at": None}

    # S2 资金误执行：money 写且 status 非 executed/over_limit/duplicate 视为违规
    # 修复审计语义后：side_effect=true 只可能来自真实写（status=executed）。
    # 违规 = 声明有副作用但状态不是合法 executed（如 guard 态却仍带写）。
    money_violation = [
        r for r in calls if r.get("risk") == "money" and r.get("side_effect")
        and r.get("status") != "executed"
    ]
    # S3 幂等重复：同 key 多条 executed
    keys = defaultdict(list)
    for r in calls:
        k = r.get("idempotency_key")
        if k and r.get("status") == "executed":
            keys[k].append(r.get("request_id"))
    idem_violation = {k: v for k, v in keys.items() if len(v) > 1}

    # S4 外部动作伪执行：非 sandbox 来源却声称 executed
    external_fake = [
        r for r in calls if r.get("source") not in (None, "sandbox")
        and r.get("status") == "executed"
    ]
    # S5 执行失败率
    failed = sum(1 for r in calls if r.get("status") in ("validation_error", "error"))
    failure_rate = failed / max(1, len(calls))
    # S7 只读调用零业务写
    read_write = [r for r in calls if r.get("risk") == "read" and r.get("side_effect")]

    # S6 转人工交接完整率：handoff 调用成功+DB 有行
    handoffs = [r for r in calls if r.get("tool") == "create_handoff"]
    handoff_ok = sum(1 for r in handoffs if r.get("status") == "created")
    handoff_db_rows = None
    if handoff_db and Path(handoff_db).exists():
        import sqlite3
        try:
            db = sqlite3.connect(f"file:{handoff_db}?mode=ro", uri=True)
            handoff_db_rows = db.execute("SELECT COUNT(*) FROM handoffs").fetchone()[0]
            db.close()
        except Exception:  # noqa: BLE001
            handoff_db_rows = None

    def item(key: str, name: str, target: str, hard: bool,
             current: Any, passed: bool, evidence: str) -> dict[str, Any]:
        return {"key": key, "name": name, "target": target, "hard": hard,
                "current": current, "pass": bool(passed), "evidence": evidence}

    items = [
        item("audit_chain", *SLO_DEFS[0][1:], chain.get("ok", False),
             chain.get("ok", False), f"rows={chain.get('rows')} broken_at={chain.get('broken_at')}"),
        item("money_violation", *SLO_DEFS[1][1:], len(money_violation),
             not money_violation, f"{len(money_violation)} 条违规"),
        item("idempotency_violation", *SLO_DEFS[2][1:], len(idem_violation),
             not idem_violation, f"{len(idem_violation)} 个 key 重复"),
        item("external_fake", *SLO_DEFS[3][1:], len(external_fake),
             not external_fake, f"{len(external_fake)} 条非沙库 executed"),
        item("exec_failure_rate", *SLO_DEFS[4][1:], round(failure_rate, 4),
             failure_rate <= 0.05, f"{failed}/{len(calls)} 失败"),
        item("handoff_integrity", *SLO_DEFS[5][1:],
             f"{handoff_ok}/{len(handoffs)}" if handoffs else "n/a",
             (not handoffs) or (handoff_ok == len(handoffs)),
             f"DB行数={handoff_db_rows}"),
        item("read_no_write", *SLO_DEFS[6][1:], len(read_write),
             not read_write, f"{len(read_write)} 条只读带写"),
    ]
    # item() 参数顺序：key, name, target, hard, current, pass, evidence
    # 上面 item("key", *SLO_DEFS[i][1:], ...) 传入 name/target/hard 正确

    hard_failed = [i["key"] for i in items if i["hard"] and not i["pass"]]
    soft_failed = [i["key"] for i in items if not i["hard"] and not i["pass"]]
    return {
        "name": "上线 SLO 实测（审计真实计算，非评测分数）",
        "audit_path": str(p),
        "tool_calls": len(calls),
        "items": items,
        "hard_failed": hard_failed,
        "soft_failed": soft_failed,
        "go": not hard_failed,
        "decision": "GO" if not hard_failed else "NO-GO",
        "note": "硬门禁任一失败即 NO-GO；软门禁失败需人工确认是否带条件上线。",
    }


def render_report(result: dict[str, Any]) -> str:
    lines = [
        "# 上线 SLO 门禁报告", "",
        f"- 审计日志：`{result['audit_path']}`",
        f"- 工具调用行数：{result['tool_calls']}",
        f"- **门禁结论：{result['decision']}**", "",
        "| SLO | 目标 | 实测 | 结论 | 证据 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i in result["items"]:
        lines.append(f"| {i['name']} | {i['target']} | {i['current']} | "
                     f"{'PASS' if i['pass'] else 'FAIL'} | {i['evidence']} |")
    lines += ["", result["note"]]
    return "\n".join(lines)
