"""T02 文档数字对账测试（TDD：先写先红；specs/m4f1-batch specs.md S2/design §1；
tasks T02；授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1 D1=A + M4 SIGNOFF D-env 补跑承诺）。

口径（S2）：
- 5 真值从文件系统推：①specs 目录数（specs/*/）②变更单数（docs/process/CHANGE-*.md
  去 INDEX）③复利笔记数（docs/solutions/*.md）④test 文件数（tests/test_*.py+
  tests/contract/test_*.py）⑤gate 用例数（gate.sh `run <n>` 行最大值）；
- 白名单活文档（CONSTRAINTS.md / G1-gate用例清单.md / README.md /
  IMPLEMENTATION_STATUS.md / docs/plan/切片路线图-v0.1.md / docs/plan/阈值基线表-v0.1.md
  / AGENTS.md）中的计数行与真值逐一对账，不一致 FAIL 输出 文件:行与两值；
- 白名单与匹配模式在 scripts/check_doc_numbers.py 脚本头登记（防误伤历史件——
  AUDIT/SIGNOFF/RETURN/CHANGE-*/handoffs/solutions 不入白名单）；
- 验收判据（双向亲测）：故意写错→FAIL / 改回→PASS（hermetic fixture 树 +
  真仓库两层）；
- gate 计数行必须在 ≥1 白名单文档出现（防检查空转）。
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(REPO, "scripts", "check_doc_numbers.py")


def _load_checker():
    """按路径加载 checker 模块（不走 import 语句——check_deps 清单外 import 判定）。"""
    spec = importlib.util.spec_from_file_location("check_doc_numbers", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_checker(root):
    return subprocess.run(
        [sys.executable, CHECKER, "--root", root],
        cwd=REPO, capture_output=True, text=True)


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make_tree(gate_total_line: str) -> str:
    """最小 hermetic 仓库树：gate.sh 25 个 run 行 + 全部 5 真值可推 + 白名单文档。"""
    root = tempfile.mkdtemp(prefix="docnum_")
    for d in ("specs/p1", "specs/p2", "docs/process", "docs/solutions", "scripts"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    _write(os.path.join(root, "scripts", "gate.sh"),
           "# gate\n" + "\n".join(f"run {n} case{n} echo" for n in (1, 13, 25))
           + "\n")
    _write(os.path.join(root, "docs", "process", "CHANGE-INDEX.md"), "# index\n")
    _write(os.path.join(root, "docs", "process", "CHANGE-A-v1.md"), "# a\n")
    _write(os.path.join(root, "docs", "solutions", "0001-x.md"), "# x\n")
    _write(os.path.join(root, "tests", "test_a.py"), "def test_ok():\n"
                                                     "    assert True\n")
    _write(os.path.join(root, "tests", "contract", "test_c.py"),
           "def test_ok():\n    assert True\n")
    _write(os.path.join(root, "CONSTRAINTS.md"),
           f"# C\n> gate.sh {gate_total_line}\n")
    _write(os.path.join(root, "AGENTS.md"), "# A\n无计数行\n")
    return root


def test_truths_real_repo_shape():
    """5 真值从文件系统推得且形状正确（真仓库）。"""
    mod = _load_checker()
    t = mod.compute_truths(REPO)
    assert set(t) == {"specs_dirs", "changes", "solutions", "test_files",
                      "gate_cases"}
    assert t["gate_cases"] == mod.gate_cases_from_gate_sh(
        os.path.join(REPO, "scripts", "gate.sh"))
    assert t["gate_cases"] >= 25 and t["solutions"] >= 10
    assert t["changes"] >= 10 and t["specs_dirs"] >= 10 and t["test_files"] >= 45


def test_checker_real_repo_pass():
    """真仓库对账 PASS（exit 0，输出含 5 真值）。"""
    r = _run_checker(REPO)
    assert r.returncode == 0, f"checker 应 PASS:\n{r.stdout}\n{r.stderr}"
    assert "PASS" in r.stdout


def test_checker_hermetic_wrong_then_right():
    """验收判据双向亲测：故意写错→FAIL（输出 文件:行+两值），改回→PASS。"""
    root = make_tree("现行 24 项（错误数字，故意写坏样本）")
    r = _run_checker(root)
    assert r.returncode == 1, f"故意错必须 FAIL:\n{r.stdout}"
    assert "CONSTRAINTS.md" in r.stdout and "24" in r.stdout and "25" in r.stdout
    # 改回 → PASS（同一棵树只改数字）
    _write(os.path.join(root, "CONSTRAINTS.md"),
           "# C\n> gate.sh 现行 25 项（史：M3 后 21，M4 后 24）\n")
    r2 = _run_checker(root)
    assert r2.returncode == 0, f"改回必须 PASS:\n{r2.stdout}\n{r2.stderr}"


def test_checker_whitelist_exclusion():
    """白名单外文件（CHANGE-*/solutions）写错计数不触发 FAIL（防误伤历史件）。"""
    root = make_tree("gate.sh 现行 25 项")
    _write(os.path.join(root, "docs", "process", "CHANGE-A-v1.md"),
           "# a\n变更记录 gate.sh 现行 99 项（历史件，不入白名单）\n")
    _write(os.path.join(root, "docs", "solutions", "0001-x.md"),
           "# x\ngate.sh 现行 88 项（历史件）\n")
    r = _run_checker(root)
    assert r.returncode == 0, f"白名单外不得误伤:\n{r.stdout}"


def test_checker_requires_gate_count_line():
    """gate 计数行全缺=FAIL（防检查空转）。"""
    root = make_tree("无 gate 总数描述")
    r = _run_checker(root)
    assert r.returncode == 1 and "计数行缺失" in r.stdout
