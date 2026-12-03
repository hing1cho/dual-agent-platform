#!/usr/bin/env python3
"""用例 25：文档数字机器对账（AUD-01/D1；specs/m4f1-batch specs.md S2/design §1，
tasks T02；授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1 D1=A + M4 SIGNOFF D-env 补跑承诺）。
形状照抄 check_no_skip.py（仅标准库，FAIL 输出 文件:行与两值）。

真值（--root 下从文件系统推，非手填）：
① specs 目录数=glob specs/*/ ② 变更单数=docs/process/CHANGE-*.md 去 CHANGE-INDEX.md
③ 复利笔记数=docs/solutions/*.md ④ test 文件数=tests/test_*.py+tests/contract/test_*.py
⑤ gate 用例数=scripts/gate.sh `run <n>` 行最大 n

白名单活文档+匹配模式（本脚本头登记，防误伤历史件——AUDIT/SIGNOFF/RETURN/
CHANGE-*/handoffs/solutions 等历史件一律不入白名单）：
- CONSTRAINTS.md / docs/process/G1-gate用例清单.md / README.md /
  IMPLEMENTATION_STATUS.md / docs/plan/切片路线图-v0.1.md / docs/plan/阈值基线表-v0.1.md
  / AGENTS.md（相对 --root）
- gate 用例总数模式：行含 "gate" 且含总量声明词（现行/演进至/实况/总数/增至/
  共 N 项/为 N 项——个案引用如"第 N 项""前 N 项逐字冻结"不属总数声明，排除）
  且含 "N 项" → 取行内最后一个非"第/前"前缀的 N 项 数字，必须==真值⑤
  （演进类注记取末值）；且白名单内至少 1 行命中总数（防空转）。
  gate.sh 缺失=FAIL（真值不可推）。
- 其余四真值"存在才对账"：行含对应关键词+计数词才比对（真值模式在
  OTHER_PATTERNS 登记；无命中行=该真值本轮无文档承载，不算 FAIL）。

验收判据=故意写错→FAIL / 改回→PASS（tests/test_doc_numbers.py hermetic+真仓库
双向亲测）。"先修后守"：本 checker 上线前活文档过时数字已清零（T02a）。
"""
import glob
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WHITELIST = [
    "CONSTRAINTS.md",
    "docs/process/G1-gate用例清单.md",
    "README.md",
    "IMPLEMENTATION_STATUS.md",
    "docs/plan/切片路线图-v0.1.md",
    "docs/plan/阈值基线表-v0.1.md",
    "AGENTS.md",
]

# 其余四真值的计数行模式（存在才对账；捕获组=数字，行内取最后一个匹配）
OTHER_PATTERNS = {
    "changes": [re.compile(r"变更单[^\n。；]{0,40}?(\d{1,3})\s*份"),
                re.compile(r"(\d{1,3})\s*份\s*变更单")],
    "solutions": [re.compile(r"复利笔记[^\n。；]{0,60}?(\d{1,3})\s*篇")],
    "specs_dirs": [re.compile(r"(\d{1,3})\s*个\s*spec\s*包"),
                   re.compile(r"spec\s*包目录[^\n。；]{0,20}?(\d{1,3})\s*个")],
    "test_files": [re.compile(r"(\d{1,3})\s*个\s*测试文件"),
                   re.compile(r"测试文件[^\n。；]{0,10}?(\d{1,3})\s*个"),
                   re.compile(r"test_\*\.py[^\n。；]{0,20}?(\d{1,3})\s*个")],
}
ITEM = re.compile(r"(\d{1,3})\s*项")
GATE_KEYWORD = re.compile(r"gate", re.IGNORECASE)
TOTAL_TOKEN = re.compile(r"现行|演进至|实况|总数|增至|共\s*\d+\s*项|为\s*\d+\s*项")


def gate_cases_from_gate_sh(path):
    """真值⑤：gate.sh `run <n>` 行最大 n；文件缺失/无 run 行 → None。"""
    if not os.path.exists(path):
        return None
    ns = [int(m.group(1))
          for m in re.finditer(r"^\s*run (\d+) ", open(path, encoding="utf-8").read(),
                               re.MULTILINE)]
    return max(ns) if ns else None


def compute_truths(root):
    """5 真值全部从文件系统推；不含任何手填数字。"""
    specs = [p for p in glob.glob(os.path.join(root, "specs", "*"))
             if os.path.isdir(p)]
    changes = [p for p in glob.glob(os.path.join(root, "docs", "process",
                                                 "CHANGE-*.md"))
               if os.path.basename(p) != "CHANGE-INDEX.md"]
    solutions = glob.glob(os.path.join(root, "docs", "solutions", "*.md"))
    tests = (glob.glob(os.path.join(root, "tests", "test_*.py"))
             + glob.glob(os.path.join(root, "tests", "contract", "test_*.py")))
    gate = gate_cases_from_gate_sh(os.path.join(root, "scripts", "gate.sh"))
    return {"specs_dirs": len(specs), "changes": len(changes),
            "solutions": len(solutions), "test_files": len(tests),
            "gate_cases": gate}


def last_item_count(line):
    """行内最后一个 'N 项' 数字；'第 N 项'（个案引用）排除；无 → None。"""
    vals = []
    for m in ITEM.finditer(line):
        pre = line[:m.start()]
        if pre.endswith("第") or pre.rstrip().endswith("第"):
            continue
        if pre.endswith("前") or pre.rstrip().endswith("前"):
            continue
        vals.append(int(m.group(1)))
    return vals[-1] if vals else None


def last_pattern_count(line, patterns):
    """行内按给定模式取最后一个匹配的捕获数字；无 → None。"""
    vals = []
    for pat in patterns:
        for m in pat.finditer(line):
            v = next((g for g in m.groups() if g is not None), None)
            if v is not None:
                vals.append(int(v))
    return vals[-1] if vals else None


def main():
    root = REPO_ROOT
    args = sys.argv[1:]
    if "--root" in args:
        root = args[args.index("--root") + 1]
    t = compute_truths(root)
    fail = False
    print(f"真值（文件系统推，root={os.path.abspath(root)}）："
          f"specs 目录={t['specs_dirs']} 变更单={t['changes']} "
          f"复利笔记={t['solutions']} test 文件={t['test_files']} "
          f"gate 用例={t['gate_cases']}")
    if t["gate_cases"] is None:
        print("FAIL doc_numbers gate.sh 缺失或无 run 行——真值⑤不可推")
        sys.exit(1)
    gate_lines = 0
    for rel in WHITELIST:
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            continue
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            if GATE_KEYWORD.search(line) and TOTAL_TOKEN.search(line):
                v = last_item_count(line)
                if v is not None:
                    gate_lines += 1
                    if v != t["gate_cases"]:
                        print(f"FAIL doc_numbers {rel}:{i} gate 用例计数 "
                              f"文档={v} 真值={t['gate_cases']}")
                        fail = True
            for key, pats in OTHER_PATTERNS.items():
                v = last_pattern_count(line, pats)
                if v is not None and t[key] is not None and v != t[key]:
                    print(f"FAIL doc_numbers {rel}:{i} {key} 计数 "
                          f"文档={v} 真值={t[key]}")
                    fail = True
    if gate_lines == 0:
        print("FAIL doc_numbers gate 用例计数行缺失（白名单活文档至少一处"
              "登记总数——防检查空转）")
        sys.exit(1)
    if fail:
        sys.exit(1)
    print(f"PASS doc_numbers 白名单 {len(WHITELIST)} 文档对账一致"
          f"（gate 总数命中 {gate_lines} 行）")


if __name__ == "__main__":
    main()
