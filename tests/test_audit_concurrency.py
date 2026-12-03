"""工具审计哈希链并发回归。

验证三件事：
1) 多线程/多进程并发追加不丢链（verify_chain 全绿）；
2) state 缓存滞后时从审计文件尾部续链（崩溃恢复不靠 state）；
3) 生产按租户分链，跨租户不共用同一 state/链文件。
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from base.tools.audit import (
    append_tool_audit,
    tenant_scoped_path,
    verify_chain,
)

ROOT = Path(__file__).resolve().parents[1]


def _paths(tmp_path):
    return (str(tmp_path / "tool_audit.jsonl"),
            str(tmp_path / "tool_audit.state"))


def _append_n(n, audit, state, prefix):
    for i in range(n):
        append_tool_audit({"request_id": f"{prefix}-{i}", "tool": "test"},
                          audit_path=audit, state_path=state)


def test_thread_concurrency_chain_intact(tmp_path):
    audit, state = _paths(tmp_path)
    workers, per_worker = 8, 12
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda i: _append_n(per_worker, audit, state, f"t{i}"),
                      range(workers)))
    result = verify_chain(audit)
    assert result["ok"] is True and result["broken_at"] is None
    assert result["rows"] == workers * per_worker
    last_hash = json.loads(Path(audit).read_text(encoding="utf-8").splitlines()[-1])["hash"]
    assert Path(state).read_text(encoding="utf-8").strip() == last_hash


def test_process_concurrency_chain_intact(tmp_path):
    """真跨进程并发（各起独立 Python 进程）验证 flock 生效。"""
    audit, state = _paths(tmp_path)
    script = (
        "import sys; "
        "from base.tools.audit import append_tool_audit; "
        "append_tool_audit({'request_id': sys.argv[1]}, "
        "audit_path=sys.argv[2], state_path=sys.argv[3])"
    )
    procs = [subprocess.Popen(
        [sys.executable, "-c", script, f"p{i}", audit, state],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for i in range(12)]
    for p in procs:
        _, err = p.communicate(timeout=30)
        assert p.returncode == 0, err.decode()[-500:]
    result = verify_chain(audit)
    assert result["ok"] is True and result["rows"] == 12


def test_stale_state_recovers_from_audit_tail(tmp_path):
    """崩溃在"已写审计行、未写 state"之间：续链仍正确，state 被修复。"""
    audit, state = _paths(tmp_path)
    first = append_tool_audit({"request_id": "r1"}, audit_path=audit, state_path=state)
    Path(state).write_text("f" * 64, encoding="utf-8")  # 模拟滞后/损坏缓存
    second = append_tool_audit({"request_id": "r2"}, audit_path=audit, state_path=state)
    assert second["prev_hash"] == first["hash"]
    result = verify_chain(audit)
    assert result["ok"] is True and result["rows"] == 2
    assert Path(state).read_text(encoding="utf-8").strip() == second["hash"]


def test_tenant_scoped_chains_isolated(tmp_path):
    a_audit = tenant_scoped_path(str(tmp_path / "tool_audit.jsonl"), "retail_demo_1")
    b_audit = tenant_scoped_path(str(tmp_path / "tool_audit.jsonl"), "retail_demo_2")
    a_state = tenant_scoped_path(str(tmp_path / "tool_audit.state"), "retail_demo_1")
    b_state = tenant_scoped_path(str(tmp_path / "tool_audit.state"), "retail_demo_2")
    assert a_audit != b_audit and a_state != b_state
    append_tool_audit({"request_id": "a1", "tenant_id": "retail_demo_1"},
                      audit_path=a_audit, state_path=a_state)
    append_tool_audit({"request_id": "b1", "tenant_id": "retail_demo_2"},
                      audit_path=b_audit, state_path=b_state)
    assert verify_chain(a_audit)["rows"] == 1 and verify_chain(b_audit)["rows"] == 1
    a_rows = [json.loads(x) for x in Path(a_audit).read_text(encoding="utf-8").splitlines()]
    b_rows = [json.loads(x) for x in Path(b_audit).read_text(encoding="utf-8").splitlines()]
    assert {r["request_id"] for r in a_rows} == {"a1"}
    assert {r["request_id"] for r in b_rows} == {"b1"}
