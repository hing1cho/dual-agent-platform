"""外部动作适配器：明确"未配置不伪执行"的产品边界 + 可插拔接口。

外部动作 = 需要第三方凭据/回调才能产生真实外部副作用的动作：
- carrier_feedback：向承运商（邮政/顺丰等）反馈/改派/拦截
- sms_notify：短信/站内信通知用户
- payment_channel：支付通道退款/冲正
- tax_invoice：税务系统开票
- dispatch_service：外部派工/上门服务

设计：
- 默认所有外部动作 status = not_configured，execute() 返回明确拒绝，绝不发网络请求；
- 凭据到位时，注入 adapter 实现（符合 ExternalAdapter 协议）即可真实执行；
- 任何路径都不谎报"已执行/已反馈"——未配置时只返回 can_execute=False。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class ExternalResult:
    status: str          # not_configured / executed / adapter_error
    action: str
    detail: str
    can_execute: bool
    executed: bool

    def as_dict(self) -> dict:
        return {
            "status": self.status, "action": self.action, "detail": self.detail,
            "can_execute": self.can_execute, "executed": self.executed,
        }


class ExternalAdapter:
    """可插拔外部适配器协议：凭据到位后实现 execute(args)->(ok, detail)。"""

    name: str = ""

    def execute(self, args: dict) -> tuple[bool, str]:
        raise NotImplementedError


# 外部动作能力清单（产品对用户的明确边界）
EXTERNAL_ACTIONS = {
    "carrier_feedback": {
        "zh": "向承运商反馈/改派/拦截",
        "requires": "承运商 API 凭据 + 回调地址",
        "fallback": "已登记转人工交接，由人工联系承运商处理",
    },
    "sms_notify": {
        "zh": "短信/电话通知用户",
        "requires": "短信服务商凭据 + 模板报备",
        "fallback": "已登记站内工单，不发送短信，由人工按渠道通知",
    },
    "payment_channel": {
        "zh": "支付通道退款/冲正",
        "requires": "支付通道商户凭据 + 对账回调",
        "fallback": "仅本地登记退款申请（≤100元可自动登记），真实资金退回由人工走支付通道",
    },
    "tax_invoice": {
        "zh": "税务系统开票/红冲",
        "requires": "税局/开票服务商凭据",
        "fallback": "已登记发票申请，不开票，由人工走税务系统",
    },
    "dispatch_service": {
        "zh": "外部派工/上门服务",
        "requires": "服务商派工系统凭据",
        "fallback": "已登记预约单，不自动派工，由人工派单",
    },
}

# 已注入的适配器（默认空：全部未配置）
_ADAPTERS: dict[str, ExternalAdapter] = {}


def register_adapter(action: str, adapter: ExternalAdapter) -> None:
    """凭据到位时注册真实适配器；未注册的动作永远 not_configured。"""
    if action not in EXTERNAL_ACTIONS:
        raise ValueError(f"未知外部动作: {action}")
    _ADAPTERS[action] = adapter


def can_execute(action: str) -> bool:
    return action in _ADAPTERS


def execute_external(action: str, args: dict) -> ExternalResult:
    """执行外部动作；未配置时明确拒绝，不发起任何网络请求。"""
    if action not in EXTERNAL_ACTIONS:
        return ExternalResult("not_configured", action, "未知外部动作", False, False)
    meta = EXTERNAL_ACTIONS[action]
    adapter = _ADAPTERS.get(action)
    if adapter is None:
        return ExternalResult(
            "not_configured", action,
            f"不支持代办：需要 {meta['requires']}；当前未配置。{meta['fallback']}",
            False, False)
    try:
        ok, detail = adapter.execute(args)
    except Exception as exc:  # noqa: BLE001 - 适配器异常一律不谎报成功
        return ExternalResult("adapter_error", action,
                              f"外部适配器失败：{type(exc).__name__}", True, False)
    return ExternalResult("executed" if ok else "adapter_error", action, detail, True, bool(ok))


def boundary_text(action: str) -> str:
    """给用户看的明确话术（不谎报执行）。"""
    meta = EXTERNAL_ACTIONS.get(action)
    if not meta:
        return "该动作当前不支持自动办理。"
    return f"{meta['zh']}：本系统不支持自动代办（需 {meta['requires']}）。{meta['fallback']}。"
