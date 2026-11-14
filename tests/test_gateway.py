"""B-S4 网关测试（TDD：先写先红；口径=specs/b-m4-gateway specs.md S1–S9 / design §2/§3/§5）。

T02 部分：mock 端点纯函数（回复模板/确定性 usage/单价表 cost_cents 整数分向上取整）
+ HTTP 形状（OpenAI 兼容 POST /v1/chat/completions、synthetic=true）。
mock 端点子进程：127.0.0.1:8001 自起自停，try/finally 必杀，端口占用报错不换端口
（同 tests/helpers 规则，solutions/0005：探针 SO_REUSEADDR）。
"""
import math
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from scripts.mock_model_server import (  # noqa: E402
    COMPLETION_TOKENS_FIXED as completion_tokens_fixed,
    build_reply,
    cost_cents,
    compute_usage,
)
from tests.helpers import mock_chat, start_mock_server, stop_mock_server  # noqa: E402


# ============ 纯函数：回复模板（design §3 逐字） ============

def test_build_reply_contains_synthetic_label():
    r = build_reply("请问订单 SO-1-001 什么时候发货？")
    assert "合成演示数据" in r
    assert r.startswith("MOCK-REPLY: ")
    assert "mock 端点，非真实模型" in r


def test_build_reply_prefix_is_first_40_chars():
    text = "".join(chr(0x4e00 + i) for i in range(60))  # 前 60 个互不相同汉字
    r = build_reply(text)
    assert text[:40] in r
    assert text[41] not in r  # 第 41 字符起截断


def test_build_reply_deterministic():
    assert build_reply("你好") == build_reply("你好")


# ============ 纯函数：确定性 usage（design §3） ============

def test_compute_usage_prompt_tokens_is_char_count():
    assert compute_usage("abcd")["prompt_tokens"] == 4
    assert compute_usage("")["prompt_tokens"] == 0


def test_compute_usage_completion_tokens_fixed():
    assert compute_usage("任意输入")["completion_tokens"] == completion_tokens_fixed
    assert completion_tokens_fixed == 17  # design §3 固定值


# ============ 纯函数：单价表与 cost_cents（整数分向上取整，契约 §4） ============

def test_price_table_quality_is_4x_fast():
    from scripts.mock_model_server import PRICE_TABLE
    for key in ("prompt", "completion"):
        assert PRICE_TABLE["quality"][key] == PRICE_TABLE["fast"][key] * 4


def test_cost_cents_fast_ceil():
    # fast: 1分/1000 prompt + 2分/1000 completion → 1500/1000*1 + 17/1000*2 = 1.534 → ceil 2
    assert cost_cents("fast", 1500, 17) == 2


def test_cost_cents_quality_4x_ceil():
    # quality: 4x → 6.136 → ceil 7
    assert cost_cents("quality", 1500, 17) == 7


def test_cost_cents_zero_tokens_zero_cost():
    assert cost_cents("fast", 0, 0) == 0


def test_cost_cents_always_integer():
    for pt in (0, 1, 999, 1000, 1001):
        for ct in (0, 17, 2000):
            for tier in ("fast", "quality"):
                v = cost_cents(tier, pt, ct)
                assert isinstance(v, int) and v == math.ceil(v)


# ============ HTTP 形状：OpenAI 兼容端点（子进程自起自停） ============

def test_mock_endpoint_openai_shape():
    proc = start_mock_server()
    try:
        text = "查一下 SO-1-001 的物流"
        resp = mock_chat(text)
        content = resp["choices"][0]["message"]["content"]
        # 回复确定性 + 合成标注（specs.md S2）
        assert build_reply(text) == content
        # 确定性 usage：prompt_tokens=输入字符数、completion_tokens=17
        assert resp["usage"]["prompt_tokens"] == len(text)
        assert resp["usage"]["completion_tokens"] == 17
        # OpenAI 兼容字段 + synthetic 标注
        assert resp["object"] == "chat.completion"
        assert resp["choices"][0]["finish_reason"] == "stop"
        assert resp["synthetic"] is True
    finally:
        stop_mock_server(proc)
