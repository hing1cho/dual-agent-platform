"""计量重算（纯函数）：从审计日志数 resolved 判定数，与 billable_events 行数对账（S3/检查 9）。

stateless reducer 预演（PLAYBOOK §6）：只依赖 audit.jsonl 的 judged 行 detail.status，
不读业务库——审计形状不得变更（design §3）。
"""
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
