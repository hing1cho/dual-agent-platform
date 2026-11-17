"""端到端可替换时钟——唯一取钟点（specs/m4-batch design §10，tasks T11，D2=A）。

契约 §3 时钟注入铁律的装配层边界：env CLOCK_SOURCE（缺省 real；=fixed 读
CLOCK_FIXED_TS ISO 字符串；解析失败/非法值=启动即错 fail closed）。
- 地位：base/clock.py=时钟源边界，**不在 grep 口径四个业务目录
  （workflow/orders/eval/billing）内**——业务层既有注入参数零改动
  （reducer/执行器/交接单不变），装配层（apps/service/main.py）全部取钟
  调用点收拢到本模块；地位同装配层豁免但集中单点（design §10 设计注释）。
- 测试价值：pytest/验收以 env 固定钟端到端可复现（审计取证用）；
  real 缺省=既有行为逐字。
"""
import datetime
import os


def now() -> datetime.datetime:
    """按 CLOCK_SOURCE 返回当前时刻（naive 本地，契约 §3 不做时区换算）。"""
    source = os.environ.get("CLOCK_SOURCE", "real")
    if source == "real":
        return datetime.datetime.now()
    if source == "fixed":
        raw = os.environ.get("CLOCK_FIXED_TS")
        try:
            return datetime.datetime.fromisoformat(raw)
        except (TypeError, ValueError) as exc:
            raise RuntimeError(
                "CLOCK_SOURCE=fixed 但 CLOCK_FIXED_TS 解析失败"
                f"（fail closed，启动即错）: {raw!r}") from exc
    raise RuntimeError(f"CLOCK_SOURCE 非法: {source!r}（仅 real|fixed，"
                       "fail closed，启动即错）")
