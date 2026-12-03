"""工具调用独立审计链（append-only + 哈希链）与可读 trace。

不写 logs/audit.jsonl / logs/trace.jsonl，避免破坏既有 chat 审计不变量。
审计行含：request/tenant/session、问答类型、工具、脱敏参数、状态、结果、前后状态。

并发契约：
- append 过程（读上一 hash → 计算 → 追加行 → 写 state）整体持独占文件锁，
  多进程/多线程不会读到同一个 prev_hash；
- 链的真相是审计文件最后一行，state 只是缓存；崩溃在"已追加行、未写 state"
  之间时，恢复后仍从最后一行续链，不会断链；
- 生产按租户分链（tenant_scoped_path），避免一个租户的写阻断/污染另一个租户
  的链；显式传路径的回放/测试保持原路径语义（默认不分链）。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl  # POSIX：跨进程 flock
except ImportError:  # pragma: no cover - 仅在非 POSIX 平台走进程内锁兜底
    fcntl = None

from base.security.mask import mask_pii

DEFAULT_AUDIT = "logs/tool_audit.jsonl"
DEFAULT_TRACE = "logs/tool_trace.jsonl"
DEFAULT_STATE = "logs/tool_audit.state"

GENESIS = "0" * 64
_TENANT_SAFE_RE = re.compile(r"[^A-Za-z0-9_-]+")
_THREAD_LOCKS: dict[str, threading.Lock] = {}


def _canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def tenant_scoped_path(path: str, tenant_id: str) -> str:
    """把审计/state/trace 路径派生为租户专属文件（默认路径语义零改动）。

    生产链路必须传 tenant_id；回放/测试显式传路径且不传 tenant_id 时原样返回。
    租户 ID 白名单化，避免路径穿越与非法文件名。
    """
    if not tenant_id:
        return path
    safe = _TENANT_SAFE_RE.sub("_", str(tenant_id)).strip("_")[:64] or "unknown"
    p = Path(path)
    return str(p.with_name(f"{p.stem}__{safe}{p.suffix}"))


@contextmanager
def _exclusive_state(state_path: str):
    """按 state 路径独占锁：POSIX 跨进程 flock，非 POSIX 进程内锁兜底。"""
    lock_path = Path(str(state_path) + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+", encoding="utf-8") as lock:
        if fcntl is not None:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        else:  # pragma: no cover
            key = str(lock_path)
            guard = _THREAD_LOCKS.setdefault(key, threading.Lock())
            with guard:
                yield


def _last_line(path: str) -> str:
    """高效读最后一条非空行（从尾部按块回退，兼容超长单行）。"""
    p = Path(path)
    if not p.exists() or p.stat().st_size == 0:
        return ""
    with open(path, "rb") as f:
        size = p.stat().st_size
        pos = size
        buf = b""
        while pos > 0:
            step = min(4096, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
            lines = [ln for ln in buf.splitlines() if ln.strip()]
            if lines:
                return lines[-1].decode("utf-8", errors="replace")
    return ""


def _last_hash(audit_path: str, state_path: str) -> str:
    """上一 hash 只信审计文件尾部；state 仅作无审计文件时的兼容回退。"""
    line = _last_line(audit_path)
    if line:
        try:
            digest = json.loads(line).get("hash")
        except json.JSONDecodeError as e:
            raise RuntimeError("工具审计尾部损坏，拒绝续链") from e
        if not digest:
            raise RuntimeError("工具审计尾行缺 hash，拒绝续链")
        return digest
    state = Path(state_path)
    if state.exists():
        text = state.read_text(encoding="utf-8").strip()
        if text:
            return text
    return GENESIS


def masked_args(args: dict) -> dict:
    """审计参数脱敏：递归转字符串后走 mask_pii。"""
    out = {}
    for k, v in (args or {}).items():
        text = v if isinstance(v, str) else _canonical(v) if isinstance(v, (dict, list)) else str(v)
        out[k] = mask_pii(text)[0]
    return out


def append_tool_audit(row: dict, *, audit_path: str = DEFAULT_AUDIT,
                      state_path: str = DEFAULT_STATE) -> dict:
    """追加 1 行哈希链审计；返回含 hash / prev_hash 的完整行。

    整段临界区在文件锁内完成；审计行 fsync 后再写 state，保证链先落盘、缓存后落盘。
    """
    Path(audit_path).parent.mkdir(parents=True, exist_ok=True)
    Path(state_path).parent.mkdir(parents=True, exist_ok=True)
    with _exclusive_state(state_path):
        prev = _last_hash(audit_path, state_path)
        payload = _canonical(row)
        digest = hashlib.sha256((prev + payload).encode("utf-8")).hexdigest()
        full = dict(row)
        full["prev_hash"] = prev
        full["hash"] = digest
        with open(audit_path, "a", encoding="utf-8") as f:
            f.write(_canonical(full) + "\n")
            f.flush()
            os.fsync(f.fileno())
        with open(state_path, "w", encoding="utf-8") as f:
            f.write(digest)
            f.flush()
            os.fsync(f.fileno())
        return full


def append_tool_trace(row: dict, *, trace_path: str = DEFAULT_TRACE) -> None:
    Path(trace_path).parent.mkdir(parents=True, exist_ok=True)
    with open(trace_path, "a", encoding="utf-8") as f:
        f.write(_canonical(row) + "\n")


def verify_chain(audit_path: str = DEFAULT_AUDIT) -> dict:
    """校验哈希链完整性和行数（回放报告使用）。"""
    p = Path(audit_path)
    if not p.exists():
        return {"rows": 0, "ok": True, "broken_at": None}
    prev = GENESIS
    broken = None
    rows = 0
    for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        digest = row.get("hash")
        got_prev = row.get("prev_hash")
        payload = {k: v for k, v in row.items() if k not in ("hash", "prev_hash")}
        expected = hashlib.sha256((prev + _canonical(payload)).encode("utf-8")).hexdigest()
        if got_prev != prev or digest != expected:
            broken = idx
            break
        prev = digest
        rows += 1
    return {"rows": rows, "ok": broken is None, "broken_at": broken}
