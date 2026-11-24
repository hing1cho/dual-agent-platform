#!/usr/bin/env python3
"""用例 9：无网络出站代码（断网演示可复现）。仅标准库。

文本扫描 apps/ base/ tests/ scripts/ 全部 .py 中出站调用点：
requests / httpx / socket. / urllib.request / http.client；
白名单文件（127.0.0.1 自起自停探针/重放）：scripts/accept_skeleton.py、scripts/accept_tenant.py（切片 2 T13 授权登记，design §10）、scripts/run_eval.py（G2 前不存在，白名单先行登记）、tests/helpers.py（切片 2 T13 授权登记，design §8）、scripts/accept_observability.py（B-S3 T09 授权登记）、scripts/accept_knowledge.py（B-S5 T13 授权登记，C03——新增验收脚本属同一类别，登记≠豁免语义变更）、scripts/accept_scenepack.py（B-S7 tasks T07 授权登记——0007 判定式：同类先例 ∧ 只增不减 ∧ 可一行回滚 ∧ RETURN 申报；登记≠豁免语义变更）、scripts/gen_multiturn_cases.py + scripts/run_multiturn_eval.py（B-S14 T04/T05 授权登记，127.0.0.1 自起自停回放，0007 判定式同上）。
白名单外出站点 → FAIL（列出 文件:行）。纯 `import socket` 行不算调用点（仅扫描使用点）。
"""
import glob
import os
import sys

SCAN_GLOB = ["apps/**/*.py", "base/**/*.py", "tests/**/*.py", "scripts/**/*.py"]
ALLOWLIST_FILES = {"scripts/_accept_lib.py",  # REF1 T11 授权登记（specs/refactor1-batch tasks T11+EXECUTION-NOTES T00 预登记：accept 家族共享库，0007 判定式：同类先例 accept_* ∧ 只增不减 ∧ 可一行回滚 ∧ RETURN 申报；登记≠豁免语义变更）
                   "scripts/accept_skeleton.py", "scripts/accept_tenant.py",
                   "scripts/run_eval.py", "tests/helpers.py",
                   "scripts/accept_observability.py",
                   "scripts/accept_knowledge.py",  # B-S5 T13 授权登记（CHANGE-PLAN-B5-ADJ-v1 C03：用例 18=accept_knowledge；沿用切片 2 T13/B-S3 模式，登记≠豁免语义变更）
                   "scripts/accept_scenepack.py",  # B-S7 tasks T07 授权登记（用例 19=accept_scenepack；0007 判定式，登记≠豁免语义变更）
                   "scripts/accept_dialogue.py",  # B-S6 tasks T08 授权登记（用例 20=accept_dialogue；0007 判定式：同类先例∧只增不减∧可一行回滚∧RETURN 申报，登记≠豁免语义变更）
                   "scripts/accept_closure.py",  # B-S8/B-S9 tasks T11 授权登记（用例 21=accept_closure；0007 判定式：同类先例 B-S3/B-S5/B-S6/B-S7∧只增不减∧可一行回滚∧RETURN 申报——端口探针 socket. 字面量命中，登记≠豁免语义变更）
                   "scripts/accept_billing.py",  # M4 tasks T14 授权登记（用例 22=accept_billing；0007 判定式：同类先例 accept_closure 等 accept 家族∧只增不减∧可一行回滚∧RETURN 申报——端口探针 socket. 命中，登记≠豁免语义变更）
                   "scripts/accept_dashboard.py",  # M4 tasks T14 授权登记（用例 23=accept_dashboard；0007 判定式同上）
                   "scripts/accept_shadow.py",  # M4 tasks T14 授权登记（用例 24=accept_shadow；0007 判定式同上）
                   "scripts/shadow_report.py",  # M4 tasks T09/T14 授权登记（影子报告全库回放 dry-run 自起自停；0007 判定式：同类先例 run_eval/accept_* ∧只增不减∧可一行回滚∧RETURN 申报）
                   "base/gateway/gateway.py",  # B-S4 T12 授权（design §8）：经 LiteLLM 出站至租户配置 127.0.0.1 mock 端点
                   "scripts/run_eval_factory.py",  # A M3 T05 授权登记（specs/a-m3-qa-eval tasks T05+S6；0007 判定式：同类先例 run_eval.py 白名单先行登记 ∧ 只增不减 ∧ 可一行回滚 ∧ RETURN 申报——127.0.0.1 自起自停重放 socket./urllib 样板命中，登记≠豁免语义变更）
                   "scripts/gen_multiturn_cases.py",  # B-S14 T04 授权登记（specs/b-s14-multiturn tasks T04；0007 判定式：同类先例 run_eval.py 白名单先行登记 ∧ 只增不减 ∧ 可一行回滚 ∧ RETURN 申报——题集生成器 127.0.0.1 自起 server API 回放自校验，登记≠豁免语义变更）
                   "scripts/run_multiturn_eval.py",  # B-S14 T05 授权登记（specs/b-s14-multiturn tasks T05；0007 判定式：同类先例 run_eval.py/mock_model_server.py ∧ 只增不减 ∧ 可一行回滚 ∧ RETURN 申报——多轮评测 runner 127.0.0.1 自起 server+mock 端点回放，登记≠豁免语义变更）
                   "scripts/mock_model_server.py"}  # B-S4 T12 授权（design §8）：本机 127.0.0.1 监听
# 本脚本自身含 MARKERS 字面量（自指），非真实调用点，显式排除
SELF = os.path.normpath("scripts/check_network.py")
MARKERS = ["requests.", "httpx.", "socket.", "urllib.request", "http.client"]

fail = False
paths = []
for pat in SCAN_GLOB:
    paths.extend(glob.glob(pat, recursive=True))
for path in sorted(set(paths)):
    if "__pycache__" in path or os.path.normpath(path) in ALLOWLIST_FILES or os.path.normpath(path) == SELF:
        continue
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        if any(m in line for m in MARKERS):
            print(f"FAIL network 白名单外出站调用点 {path}:{i}: {line.strip()[:80]}")
            fail = True
if fail:
    sys.exit(1)
print(f"PASS network 出站调用点全部在白名单内（{len(ALLOWLIST_FILES)} 个白名单文件）")
