"""T03 RBAC 纯函数测试：矩阵逐字对齐 specs.md S3 + 4 主体角色×动作全组合穷举。

M4 T09 扩展第 7 动作 shadow:promote（specs/m4-batch specs.md S3 授权：切正式
仅 admin，svc 机制级硬拒=admin:approve 同款先例）。
REF1 T01 扩展第 8 动作 labels:write（specs/refactor1-batch tasks T01 授权：
labels 直录 admin+agent；viewer/svc 不含。spec 文本"9 动作"为计数笔误——实测
动作全集 7 既有+labels:write=8，按事实集合执行，D-RBAC-1 登记 EXECUTION-NOTES）。"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.tenants.rbac import ROLE_MATRIX, authorize  # noqa: E402


def _user(role):
    return {"principal_type": "user", "principal_id": f"U-{role}", "role": role, "actions": None}


def _svc(actions):
    return {"principal_type": "service", "principal_id": "SA-X", "role": None, "actions": actions}


def _principal(role):
    return _svc(["chat:send"]) if role == "service" else _user(role)


# 逐字对齐 specs.md S3 表（B-S5 C02 加行：knowledge:manage/search，授权迁移）：
# service 行=按白名单（种子白名单 ["chat:send"]）
EXPECTED = {
    ("admin", "chat:send"): True,
    ("admin", "dashboard:view"): True,
    ("admin", "admin:users"): True,
    ("admin", "knowledge:manage"): True,
    ("admin", "knowledge:search"): True,
    ("admin", "admin:approve"): True,  # B-S8 T04 RBAC 加行（design §6 授权）
    ("admin", "shadow:promote"): True,  # M4 T09 RBAC 加行（specs/m4-batch specs.md S3 授权：切正式仅 admin）
    ("admin", "labels:write"): True,  # REF1 T01 RBAC 加行（specs/refactor1-batch tasks T01 授权）
    ("admin", "workorder:manage"): True,  # A M4-2 T01 加行（CHANGE-PLAN-A4-2-v1 ①授权：D-T01-1 用户拍板两行加=admin 入 A 设备工单域，B 行为义务=run_eval 零回归+agent/viewer 字面零 diff）
    ("agent", "chat:send"): True,
    ("agent", "dashboard:view"): True,
    ("agent", "admin:users"): False,
    ("agent", "knowledge:manage"): False,
    ("agent", "knowledge:search"): True,
    ("agent", "admin:approve"): False,  # B-S8 T04：审批分离（仅 admin）
    ("agent", "shadow:promote"): False,  # M4 T09：切正式仅 admin
    ("agent", "labels:write"): True,  # REF1 T01：labels 直录 admin+agent
    ("viewer", "chat:send"): False,
    ("viewer", "dashboard:view"): True,
    ("viewer", "admin:users"): False,
    ("viewer", "knowledge:manage"): False,
    ("viewer", "knowledge:search"): True,
    ("viewer", "admin:approve"): False,  # B-S8 T04：审批分离（仅 admin）
    ("viewer", "shadow:promote"): False,  # M4 T09：切正式仅 admin
    ("viewer", "labels:write"): False,  # REF1 T01：viewer 不含直录
    ("service", "chat:send"): True,
    ("service", "dashboard:view"): False,
    ("service", "admin:users"): False,
    ("service", "knowledge:manage"): False,
    ("service", "knowledge:search"): False,
    ("service", "admin:approve"): False,  # B-S8 T04：svc 白名单不含审批动作
    ("service", "shadow:promote"): False,  # M4 T09：svc 机制级硬拒（白名单误配也拒绝，admin:approve 同款）
    ("service", "quote:approve"): False,  # SEC1 T03：svc 机制级硬拒（铁律 7 扩展=报价签发动作，白名单误配也拒绝）
    ("service", "labels:write"): False,  # REF1 T01：svc 白名单不含（数据驱动 403）
}


@pytest.mark.parametrize(
    "role,action,expected", [(role, action, expected) for (role, action), expected in EXPECTED.items()]
)
def test_matrix_exhaustive_4_principals_x_8_actions(role, action, expected):
    assert authorize(_principal(role), action) is expected


def test_named_cases_from_tasks():
    assert authorize(_user("admin"), "chat:send") is True
    assert authorize(_user("viewer"), "chat:send") is False
    assert authorize(_user("agent"), "admin:users") is False
    assert authorize(_user("viewer"), "dashboard:view") is True


def test_service_whitelist_outside_and_unknown_action_false():
    assert authorize(_svc(["chat:send"]), "dashboard:view") is False
    assert authorize(_svc(["chat:send"]), "admin:users") is False
    assert authorize(_svc(["chat:send"]), "unknown:action") is False


def test_service_whitelist_is_data_driven_not_hardcoded():
    # 白名单驱动：含 dashboard:view 的 service 放行 dashboard:view（机制证明，非种子特例）
    assert authorize(_svc(["dashboard:view"]), "dashboard:view") is True
    assert authorize(_svc([]), "chat:send") is False


def test_fail_closed_unknown_role_type_or_none():
    assert authorize(_user("boss"), "chat:send") is False
    assert authorize({"principal_type": "robot", "actions": ["chat:send"]}, "chat:send") is False
    assert authorize(None, "chat:send") is False


def test_role_matrix_literal_matches_design_section3():
    # M4 T09：admin 加行 shadow:promote（specs/m4-batch specs.md S3 授权，
    # 断言影响面执行中发现同族字面矩阵断言同步——0013 课二）；
    # REF1 T01：labels:write 加行（admin+agent，tasks T01 授权）；
    # A M1 T02：knowledge_engineer/approver 两行（specs/a-m1-skeleton specs.md S2
    # 授权加行，tasks T02；B 三角色行零改动守护=tests/factory/test_factory_rbac.py）
    # A M4-1 T06：A 两行加值 quote:write/quote:approve（specs/a-m4-1-cpq
    # tasks T06+CHANGE-PLAN-A4-CPQ-v1 ③，A M1 预留位兑现；B 三角色行零 diff）
    # A M4-2 T01：workorder:manage 加值（CHANGE-PLAN-A4-2-v1 ①授权，
    # D-T01-1 用户拍板 2026-11-21=knowledge_engineer+admin 两行加；approver/
    # agent/viewer 不持——admin 行加值走 M4 T09/REF1 T01 严格化同步先例）
    assert ROLE_MATRIX == {
        "admin": {"chat:send", "dashboard:view", "admin:users",
                  "knowledge:manage", "knowledge:search", "admin:approve",
                  "shadow:promote", "labels:write", "workorder:manage"},
        "agent": {"chat:send", "dashboard:view", "knowledge:search",
                  "labels:write"},
        "viewer": {"dashboard:view", "knowledge:search"},
        "knowledge_engineer": {"knowledge:manage", "knowledge:search",
                               "chat:send", "dashboard:view", "quote:write",
                               "workorder:manage"},
        "approver": {"chat:send", "dashboard:view", "quote:approve"},
    }
