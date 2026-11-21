"""RBAC 权限矩阵（切片 2 design §3 逐字）：authorize 纯函数。

user→ROLE_MATRIX[role]；service→actions 白名单（service 不进 ROLE_MATRIX，
白名单从 auth_tokens.actions 读，数据驱动）。未知角色/未知主体类型/None
一律 False（fail closed）。矩阵为本切片口径（Demo 薄层，specs.md S3）。
B-S5（CHANGE-PLAN-B5-ADJ-v1 C02 授权加行）：knowledge:manage（admin only）/
knowledge:search（admin/agent/viewer；service 白名单不含=svc ✗）。
B-S8（specs/m3-batch-bs8s9 design §6 授权加行，T04）：admin:approve（admin only；
service 白名单不含=svc 审批一律拒绝——审批分离 F-07/E7）。
M4（specs/m4-batch specs.md S3 授权加行，T09）：shadow:promote（切正式仅 admin；
svc 机制级硬拒=admin:approve 同款）。
REF1（specs/refactor1-batch tasks T01 授权加行）：labels:write（labels 直录；
admin+agent；viewer 矩阵不含、svc 数据驱动白名单不含=403，无机制级硬拒需要）。
A M1（specs/a-m1-skeleton specs.md S2/design §2 授权加行，tasks T02）：行业两角色
knowledge_engineer（knowledge:manage/search/chat:send/dashboard:view）/approver
（chat:send/dashboard:view；报价审批动作=A M4 接入时定名，M1 不授予）——B 侧三角色
行零改动（加行不改行），tests/factory/test_factory_rbac.py B 子矩阵零改动守护。
A M4-1（specs/a-m4-1-cpq tasks T06+CHANGE-PLAN-A4-CPQ-v1 ③ 授权，2026-11-20
用户批准——A M1 预留位兑现）：knowledge_engineer+quote:write（询盘/草稿/回流
发起）/approver+quote:approve（报价签发；发起与审批分离=铁律 7：两动作互斥
跨行，knowledge_engineer 不持 quote:approve、approver 不持 quote:write）——
B 三角色行零 diff（加值不改行）。
A M4-2（specs/a-m4-2-ops-team-roi tasks T01+CHANGE-PLAN-A4-2-v1 ① 授权，
2026-11-21 用户批准）：workorder:manage（A 设备工单域动作，域语义独立不复用
knowledge:manage——0003"行业词进包机制进控制面"域隔离精神）加行
knowledge_engineer+admin（D-T01-1 用户拍板 2026-11-21：admin=A/B 共用角色行
加值，B 行为义务=run_eval 零回归+agent/viewer 字面零 diff）；approver/svc
不持。
SEC1（specs/sec1-safety-hardening tasks T03+CHANGE-PLAN-SEC1-v1 ② 授权，
2026-11-21 用户批准）：机制级硬拒元组加值 quote:approve——service 主体
结构性禁签发报价（铁律 7 审批分离扩展到报价动作；审计 Must 8：svc 白名单
误配 quote:approve 可签发=缺口修复）。user 路径矩阵零 diff（approver 仍
持 quote:approve=既有 A M4-1 口径逐字）。
"""

ROLE_MATRIX = {  # role → set(actions)
    "admin": {"chat:send", "dashboard:view", "admin:users",
              "knowledge:manage", "knowledge:search", "admin:approve",
              "shadow:promote", "labels:write",
              "workorder:manage"},  # M4 T09 加行+REF1 T01 labels:write+A M4-2 T01 workorder:manage（D-T01-1）
    "agent": {"chat:send", "dashboard:view", "knowledge:search",
              "labels:write"},  # REF1 T01 加行（specs/refactor1-batch tasks T01）
    "viewer": {"dashboard:view", "knowledge:search"},
    "knowledge_engineer": {"knowledge:manage", "knowledge:search",
                           "chat:send", "dashboard:view",
                           "quote:write",
                           "workorder:manage"},  # A M1 T02+A M4-1 T06 quote:write+A M4-2 T01 workorder:manage（CHANGE-PLAN-A4-2-v1 ①）
    "approver": {"chat:send", "dashboard:view",
                 "quote:approve"},  # A M1 T02 加行+A M4-1 T06 quote:approve（A M1 预留位兑现，铁律 7 发起审批分离）
}


def authorize(principal, action: str) -> bool:
    """纯函数：principal（auth 核心返回形状）× action → 是否放行。

    例外（B-S8 T04，铁律 7 零例外）：admin:approve 为机制级 admin-only——
    service 主体即使白名单误配也一律拒绝（审批分离结构性保证，防自批自签）。
    """
    if not isinstance(principal, dict):
        return False
    ptype = principal.get("principal_type")
    if ptype == "user":
        return action in ROLE_MATRIX.get(principal.get("role"), set())
    if ptype == "service":
        if action in ("admin:approve", "shadow:promote", "quote:approve"):
            return False  # 审批/切正式/报价签发动作仅 user 角色行（铁律 7，机制级
            # fail closed，svc 白名单误配也拒绝——M4 T09 shadow:promote 同款先例；
            # SEC1 T03 quote:approve 加值=审计 Must 8 修复，CHANGE-PLAN-SEC1-v1 ②）
        actions = principal.get("actions") or []
        return action in actions
    return False
