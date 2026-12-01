"""测试级时钟夹具（design §10 契约 §3：验收以 env 固定钟端到端可复现）。

背景：test_statement_endpoint_csv_summary_tiers_disputed_shadow_note 的
种子数据与 month 查询写死 2026-11；真实时钟跨月后 chat 计量行落入下月窗口，
被对账单自然月过滤，断言红。此处仅对该用例注入固定钟（回到种子所在月），
不改任何断言、不改被测代码语义——让测试按自身设定的时间语境复现。

夹具 autouse 但按 nodeid 精准匹配；其余用例零环境改动（含 test_clock 的
real/fixed 覆盖）。start_server 起的 uvicorn 子进程继承本进程 env，
审计时钟收拢后（base/audit/log.py 走 base.clock.now）固定钟对该用例生效。
"""
import os

import pytest

_TARGET = "test_statement_endpoint_csv_summary_tiers_disputed_shadow_note"
_FIXED_TS = "2026-11-30T23:00:00"
_KEYS = ("CLOCK_SOURCE", "CLOCK_FIXED_TS")


@pytest.fixture(autouse=True)
def _billing_statement_fixed_clock(request):
    if request.node.name != _TARGET:
        yield
        return
    saved = {k: os.environ.get(k) for k in _KEYS}
    os.environ["CLOCK_SOURCE"] = "fixed"
    os.environ["CLOCK_FIXED_TS"] = _FIXED_TS
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
