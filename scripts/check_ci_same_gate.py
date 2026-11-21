#!/usr/bin/env python3
"""用例 11（结构性检查，SEC1 T10/S11 升级=环境断言非 grep 字面量）：CI workflow
必须调用与本地同一 scripts/gate.sh（E8，无第二套检查口径）+三步语义在位
（venv 创建/lock diff/gate）。

默认模式：结构断言（无 yaml 库=标准库缩进解析 steps 块，提取 run/uses 行）：
  ① 存在 venv 创建步骤（python -m venv）；
  ② 存在 lock 一致性步骤（freeze 输出与 requirements.lock.txt diff）；
  ③ 存在 scripts/gate.sh 调用步骤（E8 同一脚本）；
  ④ python-version 指定（兼容下限验证语义）。
--simulate：本地逐步骤执行①②③（venv 缺失则创建；install 幂等；freeze diff；
gate.sh 全量）——本地模拟 CI 通过=T10 验收（GitHub 真跑=推送后人工核对，范围外）。
"""
import os
import re
import subprocess
import sys

WF = ".github/workflows/ci.yml"


def _steps(text: str) -> list:
    """标准库结构解析：提取 jobs.*.steps 下逐步骤的 run/uses 载荷与 python-version。
    非 yaml 库（依赖白名单零新增）——按行缩进切块的极简解析（结构断言非 grep
    字面量：载荷按块聚合，run: 多行块整体提取）。"""
    steps = []
    current = None
    in_steps = False
    pyver = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if re.match(r"^jobs:", line):
            in_steps = False
            continue
        if re.match(r"^\s+steps:\s*$", line):
            in_steps = True
            if current:
                steps.append(current)
            current = {"run": [], "uses": []}
            continue
        m = re.search(r'python-version:\s*"?([\d.]+)"?', line)
        if m:
            pyver = m.group(1)
        if not in_steps:
            continue
        m = re.match(r"^\s+(?:-\s+)?uses:\s*(.+)$", line)
        if m:
            if current is None:
                current = {"run": [], "uses": []}
            current["uses"].append(m.group(1).strip())
            continue
        m = re.match(r"^\s+(?:-\s+)?name:\s*(.+)$", line)
        if m and current is not None:
            if current["run"] or current["uses"]:
                steps.append(current)
                current = {"run": [], "uses": []}
            continue
        m = re.match(r"^\s+(?:-\s+)?run:\s*[|>]?.*$", line)
        if m:
            if current is None:
                current = {"run": [], "uses": []}
            inline = re.match(r"^\s+(?:-\s+)?run:\s*(\S.*)$", line)
            if inline and not inline.group(1).startswith(("|", ">")):
                current["run"].append(inline.group(1))
            continue
        if current is not None and re.match(r"^\s{8,}\S", raw) and current["run"]:
            current["run"].append(line.strip())
    if current:
        steps.append(current)
    return steps, pyver


def main() -> int:
    simulate = "--simulate" in sys.argv
    try:
        text = open(WF, encoding="utf-8").read()
    except OSError:
        print(f"FAIL ci_same_gate workflow 缺失: {WF}")
        return 1
    steps, pyver = _steps(text)
    all_runs = [r for s in steps for r in s["run"]]
    all_uses = [u for s in steps for u in s["uses"]]

    fails = []
    if not any("gate.sh" in r for r in all_runs):
        fails.append("③ 缺 scripts/gate.sh 调用步骤（E8：CI 不得有第二套口径）")
    if not any("python -m venv" in r or ("venv" in r and "python" in r)
               for r in all_runs):
        fails.append("① 缺 venv 创建步骤（S11 三步之一）")
    if not any("pip freeze" in r and "requirements.lock.txt" in r
               for r in all_runs):
        fails.append("② 缺 lock 一致性步骤（freeze 与 requirements.lock.txt diff，漂移即红）")
    if not any("setup-python" in u for u in all_uses):
        fails.append("④ 缺 setup-python（python-version 兼容下限验证）")
    elif not pyver:
        fails.append("④ setup-python 未指定 python-version")
    gate_step = next((r for r in all_runs if "gate.sh" in r), "")
    if "bash" not in gate_step:
        fails.append("③ gate 步骤须以 bash scripts/gate.sh 形态调用")

    if fails:
        for f in fails:
            print(f"FAIL ci_same_gate {f}")
        return 1
    print(f"PASS ci_same_gate {WF} 调用同一 scripts/gate.sh+三步语义在位"
          f"（venv/lock diff/gate；python={pyver}）")

    if not simulate:
        return 0

    # ---- --simulate：本地逐步骤执行（T10 验收=本地模拟 CI 通过） ----
    print("== simulate 步骤①：venv 创建（已存在则复用） ==")
    if not os.path.exists(".venv/bin/python"):
        r = subprocess.run(["python", "-m", "venv", ".venv"])
        if r.returncode != 0:
            print("FAIL simulate venv 创建")
            return 1
    print("PASS simulate ① venv 在位")
    print("== simulate 步骤②：pip install -r requirements.txt ==")
    r = subprocess.run([".venv/bin/pip", "install", "-r", "requirements.txt"])
    if r.returncode != 0:
        print("FAIL simulate install")
        return 1
    print("== simulate 步骤②b：freeze == requirements.lock.txt ==")
    frozen = subprocess.run([".venv/bin/pip", "freeze"], capture_output=True,
                            text=True, check=True).stdout
    locked = open("requirements.lock.txt", encoding="utf-8").read()
    fset = sorted(x.strip().lower() for x in frozen.splitlines() if x.strip())
    lset = sorted(x.strip().lower() for x in locked.splitlines() if x.strip())
    if fset != lset:
        print(f"FAIL simulate lock 漂移: 多出={[x for x in fset if x not in lset]} "
              f"缺失={[x for x in lset if x not in fset]}")
        return 1
    print(f"PASS simulate ② lock 一致（{len(fset)} 项）")
    print("== simulate 步骤③：bash scripts/gate.sh（全量门禁） ==")
    r = subprocess.run(["bash", "scripts/gate.sh"])
    if r.returncode != 0:
        print("FAIL simulate gate")
        return 1
    print("PASS simulate ③ gate 全项——本地逐步骤模拟 CI 通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
