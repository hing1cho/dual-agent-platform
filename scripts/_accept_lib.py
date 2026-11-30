#!/usr/bin/env python3
"""accept 验收脚本共享库（REF1 T11，specs/refactor1-batch specs.md S5/design §5）。

承载 11 个 accept 脚本的公共样板：净态清理（reset_state/clear_logs/端口守护）/
自起自停（start_server/stop_server）/HTTP api 客户端/审计行读取/check() 计数/
EXPECTED_CHECKS footer 自断言（finish）/run_pytest 委托/存在性不泄漏比较工具。
函数体=各 accept 脚本原文搬移归一（多数形状为正）；断言集合逐条守恒零放宽
（铁律 6）——迁移 diff=样板删除+lib 调用，断言文本/检查数不变（审计按迁移 diff
复核）。仅标准库；本文件含 socket./urllib 样板=check_network 白名单登记
（EXECUTION-NOTES T00 预登记：0007 判定式——accept 家族同类 ∧ 只增不减 ∧
可一行回滚 ∧ RETURN 申报；登记≠豁免语义变更）。
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
CALLS_PATH = os.path.join(REPO_ROOT, "logs", "calls.jsonl")
PLATFORM_PATH = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
BASE = "http://127.0.0.1:8000"

RESULTS = []  # check() 计数（每脚本进程内自洽）
EXPECTED_CHECKS = None  # 各脚本 set_expected(n) 登记（finish 自断言用）


def set_expected(n: int) -> None:
    """登记本脚本 EXPECTED_CHECKS（footer 自断言）。"""
    global EXPECTED_CHECKS
    EXPECTED_CHECKS = n


def check(no, desc, ok, extra=""):
    print(f"{'PASS' if ok else 'FAIL'} 检查{no} {desc}" + (f"（{extra}）" if extra else ""))
    RESULTS.append(ok)
    return ok


def finish():
    """footer 自断言（EXPECTED_CHECKS 计数+全过判定+退出码）——11 脚本三形状
    （len assert+all / len!=EXPECTED or not all / sum+len 双判）语义等价归一：
    FAIL ⇔ len≠EXPECTED 或任一 FAIL；文本形状取多数脚本原样。"""
    print(f"\n共 {len(RESULTS)} 项检查，{sum(RESULTS)} 项 PASS（期望 {EXPECTED_CHECKS}）")
    assert len(RESULTS) == EXPECTED_CHECKS, \
        f"实际检查数 {len(RESULTS)} != EXPECTED_CHECKS {EXPECTED_CHECKS}"
    if all(RESULTS):
        print("验收结论：全部 PASS")
        sys.exit(0)
    print("验收结论：存在 FAIL")
    sys.exit(1)


def api(path, payload=None, method=None, token=None, raw=False, base=None):
    if path == "/api/chat":  # 限流节奏（用户批准 2026-11-15：种子 rps=5 与既有连发冲突，断言零改动）
        time.sleep(0.3)
    url = f"{base or BASE}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read()
            return r.status, (body if raw else json.loads(body.decode()))
    except urllib.error.HTTPError as e:
        body = e.read()
        return e.code, (body if raw else json.loads(body.decode()))


def jsonl_rows(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def audit_rows(rid=None):
    rows = jsonl_rows(AUDIT_PATH)
    return rows if rid is None else [r for r in rows if r.get("request_id") == rid]


def denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def denied_delta(before):
    return denied_count() - before


def envelope_ok(body):
    return (isinstance(body, dict) and set(body) == {"error"}
            and set(body["error"]) == {"code", "message", "request_id"}
            and body["error"]["code"].startswith("E_"))


def norm(raw: bytes) -> bytes:
    """逐字节比较用：归一 request_id（不比 request_id）。"""
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def login(username, password):
    st, body = api("/api/auth/login", {"username": username, "password": password},
                   method="POST")
    assert st == 200 and "token" in body, f"登录失败 {username}: {st} {body}"
    return body["token"]


def reset_state():
    """净态：重建种子（含 platform.db）+ 清空审计日志（accept_tenant 步骤 0 原文）。"""
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    if os.path.exists(AUDIT_PATH):
        os.remove(AUDIT_PATH)


def clear_logs():
    """净态：清空 logs 三件（audit/trace/calls——scenepack/knowledge 步骤 0 原文）。"""
    for name in ("audit.jsonl", "trace.jsonl", "calls.jsonl"):
        p = os.path.join(REPO_ROOT, "logs", name)
        if os.path.exists(p):
            os.remove(p)


def port_guard(*ports):
    """净态守护：端口占用直接报错不换端口（accept_closure 步骤 0 原文；0005 探针
    SO_REUSEADDR 防 TIME_WAIT 假阳性）。"""
    for port in ports:
        probe = socket.socket()
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            print(f"FAIL 步骤0 端口 {port} 被占用，请释放后重跑（排他会话纪律）")
            sys.exit(2)
        finally:
            probe.close()


def start_server(port: int = 8000):
    """自起自停：探针+uvicorn 子进程+health 轮询 10 秒超时（accept_* 原文归一；
    端口占用报错不换端口）。返回 proc（stop_server 必杀）。"""
    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", port))
    except OSError:
        print(f"端口 {port} 被占用，请释放后重跑")
        sys.exit(2)
    finally:
        probe.close()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", str(port)],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ready = False
    for _ in range(50):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health",
                                        timeout=1) as r:
                if json.loads(r.read().decode()).get("ok"):
                    ready = True
                    break
        except Exception:
            time.sleep(0.2)
    if not ready:
        print("FAIL 服务 10 秒内未就绪")
        sys.exit(1)
    return proc


def stop_server(proc):
    """try/finally 必杀（accept_* 原文归一）。"""
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def run_pytest(*target):
    """子进程跑目标测试（cwd=仓库根）；返回 (是否全过, 尾部输出摘要)。

    完整 stdout+stderr 旁路落盘（T08 审计 2026-11-30：原实现只留末行，
    traceback 被截断无法定位）；**返回值与 tail 单行格式零变化**——
    accept_final 两次全量 normalize 比对域不含新增内容，既有断言不受影响。
    落盘目录=ACCEPT_PYTEST_FULL_LOG_DIR（默认 /tmp/accept_final），
    文件名=调用脚本名+PID+序号（跨会话两遍 PID 不同，不再互相覆盖），仅记录不判定。
    """
    r = subprocess.run([sys.executable, "-m", "pytest", *target, "-q"],
                       cwd=REPO_ROOT, capture_output=True, text=True, timeout=600)
    full = (r.stdout or "") + ("\n[stderr]\n" + r.stderr if r.stderr else "")
    _dump_pytest_full(full, target)
    tail = (r.stdout or "").strip().splitlines()[-1:] or [""]
    return r.returncode == 0, tail[0]


def _dump_pytest_full(full: str, target) -> None:
    """完整 pytest 输出旁路留档；失败不影响验收判定（只记录不判定）。"""
    try:
        log_dir = os.environ.get("ACCEPT_PYTEST_FULL_LOG_DIR", "/tmp/accept_final")
        os.makedirs(log_dir, exist_ok=True)
        caller = os.path.basename(sys.argv[0]).replace(".py", "") or "unknown"
        seq = getattr(_dump_pytest_full, "_seq", 0) + 1
        _dump_pytest_full._seq = seq
        stem = "_".join(t.replace("/", "_").replace(".py", "")
                        for t in target if isinstance(t, str) and not t.startswith("-"))
        path = os.path.join(log_dir, f"pytest_full_{caller}_{os.getpid()}_{seq}_{stem[:80]}.log")
        with open(path, "w", encoding="utf-8") as f:
            f.write(full)
    except OSError as exc:
        # 落盘失败属应被检出的异常：显式告警进 stderr（会进入家族日志与
        # normalize 比对域=有意设计）；正常路径不产生该行，不影响两遍比对。
        print(f"[pytest-full-dump] FAILED err={exc}", file=sys.stderr)
