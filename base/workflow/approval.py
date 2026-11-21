"""退款审批分离（F-07，B-S8 T04）：发起与审批角色分离，自批自签权限层禁止。

specs/m3-batch-bs8s9 specs.md S4 / design §3 / 铁律 7（E7）：
- 权限校验：审批主体必须具有 admin:approve（RBAC 仅 admin 用户；service 白名单
  不含=svc 审批一律拒绝）——authorize 失败即 ApprovalError（fail closed）；
- 绑定校验：refund 发起主体（refunds.initiator）≠审批主体（principal_id）；
  initiator 缺失=发起不可证 → 同样拒绝（自批自签与代批不可区分时宁拒）；
- 双重防线：端点层 require_auth("admin:approve") 先拦（403+denied 审计），
  本模块 approve_refund 再校验（防非端点路径绕过）。

审批效果：refunds.status → 'approved'（人工审批放行记录；design §1 status 枚举
executed|rolled_back|disputed 之外新增第四值，加值演进，RETURN 偏差清单申报）。
时钟注入：全部时间取注入 now（契约 §3）。
"""
import datetime

from base.tenants.rbac import authorize
from base.workflow.closure import iso

APPROVED_STATUS = "approved"


class ApprovalError(Exception):
    """审批拒绝（权限不足/自批自签/发起不可证）；message 不含堆栈/密钥。"""


def approve_refund(db, request_id: str, approver: dict,
                   now: datetime.datetime) -> dict:
    """审批退款请求：权限+绑定双校验，通过则 refunds.status='approved'。

    退款不存在 → KeyError（调用方映射 404 存在性不泄漏）；
    审批被拒 → ApprovalError（调用方映射 403 E_FORBIDDEN）。
    """
    row = db.execute("SELECT status, initiator FROM refunds WHERE request_id=?",
                     (request_id,)).fetchone()
    if row is None:
        raise KeyError(f"退款请求不存在: {request_id!r}")
    status, initiator = row
    # 1) 权限层：审批主体必须持 admin:approve（svc 白名单不含 → svc 审批拒绝）
    if not authorize(approver, "admin:approve"):
        raise ApprovalError("审批权限不足（admin:approve 仅 admin 用户）")
    # 2) 绑定校验：发起主体不可证或与审批主体相同 → 拒绝（E7 自批自签）
    if not initiator:
        raise ApprovalError("发起主体不可证，拒绝审批（fail closed）")
    if initiator == approver.get("principal_id"):
        raise ApprovalError("自批自签禁止（发起主体=审批主体）")
    # 3) 状态守卫（SEC1 T09/D3=proposal #15）：executed/rolled_back/approved
    # 不可改 approved——审批只作用于争议态放行（审计 Should 15 修复）
    if status in ("executed", "rolled_back", "approved"):
        raise ApprovalError(f"状态 {status} 不可审批（状态守卫：仅争议态可放行）")
    db.execute("UPDATE refunds SET status=? WHERE request_id=?",
               (APPROVED_STATUS, request_id))
    db.commit()
    return {"request_id": request_id, "status": APPROVED_STATUS,
            "previous_status": status, "approved_by": approver.get("principal_id"),
            "approved_at": iso(now)}
