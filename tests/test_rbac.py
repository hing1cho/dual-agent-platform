"""T03 RBAC 纯函数测试：矩阵逐字对齐 specs.md S3 + 4 主体角色×动作全组合穷举。

M4 T09 扩展第 7 动作 shadow:promote（specs/m4-batch specs.md S3 授权：切正式
仅 admin，svc 机制级硬拒=admin:approve 同款先例）。"""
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
    ("agent", "chat:send"): True,
    ("agent", "dashboard:view"): True,
    ("agent", "admin:users"): False,
    ("agent", "knowledge:manage"): False,
    ("agent", "knowledge:search"): True,
    ("agent", "admin:approve"): False,  # B-S8 T04：审批分离（仅 admin）
    ("agent", "shadow:promote"): False,  # M4 T09：切正式仅 admin
    ("viewer", "chat:send"): False,
    ("viewer", "dashboard:view"): True,
    ("viewer", "admin:users"): False,
    ("viewer", "knowledge:manage"): False,
    ("viewer", "knowledge:search"): True,
    ("viewer", "admin:approve"): False,  # B-S8 T04：审批分离（仅 admin）
    ("viewer", "shadow:promote"): False,  # M4 T09：切正式仅 admin
    ("service", "chat:send"): True,
    ("service", "dashboard:view"): False,
    ("service", "admin:users"): False,
    ("service", "knowledge:manage"): False,
    ("service", "knowledge:search"): False,
    ("service", "admin:approve"): False,  # B-S8 T04：svc 白名单不含审批动作
    ("service", "shadow:promote"): False,  # M4 T09：svc 机制级硬拒（白名单误配也拒绝，admin:approve 同款）
}


@pytest.mark.parametrize(
    "role,action,expected", [(role, action, expected) for (role, action), expected in EXPECTED.items()]
)
def test_matrix_exhaustive_4_principals_x_7_actions(role, action, expected):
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
    # 断言影响面执行中发现同族字面矩阵断言同步——0013 课二）
    assert ROLE_MATRIX == {
        "admin": {"chat:send", "dashboard:view", "admin:users",
                  "knowledge:manage", "knowledge:search", "admin:approve",
                  "shadow:promote"},
        "agent": {"chat:send", "dashboard:view", "knowledge:search"},
        "viewer": {"dashboard:view", "knowledge:search"},
    }
