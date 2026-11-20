"""T03 设备工单状态机测试（specs/a-m4-2-ops-team-roi S2/design §2；TDD 先写先红）。

MW-<租户号>-<4 位序>（契约 §1 精神，与 A M3 补录工单 WO- 不撞）；状态机纯函数
穷举（合法迁移表+全部非法迁移 IllegalTransition）；双步办结门（未 fix_confirmed
直接 close=IllegalTransition，缺回访不闭合）；时钟全注入（created_at/
fix_confirmed_at/closed_at=注入 now，apps/factory 零系统取时）；跨租户/不存在
同响应（WorkOrderNotFound——存在性不泄漏，QuoteNotFound 先例同款）。

纯函数段无 I/O；种子段用 tmp_path 隔离（test_factory_rbac 同口径）。域隔离：
B closure.py 零 import、与 A M3 replenish（WO-）零混用（衔接仅一处=T04 拒答
转补录 replenish.open_ticket 复用）。
"""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

NOW = "2026-11-21T09:00:00"
NOW2 = "2026-11-21T10:00:00"
NOW3 = "2026-11-21T11:00:00"


def _conn(tmp_path):
    from apps.factory.workorder import ensure_workorder_schema
    conn = sqlite3.connect(str(tmp_path / "wo.db"))
    ensure_workorder_schema(conn)
    return conn


# ---------- 状态机穷举（纯函数，design §2 冻结状态集） ----------


def test_transition_exhaustive():
    """合法迁移表穷举：reported→[diagnose|confirm_fix]、diagnosed→[diagnose|
    confirm_fix]、fix_confirmed→[close_visit]、closed=终态；非法迁移全部
    IllegalTransition（4 状态×4 事件全组合覆盖）。"""
    from apps.factory.workorder import (
        STATES,
        TRANSITIONS,
        IllegalTransition,
        transition_workorder,
    )
    assert STATES == ("reported", "diagnosed", "fix_confirmed", "closed")
    legal = {
        ("reported", "diagnose"): "diagnosed",
        ("reported", "confirm_fix"): "fix_confirmed",
        ("diagnosed", "diagnose"): "diagnosed",
        ("diagnosed", "confirm_fix"): "fix_confirmed",
        ("fix_confirmed", "close_visit"): "closed",
    }
    for (state, event), target in legal.items():
        assert TRANSITIONS[state][event] == target
        assert transition_workorder(state, event) == target
    for state in STATES:
        for event in ("diagnose", "confirm_fix", "close_visit", "unknown"):
            if (state, event) in legal:
                continue
            with pytest.raises(IllegalTransition):
                transition_workorder(state, event)
    with pytest.raises(IllegalTransition):
        transition_workorder("unborn_state", "diagnose")


def test_two_step_close_gate():
    """S2 双步办结门反题：reported/diagnosed 直接 close_visit=IllegalTransition
    （缺处置确认不闭合）；仅 fix_confirmed 可 close；closed 无出口（终态）。"""
    from apps.factory.workorder import IllegalTransition, transition_workorder
    for state in ("reported", "diagnosed"):
        with pytest.raises(IllegalTransition):
            transition_workorder(state, "close_visit")
    assert transition_workorder("fix_confirmed", "close_visit") == "closed"


# ---------- 模块级 CRUD（注入钟+MW- ID+存在性不泄漏） ----------


def test_create_workorder_mw_id_and_clock(tmp_path):
    """MW-<租户号>-<4 位序> 只增不复用；created_at=注入 now；必填校验 fail closed。"""
    from apps.factory.workorder import (
        WorkOrderNotFound,
        create_workorder,
        get_workorder,
    )
    conn = _conn(tmp_path)
    try:
        w1 = create_workorder(conn, "factory_demo", "EQ-M-001", "主轴温升报警",
                              "req-aaaabbbbcccc", NOW)
        w2 = create_workorder(conn, "factory_demo", "EQ-M-002", "冷却液泄漏",
                              "req-ddddeeeeffff", NOW)
        assert w1["id"] == "MW-0-0001" and w2["id"] == "MW-0-0002"
        assert w1["status"] == "reported"
        assert w1["created_at"] == NOW and w1["fix_confirmed_at"] is None \
            and w1["closed_at"] is None
        assert w1["synthetic"] == 1
        with pytest.raises(ValueError):
            create_workorder(conn, "factory_demo", "", "故障描述", "req-x", NOW)
        with pytest.raises(ValueError):
            create_workorder(conn, "factory_demo", "EQ-M-001", "", "req-x", NOW)
        row = get_workorder(conn, "factory_demo", w1["id"])
        assert row["id"] == w1["id"]
        with pytest.raises(WorkOrderNotFound):
            get_workorder(conn, "factory_demo", "MW-0-9999")
        with pytest.raises(WorkOrderNotFound):
            get_workorder(conn, "retail_demo_1", w1["id"])  # 跨租户同响应
    finally:
        conn.close()


