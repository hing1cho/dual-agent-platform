"""计量重算（纯函数）：从审计日志数 resolved 判定数，与 billable_events 行数对账（S3/检查 9）。

stateless reducer 预演（PLAYBOOK §6）：只依赖 audit.jsonl 的 judged 行 detail.status，
不读业务库——审计形状不得变更（design §3）。
"""
import json


def recompute(audit_path: str, tenant_id: str) -> int:
    """数 audit.jsonl 中 step=judged 且 detail.status=resolved、tenant_id 匹配的记录数。"""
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
                count += 1
    return count
