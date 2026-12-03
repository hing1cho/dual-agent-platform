"""双层访客限流器测试（2026-12-03 访客试用批）。

覆盖：①限额内通过并记录 ②per-IP 滑窗反向红（第 11 次弹开）
③IP 间隔离（互不占额）④全站日配额反向红（env 压缩配额）
⑤滑窗过期恢复（注入时钟 +2h，不必真等一小时）⑥旧行清理
⑦X-Forwarded-For 首跳解析。时钟全部注入，测试零等待。
"""
import os
import sqlite3
from datetime import timedelta

import pytest

from apps.service import public_limit as pl
from base import clock


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    """DB_PATH 指向 tmp_path——不污染本地 logs/，用例间天然隔离。"""
    monkeypatch.setattr(pl, "DB_PATH", os.path.join(tmp_path, "public_limit.db"))
    # 固定基准时刻=今日 09:00（+2h 不跨自然日，日配额断言稳定）
    return clock.now().replace(hour=9, minute=0, second=0, microsecond=0)


def test_within_limit_records(fresh_db):
    """默认限额 10 次/小时内：前 10 次全部通过且落库。"""
    for i in range(10):
        pl.check_and_record("1.2.3.4", now=fresh_db)
    conn = sqlite3.connect(pl.DB_PATH)
    n = conn.execute("SELECT COUNT(*) FROM public_hit WHERE ip='1.2.3.4'").fetchone()[0]
    conn.close()
    assert n == 10


def test_per_ip_window_reverse_red(fresh_db):
    """反向红：同 IP 第 11 次 → PublicLimitExceeded(scope=ip)。"""
    for _ in range(10):
        pl.check_and_record("1.2.3.4", now=fresh_db)
    with pytest.raises(pl.PublicLimitExceeded) as ei:
        pl.check_and_record("1.2.3.4", now=fresh_db)
    assert ei.value.scope == "ip" and ei.value.limit == 10


def test_ip_isolation(fresh_db):
    """IP 间隔离：A 用满 10 次，B 的第一次不受影响。"""
    for _ in range(10):
        pl.check_and_record("1.2.3.4", now=fresh_db)
    pl.check_and_record("5.6.7.8", now=fresh_db)  # 不抛即通过


def test_global_quota_reverse_red(fresh_db, monkeypatch):
    """反向红：全站配额压缩到 3，第 4 次（任意新 IP）→ scope=global。

    三个不同 IP 各打 1 次（绕开 per-IP 层），专门验证第二层独立生效。
    """
    monkeypatch.setenv("PUBLIC_RATE_GLOBAL", "3")
    for i in range(3):
        pl.check_and_record(f"10.0.0.{i}", now=fresh_db)
    with pytest.raises(pl.PublicLimitExceeded) as ei:
        pl.check_and_record("10.0.0.99", now=fresh_db)
    assert ei.value.scope == "global" and ei.value.limit == 3


def test_rejected_requests_do_not_consume_quota(fresh_db, monkeypatch):
    """被拒请求不计入配额：global=2，两个 IP 各过一次（2/2 满），第三个 IP
    被拒后「未落库」——落库总行数=2 而非 3，后续额度不被被拒请求虚耗。"""
    monkeypatch.setenv("PUBLIC_RATE_GLOBAL", "2")
    pl.check_and_record("1.1.1.1", now=fresh_db)
    pl.check_and_record("2.2.2.2", now=fresh_db)
    with pytest.raises(pl.PublicLimitExceeded) as ei:
        pl.check_and_record("3.3.3.3", now=fresh_db)
    assert ei.value.scope == "global" and ei.value.limit == 2
    conn = sqlite3.connect(pl.DB_PATH)
    n = conn.execute("SELECT COUNT(*) FROM public_hit").fetchone()[0]
    conn.close()
    assert n == 2  # 被拒的 3.3.3.3 零落库


def test_window_slide_recovery(fresh_db):
    """滑窗过期恢复：61 分钟后同 IP 再来 → 通过（注入时钟，零等待）。

    取 61 分钟而非整 60：滑窗语义 ts>=window_start，整点会恰好卡在边界
    把 10 条旧记录重新计入——61 分钟保证窗口确实滑出。
    """
    for _ in range(10):
        pl.check_and_record("1.2.3.4", now=fresh_db)
    with pytest.raises(pl.PublicLimitExceeded):
        pl.check_and_record("1.2.3.4", now=fresh_db)
    pl.check_and_record("1.2.3.4", now=fresh_db + pl._WINDOW + timedelta(minutes=1))


def test_old_rows_pruned(fresh_db):
    """旧行清理：25 小时前的记录在下次检查时被清掉。"""
    old = fresh_db - pl._PRUNE_AFTER - pl._WINDOW
    conn = sqlite3.connect(pl.DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS public_hit(ip TEXT, ts TEXT)")
    conn.execute("INSERT INTO public_hit VALUES('9.9.9.9', ?)",
                 (old.isoformat(timespec="seconds"),))
    conn.commit()
    conn.close()
    pl.check_and_record("1.2.3.4", now=fresh_db)
    conn = sqlite3.connect(pl.DB_PATH)
    n = conn.execute("SELECT COUNT(*) FROM public_hit WHERE ip='9.9.9.9'").fetchone()[0]
    conn.close()
    assert n == 0


def test_xff_first_hop(fresh_db):
    """X-Forwarded-For 首跳解析：多跳取第一个；缺失回退 client.host。"""
    assert pl.ip_from_request("127.0.0.1", "203.0.113.7, 10.0.0.1") == "203.0.113.7"
    assert pl.ip_from_request("127.0.0.1", None) == "127.0.0.1"
    assert pl.ip_from_request("", "") == "unknown"
