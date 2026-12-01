"""审计日志桩（F-06）：jsonl 追加，每行 {ts, request_id, tenant_id, session_id, step, detail}。

只追加，不改写。step ∈ {received, judged, metered, responded}（切片 1 design §3）
+ denied（2026-11-15 新增，CHANGE-PLAN-S2-ADJ-v1 C02，切片 2 起生效：
detail={"error_code","reason"}，每请求恰 1 行，不计入成功路径"恰 3 行"不变式）。
真实化：Langfuse + append-only 对账（哈希链留生产设计），见 design §7（B-S3/M1 窗口）。
"""
import json
import os

from base.clock import now as clock_now  # 统一时钟收拢（design §10）；real 模式逐字同 datetime.now()

DEFAULT_PATH = "logs/audit.jsonl"


def log_step(request_id: str, tenant_id: str, session_id: str, step: str,
             detail: dict, path: str = DEFAULT_PATH) -> None:
    """追加一行审计日志；自动创建父目录；ensure_ascii=False 保留中文。"""
    row = {
        "ts": clock_now().astimezone().isoformat(timespec="milliseconds"),
        "request_id": request_id,
        "tenant_id": tenant_id,
        "session_id": session_id,
        "step": step,
        "detail": detail,
    }
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
