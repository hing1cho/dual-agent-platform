"""薄层 trace（F-06，B-S3）：一次请求的 trace 构建器，flush 时写恰好 1 行 JSON。

形状唯一口径=横切技术契约 §6 + CHANGE-PLAN-B3B4-ADJ-v1 C02（逐字执行）：
- 行形状 v1（只允许加字段）：{ts, request_id, tenant_id, session_id, answer_source, spans}；
  answer_source ∈ {"rule_stand_in","model"}（B-S3 阶段恒 rule_stand_in）。
- span 形状：{step, name, ts, detail, status}；主 span 的 name 与审计 step 同名；
  子 span 的 name 含 ":"（judge:*/gateway:*），其 step=宿主主 span 的 step；
  status ∈ ok|denied|degraded。
- 对账不变式（主 span 投影）：任一 request_id 的 spans 过滤 name 含 ":" 的子 span 后，
  主 span step 序列 == 审计中该 request_id 的 step 序列。
- append-only，不改写；与审计同路径规则：成功完成判定与 401/403/E_CROSS_TENANT
  拒绝路径各恰 1 行；422/404(E_TENANT_UNKNOWN) 不写 trace。
- ts 由调用方注入（契约 §3 时钟注入；行级 ts=请求开始时刻）；span ts 为写入时刻。
"""
import datetime
import json
import os

DEFAULT_PATH = "logs/trace.jsonl"


def _now() -> str:
    """ISO8601 本地时间字符串（与审计 log_step 同口径，契约 §3）。"""
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


class Trace:
    """一次请求的 trace 构建器；flush 时写恰好 1 行 JSON 到 logs/trace.jsonl。"""

    def __init__(self, path: str, ts: str, request_id: str, tenant_id,
                 session_id, answer_source: str = "rule_stand_in"):
        self.path = path
        self._row = {
            "ts": ts,
            "request_id": request_id,
            "tenant_id": tenant_id,
            "session_id": session_id,
            "answer_source": answer_source,
            "spans": [],
        }

    def span(self, step: str, name: str, detail: dict, status: str = "ok") -> None:
        """顺序追加一个 span（主 span name 与 step 同名；子 span name 含 ':'）。"""
        self._row["spans"].append({
            "step": step,
            "name": name,
            "ts": _now(),
            "detail": detail,
            "status": status,
        })

    def set_answer_source(self, answer_source: str) -> None:
        """行级 answer_source 联动网关实际模式（B-S4 design §4；flush 前调用）。"""
        self._row["answer_source"] = answer_source

    def flush(self) -> None:
        """追加恰好 1 行 JSON；自动创建父目录；ensure_ascii=False 保留中文。"""
        parent = os.path.dirname(self.path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(self._row, ensure_ascii=False) + "\n")