def test_diagnose_confirm_close_lifecycle_and_clock(tmp_path):
    """生命周期：diagnose（fix_plan+citations 落库）→confirm_fix（fix_summary+
    fix_confirmed_at=注入钟）→close_visit（closed_at=注入钟）；closed_at 仅在
    close 后落值（两步门载体）。"""
    from apps.factory.workorder import (
        IllegalTransition,
        apply_diagnosis,
        close_visit,
        confirm_fix,
        create_workorder,
        get_workorder,
    )
    conn = _conn(tmp_path)
    try:
        w = create_workorder(conn, "factory_demo", "EQ-M-003", "进给轴异响",
                             "req-111122223333", NOW)
        d = apply_diagnosis(conn, "factory_demo", w["id"],
                            "检查进给轴联轴器与润滑（合成演示数据）",
                            [{"doc_id": "KB-0-034", "version": 1, "seq": 1,
                              "process": None}], NOW2)
        assert d["status"] == "diagnosed" and d["fix_confirmed_at"] is None
        row = get_workorder(conn, "factory_demo", w["id"])
        assert row["fix_plan"].startswith("检查进给轴")
        assert row["fix_citations"] == [{"doc_id": "KB-0-034", "version": 1,
                                         "seq": 1, "process": None}]
        c = confirm_fix(conn, "factory_demo", w["id"],
                        "更换联轴器并补润滑（合成演示数据）", NOW3)
        assert c["status"] == "fix_confirmed" and c["fix_confirmed_at"] == NOW3 \
            and c["closed_at"] is None
        cl = close_visit(conn, "factory_demo", w["id"], NOW3)
        assert cl["status"] == "closed" and cl["closed_at"] == NOW3
        with pytest.raises(IllegalTransition):
            confirm_fix(conn, "factory_demo", w["id"], "x", NOW3)  # closed 终态
    finally:
        conn.close()


def test_confirm_fix_from_reported_skips_diagnosis(tmp_path):
    """S2：reported→fix_confirmed 合法（S2 逐字 reported/diagnosed→fix_confirmed）。"""
    from apps.factory.workorder import close_visit, confirm_fix, create_workorder
    conn = _conn(tmp_path)
    try:
        w = create_workorder(conn, "factory_demo", "EQ-M-004", "砂轮磨损",
                             "req-444455556666", NOW)
        c = confirm_fix(conn, "factory_demo", w["id"], "更换砂轮（合成演示数据）",
                        NOW2)
        assert c["status"] == "fix_confirmed"
        assert c["fix_plan"] is None and c["fix_citations"] is None  # 未诊断如实
        cl = close_visit(conn, "factory_demo", w["id"], NOW3)
        assert cl["status"] == "closed"
    finally:
        conn.close()


def test_list_workorders_tenant_predicate(tmp_path):
    """列表=tenant 谓词入库查询（本租户全部，id 序确定性）；他租户行不可见。"""
    from apps.factory.workorder import create_workorder, list_workorders
    conn = _conn(tmp_path)
    try:
        create_workorder(conn, "factory_demo", "EQ-M-001", "故障一", "req-a", NOW)
        create_workorder(conn, "factory_demo", "EQ-M-002", "故障二", "req-b", NOW)
        create_workorder(conn, "factory_demo_2", "EQ-M-001", "他租户故障", "req-c", NOW)
        rows = list_workorders(conn, "factory_demo")
        assert [r["id"] for r in rows] == ["MW-0-0001", "MW-0-0002"]
        rows2 = list_workorders(conn, "factory_demo_2")
        assert [r["id"] for r in rows2] == ["MW-2-0001"]
    finally:
        conn.close()


def test_zero_system_clock_calls():
    """时钟注入判据（契约 §3）：workorder.py 零 datetime.now/utcnow 直调。"""
    src = open(os.path.join(REPO_ROOT, "apps", "factory", "workorder.py"),
               encoding="utf-8").read()
    assert "datetime.now" not in src and "utcnow" not in src


# ---------- 种子接线（15 工单 seed=20261121，design §2/tasks T03 预授权） ----------


def test_seed_workorders_15_rows(tmp_path, monkeypatch):
    """seed 系表：factory_demo.db 恰 15 条设备工单（确定性强：MW- 序连续/
    状态分布 4 reported+3 diagnosed+3 fix_confirmed+5 closed/equipment ⊆
    maintenance 包设备 5 台）。"""
    from data.synthetic.seed import main as seed_main
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    pack = json.loads(open(os.path.join(
        REPO_ROOT, "apps", "factory", "packs", "maintenance.json"),
        encoding="utf-8").read())
    equip_ids = {e["equipment_id"] for e in pack["data"]["equipment"]}
    conn = sqlite3.connect(str(tmp_path / "factory_demo.db"))
    try:
        rows = conn.execute(
            "SELECT id, tenant_id, equipment_id, status, fix_summary, created_at,"
            " fix_confirmed_at, closed_at, synthetic FROM factory_workorders"
            " ORDER BY id").fetchall()
        assert len(rows) == 15
        assert [r[0] for r in rows] == [f"MW-0-{i:04d}" for i in range(1, 16)]
        assert all(r[1] == "factory_demo" for r in rows)
        assert all(r[2] in equip_ids for r in rows)
        by_status = {}
        for r in rows:
            by_status[r[3]] = by_status.get(r[3], 0) + 1
        assert by_status == {"reported": 4, "diagnosed": 3,
                             "fix_confirmed": 3, "closed": 5}
        for r in rows:
            if r[3] == "closed":
                assert r[6] and r[7] and r[4]  # 双步门载体齐备
            if r[3] == "fix_confirmed":
                assert r[6] and not r[7]
            if r[3] == "reported":
                assert not r[6] and not r[7]
        assert all(r[8] == 1 for r in rows)
        # factory_demo_2 姊妹库同批重建（双租户全行=CPQ 先例），工单种子同构
        rows2 = sqlite3.connect(str(tmp_path / "factory_demo_2.db")).execute(
            "SELECT COUNT(*) FROM factory_workorders").fetchone()[0]
        assert rows2 == 15
    finally:
        conn.close()
