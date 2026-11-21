#!/usr/bin/env python3
"""accept_a4_2 取证辅助库（T08 自纠拆分：scripts/accept_a4_2.py 超 check_health
files_over_400 上限——仓库健康规则不削弱，纯函数/取证面独立成模块，
eval_factory_metrics/accept 家族先例；主脚本端点编排保持薄层）。

承载：审计行过滤（rows/steps/handovers/denied 计数）+trace 行查找+git 零 diff
判定+工厂域登录。零业务断言（断言全在主脚本检查①–⑨）。
仅标准库；socket/urllib 零直用（出站样板经 _accept_lib 白名单）。
"""
import json
import os
import re
import sqlite3
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import api, audit_rows  # noqa: E402

DB_PATH = os.path.join(REPO_ROOT, "data", "tenants", "factory_demo.db")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")


def _rows_of(rid):
    return [r for r in audit_rows() if r.get("request_id") == rid]


def _steps_of(rid):
    return [r["step"] for r in _rows_of(rid)]


def _handovers_of(rid):
    return [r for r in _rows_of(rid) if r["step"] == "team_handover"]


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _conn():
    return sqlite3.connect(DB_PATH)


def _trace_row(rid):
    with open(TRACE_PATH, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row.get("request_id") == rid:
                return row
    return None


def git_diff_empty(tag, *paths):
    r = subprocess.run(["git", "diff", tag, "--", *paths], cwd=REPO_ROOT,
                       capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == ""


def _norm(raw: bytes) -> bytes:
    return re.sub(rb'"req-[0-9a-f]{12}"', b'"req-XXX"', raw)


def _flogin(username, password):
    """工厂域登录（/factory/api/auth/login；返回 token）。"""
    st, body = api("/factory/api/auth/login",
                   {"username": username, "password": password}, method="POST")
    assert st == 200 and "token" in body, f"登录失败 {username}: {st} {body}"
    return body["token"]


if __name__ == "__main__":
    main()
