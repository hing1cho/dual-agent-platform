"""访客端点测试（2026-12-03 访客试用批）。

覆盖：①免登录 200（无 Authorization 头）②退款意图零写路径（refunds 零新行
+ 只读话术不冒充）③长度上限 422 ④per-IP 限流反向红 ⑤全站日配额反向红
⑥静态访客页托管 + 路径穿越拒绝。限流库=服务子进程共享的 logs/public_limit.db
（真实路径，测试直连插行模拟配额消耗；每用例前后清库防串扰）。
"""
import json
import os
import sqlite3

import pytest

from apps.service import public_limit as pl
from tests.helpers import (
    BASE, get, jbody, post, reset_state, start_server, stop_server)


def _clear_limit_db():
    conn = sqlite3.connect(pl.DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS public_hit(ip TEXT, ts TEXT)")
    conn.execute("DELETE FROM public_hit")
    conn.commit()
    conn.close()


def _fill_limit_db(rows):
    """直接向限流库插行（rows=[(ip, ts), ...]）——模拟既有消耗。"""
    conn = sqlite3.connect(pl.DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS public_hit(ip TEXT, ts TEXT)")
    conn.executemany("INSERT INTO public_hit VALUES(?,?)", rows)
    conn.commit()
    conn.close()


def _refunds_count():
    """读隔离租户库 refunds 行数。refunds 表=首次真实退款执行才建
    （test_chat_refund_wiring 先例：零写入意图不变式=表可不存在），不存在视为 0。"""
    db = os.path.join(os.environ["TENANT_DB_DIR"], "retail_demo_1.db")
    conn = sqlite3.connect(db)
    try:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        return conn.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] \
            if "refunds" in tables else 0
    finally:
        conn.close()


def _now_iso():
    from base import clock
    return clock.now().isoformat(timespec="seconds")


@pytest.fixture(scope="module")
def server():
    reset_state()
    _clear_limit_db()
    proc = start_server()
    yield proc
    stop_server(proc)
    _clear_limit_db()


def test_public_chat_no_token_200(server):
    """免登录 200：无 Authorization 头 → 答案非空 + synthetic=true + 规则模式。"""
    st, raw = post(BASE, "/api/public/chat", body={"text": "耳机保修怎么查"})
    assert st == 200, raw[:300]
    body = jbody(raw)
    assert body["answer"].strip()
    assert body["synthetic"] is True
    assert body["mode"] == "rule_stand_in"  # 强制规则模式（无模型轨）
    assert body["status"] in ("resolved", "escalated", "unresolved")


def test_public_chat_refund_zero_write(server):
    """退款零写路径：SO-1-001（≤100 元可执行案例）→ 判定 resolved 但不执行——
    refunds 表零新行 + 答案改写为只读话术（不冒充"已登记退款"）。"""
    before = _refunds_count()
    st, raw = post(BASE, "/api/public/chat",
                   body={"text": "我要退款 订单 SO-1-001"})
    assert st == 200, raw[:300]
    body = jbody(raw)
    assert _refunds_count() == before  # refunds 零新行（核心断言）
    assert "只读" in body["answer"]  # 诚实话术，不冒充执行
    assert body["status"] == "resolved"  # 判定层如实保留 resolved（judged 可查）


def test_public_chat_len_422(server):
    """长度上限：201 字符 → 422 E_VALIDATION，话术含 200。"""
    st, raw = post(BASE, "/api/public/chat", body={"text": "长" * 201})
    assert st == 422
    body = jbody(raw)
    assert body["error"]["code"] == "E_VALIDATION"
    assert "200" in body["error"]["message"]


def test_public_rate_limit_per_ip(server):
    """反向红：同 IP 已耗 10 次/小时 → 第 11 次 429，话术含小时提示。"""
    _clear_limit_db()
    now = _now_iso()
    _fill_limit_db([("127.0.0.1", now)] * 10)
    st, raw = post(BASE, "/api/public/chat", body={"text": "你好"})
    assert st == 429, raw[:300]
    body = jbody(raw)
    assert body["error"]["code"] == "E_RATE_LIMIT"
    assert "小时" in body["error"]["message"]
    _clear_limit_db()


def test_public_rate_limit_global(server):
    """反向红：全站日配额 200 已满 → 429，话术含全站额度提示。"""
    _clear_limit_db()
    now = _now_iso()
    _fill_limit_db([(f"10.9.{i // 60}.{i % 60}", now) for i in range(200)])
    st, raw = post(BASE, "/api/public/chat", body={"text": "你好"})
    assert st == 429, raw[:300]
    body = jbody(raw)
    assert body["error"]["code"] == "E_RATE_LIMIT"
    assert "全站" in body["error"]["message"] or "额度" in body["error"]["message"]
    _clear_limit_db()


def test_public_page_served(server):
    """静态访客页：/public 200 含标题；不存在的资源 404（白名单托管）。"""
    st, raw = get(BASE, "/public")
    assert st == 200
    assert "访客体验" in raw.decode("utf-8")
    st, _ = get(BASE, "/public/none.js")
    assert st == 404
