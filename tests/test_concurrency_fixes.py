"""多 worker 并发修复回归：跨进程限流 + shadow 补列竞态。

不依赖真实 uvicorn 进程；用多进程/多线程触发两个 read-modify-write 竞态点，
断言修复后零 5xx 等价异常、计数精确、补列幂等。真实 HTTP 压测见
scripts/verify_multiworker.py。
"""
import os
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pytest

import base.gateway.gateway as gateway
from base.workflow.shadow import ensure_shadow_columns


def test_shared_rate_limit_cross_process(monkeypatch, tmp_path):
    """注入式 now=None 走 SQLite 共享计数：多线程并发下放行恰=rps。"""
    db = tmp_path / "rate_limit.db"
    monkeypatch.setattr(gateway, "RATE_DB_PATH", str(db))

    def hit(_):
        try:
            gateway.check_rate_limit("tenant-a", 3)
            return 200
        except gateway.RateLimitError:
            return 429

    with ThreadPoolExecutor(max_workers=16) as ex:
        codes = [f.result() for f in as_completed([ex.submit(hit, i) for i in range(16)])]
    assert codes.count(200) == 3
    assert codes.count(429) == 13


def test_injected_now_uses_memory_path(monkeypatch):
    """now 注入保持进程内确定性路径，零 SQLite 副作用。"""
    monkeypatch.setattr(gateway, "_RATE_WINDOWS", {})
    now = 1000.0
    for _ in range(3):
        gateway.check_rate_limit("t-inject", 3, now=now)
    with pytest.raises(gateway.RateLimitError):
        gateway.check_rate_limit("t-inject", 3, now=now)
    # 1 秒后窗口过期，重新放行
    gateway.check_rate_limit("t-inject", 3, now=now + 1.1)


def test_shadow_columns_concurrent_migration(tmp_path):
    """多线程并发首补列：duplicate column 被幂等吞掉，最终两列都在。"""
    dbp = tmp_path / "platform.db"
    c = sqlite3.connect(dbp)
    c.execute("CREATE TABLE tenant_config(tenant_id TEXT PRIMARY KEY, x TEXT)")
    c.execute("INSERT INTO tenant_config VALUES('t','v')")
    c.commit()
    c.close()

    def migrate(_):
        conn = sqlite3.connect(dbp)
        try:
            ensure_shadow_columns(conn)
            return True
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = [f.result() for f in as_completed([ex.submit(migrate, i) for i in range(8)])]
    assert all(results)
    conn = sqlite3.connect(dbp)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(tenant_config)")}
    conn.close()
    assert {"shadow_mode", "shadow_threshold"} <= cols


def test_shadow_columns_idempotent_repeat():
    """已补列后重复调用不抛异常（幂等）。"""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE tenant_config(tenant_id TEXT PRIMARY KEY)")
    ensure_shadow_columns(conn)
    ensure_shadow_columns(conn)
    ensure_shadow_columns(conn)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(tenant_config)")}
    assert {"shadow_mode", "shadow_threshold"} <= cols
    conn.close()


def test_schema_seed_concurrent_no_unique_error(tmp_path):
    """多 worker 首请求并发 seed 物流/E卡：INSERT OR IGNORE 保证零 UNIQUE 异常。"""
    import sqlite3
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from base.tools.schema import ensure_tool_schema

    dbp = tmp_path / "tenant.db"
    init = sqlite3.connect(dbp)
    init.execute("CREATE TABLE orders(id TEXT PRIMARY KEY, status TEXT)")
    for i in range(1, 21):
        init.execute("INSERT INTO orders VALUES(?,?)", (f"SO-1-{i:03d}", "paid"))
    init.commit()
    init.close()

    def seed(_):
        conn = sqlite3.connect(dbp)
        try:
            ensure_tool_schema(conn)
            return True
        except sqlite3.IntegrityError as e:
            return f"IntegrityError: {e}"
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = [f.result() for f in as_completed([ex.submit(seed, i) for i in range(8)])]
    assert all(r is True for r in results), results
    conn = sqlite3.connect(dbp)
    n_ship = conn.execute("SELECT COUNT(*) FROM logistics_shipments").fetchone()[0]
    n_card = conn.execute("SELECT COUNT(*) FROM ecards").fetchone()[0]
    conn.close()
    assert n_ship == 20 and n_card == 5
