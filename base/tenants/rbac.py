"""RBAC 权限矩阵（切片 2 design §3 逐字）：authorize 纯函数。

user→ROLE_MATRIX[role]；service→actions 白名单（service 不进 ROLE_MATRIX，
白名单从 auth_tokens.actions 读，数据驱动）。未知角色/未知主体类型/None
一律 False（fail closed）。矩阵为本切片口径（Demo 薄层，specs.md S3）。
B-S5（CHANGE-PLAN-B5-ADJ-v1 C02 授权加行）：knowledge:manage（admin only）/
knowledge:search（admin/agent/viewer；service 白名单不含=svc ✗）。
"""

ROLE_MATRIX = {  # role → set(actions)
    "admin": {"chat:send", "dashboard:view", "admin:users",
              "knowledge:manage", "knowledge:search"},
    "agent": {"chat:send", "dashboard:view", "knowledge:search"},
    "viewer": {"dashboard:view", "knowledge:search"},
}


def authorize(principal, action: str) -> bool:
    """纯函数：principal（auth 核心返回形状）× action → 是否放行。"""
    if not isinstance(principal, dict):
        return False
    ptype = principal.get("principal_type")
    if ptype == "user":
        return action in ROLE_MATRIX.get(principal.get("role"), set())
    if ptype == "service":
        actions = principal.get("actions") or []
        return action in actions
    return False
