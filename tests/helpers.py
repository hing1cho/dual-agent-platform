"""API 级测试公共夹具（design §8）：subprocess 起 uvicorn + urllib 客户端。

禁用 starlette TestClient（其依赖 httpx，不在锁文件=清单外依赖）。
执行规则同 accept_skeleton §9：端口占用报错不换端口；SO_REUSEADDR 探针与
uvicorn 绑定条件一致（solutions/0005）；health 轮询 10 秒超时；调用方 try/finally 必杀。
每用例前 reset_state()：重建种子库 + 清空审计日志（reseed+truncate，与验收脚本同源）。
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8000
BASE = f"http://127.0.0.1:{PORT}"


def start_server():
    """起服务并就绪轮询；返回 Popen。端口占用抛 RuntimeError（不换端口）。"""
    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", PORT))
    except OSError:
        raise RuntimeError(f"端口 {PORT} 被占用，请释放后重跑") from None
    finally:
        probe.close()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
                    if json.loads(r.read().decode()).get("ok"):
                        return proc
            except Exception:
                time.sleep(0.2)
        raise RuntimeError("服务 10 秒内未就绪")
    except Exception:
        stop_server(proc)
        raise


def stop_server(proc):
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def reset_state():
    """每用例重置：重建种子库（含 platform.db）+ 清空审计日志。"""
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    # 截断清空代替 os.remove（2026-12-03 伪影根治批：宿主沙箱 shim 拦截 unlink
    # 且每用例删除会累计触发批量守卫；截断语义等价=空文件+0 行审计）。
    # makedirs 先行：CI 全新 checkout 无 logs/（gitignored 不入库），open("w") 不建父目录。
    audit = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
    os.makedirs(os.path.dirname(audit), exist_ok=True)
    with open(audit, "w"):
        pass


def http(base, path, token=None, body=None, method=None, timeout=5):
    """返回 (status, raw_bytes)；原始字节供逐字节比较（存在性不泄漏取证）。"""
    data = json.dumps(body).encode() if body is not None else None
    headers = {}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{base}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def post(base, path, token=None, body=None):
    # D5（CHANGE-PLAN-M2-B6-ADJ-v1 C4 授权）：post 客户端超时 5s→12s——网关双档
    # 降级链最坏 10s > 旧客户端 5s，负载下偶发假红；断言内容零改动。
    if path.endswith("/api/chat"):  # 限流节奏（用户批准 2026-11-15：断言零改动）
        time.sleep(0.3)
    return http(base, path, token=token, body=body, method="POST", timeout=12)


def get(base, path, token=None):
    return http(base, path, token=token, method="GET")


def jbody(raw):
    return json.loads(raw.decode())


def login(base, username, password):
    """用户登录取 token（断言成功，失败即测试夹具错误）。"""
    st, raw = post(base, "/api/auth/login", body={"username": username, "password": password})
    assert st == 200, f"login 失败: {st} {raw[:200]!r}"
    return jbody(raw)["token"]


def audit_rows():
    path = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    return rows


# ============ B-S4：mock 模型端点子进程管理（127.0.0.1:8001 自起自停） ============
# 本文件已在 check_network 白名单（切片 2 T13 登记）；B-S4 网关/mock 测试的网络
# 调用点集中于此，避免白名单扩大（specs/b-m4-gateway design §8：仅追加两文件）。

MOCK_PORT = 8001
MOCK_BASE = f"http://127.0.0.1:{MOCK_PORT}"


def start_mock_server():
    """起 mock 端点并就绪轮询；端口占用抛 RuntimeError（不换端口）；调用方 try/finally 必杀。"""
    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", MOCK_PORT))
    except OSError:
        raise RuntimeError(f"端口 {MOCK_PORT} 被占用，请释放后重跑") from None
    finally:
        probe.close()
    proc = subprocess.Popen(
        [sys.executable, os.path.join("scripts", "mock_model_server.py")],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 10
        body = json.dumps({"model": "mock-fast",
                           "messages": [{"role": "user", "content": "ping"}]}).encode()
        while time.time() < deadline:
            req = urllib.request.Request(f"{MOCK_BASE}/v1/chat/completions", data=body,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=2) as r:
                    json.loads(r.read().decode())
                    return proc
            except Exception:
                time.sleep(0.2)
        raise RuntimeError("mock 端点 10 秒内未就绪")
    except Exception:
        stop_mock_server(proc)
        raise


def stop_mock_server(proc):
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def mock_chat(text, model="mock-fast", timeout=5):
    """POST /v1/chat/completions（OpenAI 兼容）；返回解析后的 JSON。"""
    body = json.dumps({"model": model,
                       "messages": [{"role": "user", "content": text}]}).encode()
    req = urllib.request.Request(f"{MOCK_BASE}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())
