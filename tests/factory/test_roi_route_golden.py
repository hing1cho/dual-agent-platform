"""#20 ROI 看板路由接数红测（I-3 / CHANGE-PLAN-REFREEZE-AUDIT-FIX-v1）。

路由级端到端（项目既有 API 夹具：subprocess uvicorn + urllib；helpers 明令禁用
TestClient——httpx 不在锁文件，零新依赖）：
- 注入 ROI_GOLDEN_RESULTS_PATH 指向 docs/eval/golden_replay-GA60.json →
  GET /api/roi 与 /api/roi/view 的 knowledge_hit_rate **出数带 n=24**；
- 无指针 → 既有 suspended 逐位不变（默认行为零漂移）；
- key 不落文件/日志（本测试只读 replay JSON，不触 key）。

口径：G-A60 replay n=24 可答题（剔除应拒答 24），Demo 口径 frozen≠生产达标；
与 refusal_rate runtime 口径并记不互算（0011 课一，铁律 9 标注在场）。
"""
import contextlib
import json
import os
import sys

import pytest  # noqa: E402（fixture 装饰器消费）

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

from tests.helpers import (  # noqa: E402
    BASE, REPO_ROOT as H_REPO, get, jbody, login, reset_state, start_server,
    stop_server,
)

REPLAY = os.path.join(H_REPO, "docs", "eval", "golden_replay-GA60.json")
ENV_KEY = "ROI_GOLDEN_RESULTS_PATH"


@contextlib.contextmanager
def _roi_service(with_pointer: bool):
    """起停路由服务，指针只在有指针用例注入（子进程继承 os.environ）。"""
    old = os.environ.pop(ENV_KEY, None)
    try:
        if with_pointer:
            assert os.path.isfile(REPLAY), f"replay 产物缺失: {REPLAY}"
            os.environ[ENV_KEY] = REPLAY
        proc = start_server()
        try:
            reset_state()
            yield login(BASE, "knowledge_engineer_1", "KE-Demo-2026")
        finally:
            stop_server(proc)
    finally:
        os.environ.pop(ENV_KEY, None)
        if old is not None:
            os.environ[ENV_KEY] = old


def test_api_roi_emits_knowledge_hit_with_pointer():
    """有指针：/api/roi 出数带 value/numerator/denominator/source，分母=24。"""
    with _roi_service(True) as token:
        st, raw = get(BASE, "/factory/api/roi", token=token)
        assert st == 200, f"路由失败: {st} {raw[:200]}"
        khr = jbody(raw)["metrics"]["knowledge_hit_rate"]
    assert "value" in khr and "status" not in khr, f"应出数，实际={khr}"
    assert khr["numerator"] == 24 and khr["denominator"] == 24, (
        f"分母=可答题数 24（剔除应拒答 24），实际={khr}")
    assert abs(khr["value"] - 1.0) < 1e-9
    assert khr["source"] and "G-A60 replay" in khr["source"]


def test_api_roi_view_renders_live_state_with_pointer():
    """有指针：/api/roi/view 出数态渲染值+n+来源（既有 HTML 两态段复用）。"""
    with _roi_service(True) as token:
        st, html = get(BASE, "/factory/api/roi/view", token=token)
        assert st == 200, f"路由失败: {st} {html[:200]}"
    if isinstance(html, bytes):
        html = html.decode("utf-8")
    assert "n=24/24" in html, "看板出数态须渲染 n=24"
    assert "100.0%" in html, "看板出数态须渲染值"
    assert "来源=" in html and "G-A60 replay" in html
    assert "合成演示数据" in html, "铁律 1 标注在场"


def test_api_roi_default_falls_back_suspended():
    """无指针：/api/roi 回落 suspended+reason（默认行为逐位不变）。"""
    with _roi_service(False) as token:
        st, raw = get(BASE, "/factory/api/roi", token=token)
        assert st == 200, f"路由失败: {st} {raw[:200]}"
        khr = jbody(raw)["metrics"]["knowledge_hit_rate"]
    assert khr["status"] == "suspended" and khr["reason"]
    assert "value" not in khr, "无指针不得出数（默认行为零漂移）"
