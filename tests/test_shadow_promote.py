"""S5 shadow promote 真实切正式（SEC1 T04，specs/sec1-safety-hardening specs.md
S5/design §2；审计 ROUND2 Should 20/探针 ⑦）。

对抗面：promote 前只写审计不改库态（假动作——live 探针 2.4：promote 200 后
shadow_mode 仍 1）；修复=同事务 UPDATE tenant_config SET shadow_mode=0+端点级
不证——promote 后真实库态=0、后续 chat 链路真实脱离影子（零影子标注/正常计量）；
未达标报告仍拒 422；审计 shadow_promoted 形状逐字（既有语义零改动）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.workflow.shadow import ensure_shadow_columns  # noqa: E402
from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT, audit_rows, jbody, login, post, reset_state, start_server,
    stop_server,
)

PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
TENANT1_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")
GOOD_REPORT = "shadow_report_sec1-t04-good.md"

GOOD_TEXT = """# 影子模式反事实报告（retail_demo_1）｜合成演示数据 · 规则替身/模型判定链路 dry-run（影子期零计量零外发）

- tenant_id=retail_demo_1
- shadow_threshold=0.8
- 自动解决率=resolved 120/136=auto_resolve_rate=88.2%
- 误判率=判定≠期望 0/136=mismatch_rate=0.0%
- recommendation=promote
"""


def _write_good_report():
    path = os.path.join(REPO_ROOT, "exports", GOOD_REPORT)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(GOOD_TEXT)
    return path


def _remove_good_report():
    """用后即清（夹具卫生）：exports 残留会被 accept_shadow 检查 3 的
    reports[-1] 拾取污染端到端报告选择（sec1 > 2026 字典序）。"""
    p = os.path.join(REPO_ROOT, "exports", GOOD_REPORT)
    if os.path.exists(p):
        os.remove(p)


def _platform_mode(tenant):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        ensure_shadow_columns(conn)
        return conn.execute(
            "SELECT shadow_mode FROM tenant_config WHERE tenant_id=?",
            (tenant,)).fetchone()[0]
    finally:
        conn.close()


def _set_shadow(tenant, mode):
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        ensure_shadow_columns(conn)
        conn.execute("UPDATE tenant_config SET shadow_mode=? WHERE tenant_id=?",
                     (mode, tenant))
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(scope="module")
def base():
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    reset_state()
    _set_shadow("retail_demo_1", 0)
    return base


def test_promote_flips_real_shadow_mode_zero(fresh):
    """探针 ⑦：promote 200 → tenant_config.shadow_mode=0 真实生效（非只写审计）。"""
    _write_good_report()
    try:
        _set_shadow("retail_demo_1", 1)
        assert _platform_mode("retail_demo_1") == 1  # 前置=影子态
        admin = login(fresh, "admin_1", "Admin-Demo-2026")
        st, raw = post(fresh, "/api/shadow/promote", token=admin,
                       body={"report": GOOD_REPORT})
        assert st == 200 and jbody(raw)["ok"] is True
        assert _platform_mode("retail_demo_1") == 0  # 真实库态翻转
        promoted = [r for r in audit_rows() if r.get("step") == "shadow_promoted"]
        assert len(promoted) == 1  # 审计形状不变（1 行旁路事件）
    finally:
        _remove_good_report()


def test_promoted_chat_is_really_out_of_shadow(fresh):
    """promote 后 chat 链路真实脱离影子：零 shadow 键/零前缀+正常计量。"""
    _write_good_report()
    try:
        _set_shadow("retail_demo_1", 1)
        admin = login(fresh, "admin_1", "Admin-Demo-2026")
        st, raw = post(fresh, "/api/chat", token=admin,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        body = jbody(raw)
        assert body.get("shadow") is True  # 促升前=影子
        assert body["billable"] is False
        st, raw = post(fresh, "/api/shadow/promote", token=admin,
                       body={"report": GOOD_REPORT})
        assert st == 200
        st, raw = post(fresh, "/api/chat", token=admin,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-002"})
        body = jbody(raw)
        assert st == 200
        assert "shadow" not in body  # 促升后=真实脱离影子（响应形状零影子标注）
        assert not body["answer"].startswith("影子建议")
        assert body["billable"] is True  # 正常计量恢复
        db = sqlite3.connect(TENANT1_DB)
        try:
            n = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
        finally:
            db.close()
        assert n == 1  # 促升后计量真实落表（促升前零计量）
        assert _platform_mode("retail_demo_1") == 0
    finally:
        _remove_good_report()


def test_promote_hold_report_still_rejected(fresh):
    """未达标报告仍拒 422（前置校验零放宽）。"""
    hold = os.path.join(REPO_ROOT, "exports", "shadow_report_sec1-t04-hold.md")
    _set_shadow("retail_demo_1", 1)
    with open(hold, "w", encoding="utf-8") as f:
        f.write(GOOD_TEXT.replace("recommendation=promote",
                                  "recommendation=hold"))
    admin = login(fresh, "admin_1", "Admin-Demo-2026")
    st, raw = post(fresh, "/api/shadow/promote", token=admin,
                   body={"report": "shadow_report_sec1-t04-hold.md"})
    assert st == 422 and jbody(raw)["error"]["code"] == "E_VALIDATION"
    assert _platform_mode("retail_demo_1") == 1  # 拒绝=库态不动（fail closed）
    os.remove(hold)
