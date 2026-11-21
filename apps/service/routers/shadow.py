"""shadow 域路由（REF1 T08，specs/refactor1-batch design §3 ④）：切正式端点。

端点原文自 main.py 逐字搬移（S3：行为/审计形状/错误包络/存在性不泄漏逐位不变）。
"""
import os
import re

from fastapi import APIRouter, Depends, Request

from apps.service.deps import (
    AUDIT_PATH,
    _error_response,
    _platform_conn,
    _request_id,
    require_auth,
)
from base.audit.log import log_step

router = APIRouter()


@router.post("/api/shadow/promote")
async def shadow_promote(req: Request,
                         principal: dict = Depends(require_auth("shadow:promote"))):
    """切正式（specs/m4-batch specs.md S3/design §3，tasks T09；FR-B10）。

    RBAC=shadow:promote（仅 admin；svc 机制级硬拒，rbac.py）；前置=影子报告存在
    且达标（recommendation=promote）且属本租户（报告 tenant_id 行核验）；确认写
    旁路审计 step=shadow_promoted detail={"tenant_id","threshold","report"}
    （契约 §6 加 step 第 8 例，design §3 形状逐字；同 sla_breach 先例
    request_id=None 不计入请求链路、不写 trace）；阈值=tenant_config.
    shadow_threshold（可配）。422/403 口径照契约 §2（422 不写审计；403 恰 1 行
    denied 由 require_auth 写）。
    """
    request_id = _request_id(req)
    try:
        body = await req.json()
    except Exception:
        return _error_response("E_VALIDATION", request_id, "请求体必须为 JSON")
    report_name = body.get("report") if isinstance(body, dict) else None
    if not isinstance(report_name, str) or not re.fullmatch(
            r"shadow_report_[A-Za-z0-9_.\-]+\.md", report_name):
        return _error_response("E_VALIDATION", request_id,
                               "report 参数非法（须为 exports/ 下影子报告文件名）")
    report_path = os.path.join("exports", report_name)
    if not os.path.exists(report_path):
        return _error_response("E_VALIDATION", request_id,
                               "影子报告不存在（须先生成并达标）")
    tenant_id = principal["tenant_id"]
    with open(report_path, encoding="utf-8") as f:
        text = f.read()
    if f"tenant_id={tenant_id}" not in text:
        return _error_response("E_VALIDATION", request_id, "影子报告不属本租户")
    if "recommendation=promote" not in text:
        return _error_response("E_VALIDATION", request_id,
                               "影子报告未达标（recommendation=hold），不许切正式")
    from base.workflow.shadow import shadow_config
    conn = _platform_conn()
    try:
        threshold = shadow_config(conn, tenant_id)["threshold"]
        # S5（SEC1 T04）：切正式=真实库态翻转——同连接同事务 UPDATE
        # tenant_config SET shadow_mode=0（审计 shadow_promoted 行紧随其后，
        # 形状逐字不变；审计 Must/Should 20：promote 只写审计不改库态=假动作修复；
        # accept_shadow 检查随之严格化=先写库态后断言真实 mode，去手工 UPDATE
        # 验证手段）
        conn.execute("UPDATE tenant_config SET shadow_mode=0 WHERE tenant_id=?",
                     (tenant_id,))
        conn.commit()
    finally:
        conn.close()
    log_step(None, tenant_id, None, "shadow_promoted",
             {"tenant_id": tenant_id, "threshold": threshold,
              "report": report_name}, path=AUDIT_PATH)
    return {"ok": True, "tenant_id": tenant_id, "threshold": threshold,
            "report": report_name, "request_id": request_id, "synthetic": True}
