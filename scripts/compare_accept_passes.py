#!/usr/bin/env python3
"""跨会话比对两次分次采集的 accept_final 捕获（FE1-OPT T08 续跑修复）。

背景：broker 8192 会话级上限不允许单会话连跑两遍 pipeline（单遍 ~54 分钟）。
把 pipeline 拆成两次独立会话的 --only-pass N 采集，本脚本负责把两遍捕获
还原后交给 accept_final.check_all(p1, p2) + _accept_lib.finish()，
输出与原「一条命令双跑」完全相同的六项 check 行与 footer 自断言。

判定逻辑零复制：直接调用 accept_final.check_all，不另写镜像判据；
JSON 反序列化后 tuple 变 list，p["gate"][0] / p["family"][name][0] 等
索引访问兼容。缺文件或坏 JSON 显式 FAIL 退出（rc=2），绝不静默当作通过。

rc 语义：0=六项全 PASS；1=存在 FAIL；2=采集文件缺失/损坏（未执行判定）。
"""
import argparse
import json
import os
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEMO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, DEMO_ROOT)

from scripts import accept_final  # noqa: E402
from scripts._accept_lib import finish  # noqa: E402

DEFAULT_LOG_DIR = "/tmp/accept_final_split"  # 与历史 /tmp/accept_final 隔离


def load_pass(log_dir, n):
    """读取 capture_passN.json；缺失/损坏即 FAIL 退出，不进入判定。"""
    path = os.path.join(log_dir, f"capture_pass{n}.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as exc:
        print(f"FAIL 采集文件不可用 {path}: {exc}", file=sys.stderr)
        sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description="跨会话比对两次 accept_final 分次采集")
    ap.add_argument("--log-dir", default=DEFAULT_LOG_DIR,
                    help=f"分次采集留档目录（默认 {DEFAULT_LOG_DIR}）")
    args = ap.parse_args()
    log_dir = os.path.abspath(args.log_dir)

    # 检查①的 FAIL 定位文案引用实际取证目录，不指向默认值
    accept_final._LOG_DIR = log_dir

    p1 = load_pass(log_dir, 1)
    p2 = load_pass(log_dir, 2)
    print(f"compare_accept_passes @ {time.strftime('%Y-%m-%dT%H:%M:%S')}"
          f"（跨会话比对；log-dir={log_dir}）")
    accept_final.check_all(p1, p2)
    finish()


if __name__ == "__main__":
    main()
