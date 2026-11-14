#!/usr/bin/env python3
"""mock OpenAI 兼容模型端点（B-S4，design §3）：仅标准库，仅监听 127.0.0.1。

- 零 key、零真实出站：代码中无任何真实云端点 URL；不校验也不接收真实凭据
  （Authorization 头仅忽略）。测试/验收由脚本 subprocess 自起自停。
- POST /v1/chat/completions：确定性回复（含"合成演示数据"字样）+ 确定性 usage。
- 单价表（合成演示值，本文件唯一来源）：
    fast    = 1 分/1000 prompt token + 2 分/1000 completion token
    quality = 4 倍（4 分/1000 prompt + 8 分/1000 completion）
  cost_cents 整数分向上取整（整数分纪律，契约 §4）。
"""
import json
import math
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
MOCK_PORT = 8001

# 单价表（合成演示值）：单位=分/1000 token；quality=fast×4（design §3）
PRICE_TABLE = {
    "fast": {"prompt": 1, "completion": 2},
    "quality": {"prompt": 4, "completion": 8},
}

COMPLETION_TOKENS_FIXED = 17  # design §3：completion tokens 固定值


def build_reply(user_text: str) -> str:
    """确定性回复：MOCK-REPLY: <用户消息前 40 字符>（合成演示数据，mock 端点，非真实模型）。"""
    return f"MOCK-REPLY: {user_text[:40]}（合成演示数据，mock 端点，非真实模型）"


def compute_usage(prompt_text: str) -> dict:
    """确定性 usage：prompt_tokens=输入字符数；completion_tokens=固定值。"""
    return {"prompt_tokens": len(prompt_text), "completion_tokens": COMPLETION_TOKENS_FIXED}


def cost_cents(tier: str, prompt_tokens: int, completion_tokens: int) -> int:
    """整数分向上取整：tokens/1000×单价，合计后一次 ceil（契约 §4 只在签发层取整）。"""
    p = PRICE_TABLE[tier]
    raw = (prompt_tokens / 1000) * p["prompt"] + (completion_tokens / 1000) * p["completion"]
    return math.ceil(raw)


def _prompt_text(payload: dict) -> str:
    """拼接 OpenAI messages 全部 content 为计费 prompt 文本（确定性）。"""
    parts = [m.get("content") or "" for m in payload.get("messages", [])]
    return "\n".join(parts)


class MockHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path.rstrip("/") != "/v1/chat/completions":
            self._send(404, {"error": {"message": f"unknown path {self.path}"}})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except ValueError:
            self._send(400, {"error": {"message": "invalid json"}})
            return
        messages = payload.get("messages") or []
        user_text = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user_text = m.get("content") or ""
                break
        usage = compute_usage(_prompt_text(payload))
        self._send(200, {
            "id": "chatcmpl-mock-0001",
            "object": "chat.completion",
            "created": 1763136000,  # 固定值（合成演示，非真实时间语义）
            "model": payload.get("model") or "mock",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": build_reply(user_text)},
                "finish_reason": "stop",
            }],
            "usage": {**usage, "total_tokens": usage["prompt_tokens"] + usage["completion_tokens"]},
            "synthetic": True,
        })

    def _send(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # 静默访问日志（测试输出干净）
        pass


def main():
    server = HTTPServer((HOST, MOCK_PORT), MockHandler)
    print(f"mock model endpoint on http://{HOST}:{MOCK_PORT}（合成演示数据，仅 127.0.0.1）",
          flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
