"""T01 accept_final 测试（TDD 先红；specs/final-assembly specs.md S1/design §1/tasks T01；
授权链=CHANGE-PLAN-FINAL-v1 ①③）。

hermetic 树+--root 注入 stub 脚本（test_doc_numbers.py 先例：subprocess 调真脚本，
不走 import 语句=check_deps 清单外 import 判定；pytest 全量时长零影响——真管线
时间盒亲测=T01/T06 单独留证，不进 pytest）。

判据（specs S1 ①–⑥ 逐条）：
- 六检查串联全绿=exit 0；任一环 FAIL=exit 1+FAIL 行定位（输出含 FAIL 检查<no> 行）；
- ① gate 双跑 rc=0（含内层防递归排除=ACCEPT_FINAL_INNER 由被调脚本自注入）；
- ② 家族逐个 rc=0 ×2+诚实矩阵行级引用核对（缺失引用=FAIL 定位）；
- ③ runner 连跑 ×2 两次一致（随机 req- id/pytest 时长经 normalize 必须归一）；
- ④ verify_traces OK 紧邻 runner；
- ⑤ seed 重建两次 checksum diff=0；
- ⑥ 两次全量捕获 diff=0（除时间戳行：accept_final @ 行剥离）；
  任一处两次不一致（gate 输出含随机 token）→⑥ FAIL。
"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACCEPT_FINAL = os.path.join(REPO, "scripts", "accept_final.py")

FAMILY = [
    "accept_a3_qa.py", "accept_a4_2.py", "accept_a4_cpq.py", "accept_a5.py",
    "accept_billing.py", "accept_closure.py", "accept_dashboard.py",
    "accept_dialogue.py", "accept_factory.py", "accept_gateway.py",
    "accept_knowledge.py", "accept_observability.py", "accept_scenepack.py",
    "accept_shadow.py", "accept_skeleton.py", "accept_tenant.py",
]

FAMILY_STUB = """\
import os, sys
name = os.path.basename(sys.argv[0])
print(f"PASS 家族桩 {name}")
print("request req-" + os.urandom(6).hex() + " 归一化样例")
if os.environ.get("STUB_FAIL_FAMILY") == name:
    print(f"FAIL 桩 {name} 注入失败")
    sys.exit(1)
sys.exit(0)
"""


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make_tree(gate_body="echo 'PASS 1 stub'\nexit 0\n",
              matrix_extra="",
              run_b_body=None, run_a_body=None, verify_body=None,
              seed_body=None):
    root = tempfile.mkdtemp(prefix="accfinal_")
    _write(os.path.join(root, "scripts", "gate.sh"),
           "#!/bin/bash\n" + gate_body)
    for name in FAMILY:
        _write(os.path.join(root, "scripts", name), FAMILY_STUB)
    _write(os.path.join(root, "scripts", "run_eval.py"), run_b_body or (
        "import os, sys\n"
        "print('B runner 60/60 passed')\n"
        "print('req-' + os.urandom(6).hex())\n"
        "print('953 passed in 123.45s (0:02:03)')\n"
        "sys.exit(0)\n"))
    _write(os.path.join(root, "scripts", "run_eval_factory.py"), run_a_body or (
        "import os, sys\n"
        "print('A runner 60/60 passed 指标引用正确率 1.0')\n"
        "print('req-' + os.urandom(6).hex())\n"
        "sys.exit(0)\n"))
    _write(os.path.join(root, "scripts", "verify_traces.py"), verify_body or (
        "import sys\nprint('OK trace 对账 10/10')\nsys.exit(0)\n"))
    _write(os.path.join(root, "data", "synthetic", "seed.py"), seed_body or (
        "import os\n"
        "os.makedirs('data/tenants', exist_ok=True)\n"
        "open('data/tenants/t.db','wb').write(b'fixed-bytes')\n"
        "print('seed ok')\n"))
    _write(os.path.join(root, "IMPLEMENTATION_STATUS.md"),
           "# 诚实矩阵（stub）\n\n| 模块 | 状态 |\n|---|---|\n"
           "| F-99 | 见 `scripts/gate.sh` 与 `scripts/run_eval.py` |\n"
           + matrix_extra)
    return root


def run_accept_final(root, env_extra=None):
    env = dict(os.environ)
    env.update(env_extra or {})
    # --log-dir 注入 tmp 树内（D-T01-2：桩留档与真实证目录隔离，防覆写 /tmp/accept_final）
    return subprocess.run(
        [sys.executable, ACCEPT_FINAL, "--root", root,
         "--log-dir", os.path.join(root, "accept_final_logs")],
        cwd=REPO, capture_output=True, text=True, env=env, timeout=600)


def _production_normalize():
    """直接加载生产侧 normalize，杜绝测试侧自造镜像与生产口径漂移。

    原镜像只剥 accept_final @ 行，漏掉生产 NORM_RULES 中的「用时 Xs」等时长归一，
    导致 accept_final 自身两跑在 2s/3s 抖动时误判 ⑥ FAIL（2026-11-25 双跑实证）。
    """
    spec = importlib.util.spec_from_file_location("_accept_final_normalize", ACCEPT_FINAL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.normalize


_NORMALIZE = _production_normalize()


def strip_ts(text):
    """与生产 scripts/accept_final.py::normalize 严格同口径（含时长归一）。"""
    return _NORMALIZE(text)


def _checks(out):
    return {int(m.group(2)): m.group(1)
            for m in re.finditer(r"^(PASS|FAIL) 检查(\d) ", out, re.M)}


def test_all_green_and_two_run_identical():
    """六检查串联全绿+自身两跑输出 diff=0（除时间戳行）。"""
    root = make_tree()
    r1 = run_accept_final(root)
    r2 = run_accept_final(root)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    assert r2.returncode == 0, r2.stdout + r2.stderr
    checks = _checks(r1.stdout)
    assert set(checks) == {1, 2, 3, 4, 5, 6}, checks
    assert all(v == "PASS" for v in checks.values()), checks
    assert "全部 PASS" in r1.stdout
    # 随机 req- id 与 pytest 时长两次值不同 → 归一后两跑输出必须一致
    assert strip_ts(r1.stdout) == strip_ts(r2.stdout), "两次连跑输出不一致"
    # 归一化确实在做功：子调日志留档原样含随机 req-（raw），stdout 却两跑全等
    raw_log = open(os.path.join(root, "accept_final_logs",
                                "family_accept_a3_qa.py_pass1.log"),
                   encoding="utf-8").read()
    assert "req-" in raw_log


def test_gate_fail_locates():
    """检查① FAIL=exit 1+定位（gate 桩 rc=1）。"""
    root = make_tree(gate_body="echo 'FAIL 1 stub'\nexit 1\n")
    r = run_accept_final(root)
    assert r.returncode == 1
    checks = _checks(r.stdout)
    assert checks[1] == "FAIL"
    assert "存在 FAIL" in r.stdout


def test_family_fail_locates():
    """检查② FAIL=定位到家族脚本名（STUB_FAIL_FAMILY 注入）。"""
    root = make_tree()
    r = run_accept_final(root, {"STUB_FAIL_FAMILY": "accept_gateway.py"})
    assert r.returncode == 1
    checks = _checks(r.stdout)
    assert checks[2] == "FAIL"
    assert "accept_gateway.py" in r.stdout


def test_matrix_missing_ref_locates():
    """诚实矩阵行级引用缺失=检查② FAIL+引用定位。"""
    root = make_tree(matrix_extra="| F-98 | 见 `scripts/nope_not_here.py` |\n")
    r = run_accept_final(root)
    assert r.returncode == 1
    checks = _checks(r.stdout)
    assert checks[2] == "FAIL"
    assert "scripts/nope_not_here.py" in r.stdout


def test_runner_inconsistent_locates():
    """③ runner 两次不一致=FAIL（计数器桩：两次输出必不同）。"""
    root = make_tree(run_b_body=(
        "import os, sys\n"
        "p = 'data/counter.txt'\n"
        "n = (int(open(p).read()) + 1) if os.path.exists(p) else 1\n"
        "open(p, 'w').write(str(n))\n"
        "print(f'B runner 第{n}跑 60/60')\n"
        "sys.exit(0)\n"))
    r = run_accept_final(root)
    assert r.returncode == 1
    checks = _checks(r.stdout)
    assert checks[3] == "FAIL"
    assert "两次不一致" in r.stdout


def test_verify_fail_locates():
    """④ verify_traces 非 OK=FAIL。"""
    root = make_tree(verify_body="print('违例 3 项')\nexit 1\n")
    r = run_accept_final(root)
    assert r.returncode == 1
    checks = _checks(r.stdout)
    assert checks[4] == "FAIL"


def test_seed_checksum_diff_locates():
    """⑤ seed 两跑 checksum 不一致=FAIL（随机字节桩）。"""
    root = make_tree(seed_body=(
        "import os\n"
        "os.makedirs('data/tenants', exist_ok=True)\n"
        "open('data/tenants/t.db','wb').write(os.urandom(64))\n"
        "print('seed ok')\n"))
    r = run_accept_final(root)
    assert r.returncode == 1
    checks = _checks(r.stdout)
    assert checks[5] == "FAIL"
    assert "checksum" in r.stdout


def test_pass2_drift_locates():
    """⑥ 两次全量不一致=FAIL（gate 桩输出随机 token：① rc 双 0 仍绿，⑥ 抓漂移）。"""
    root = make_tree(gate_body="echo 'PASS gate token-'\"$(head -c 4 /dev/urandom | xxd -p)\"\nexit 0\n")
    r = run_accept_final(root)
    assert r.returncode == 1
    checks = _checks(r.stdout)
    assert checks[1] == "PASS"  # rc 判据两跑均 0
    assert checks[6] == "FAIL"
    assert "两次全量" in r.stdout


def test_inner_gate_excludes_case31():
    """内层防递归：ACCEPT_FINAL_INNER=1 时 gate.sh 跳过用例 31（accept_final 自身）。

    用真实 demo gate.sh 语法静态核验（不执行真管线）：gate.sh 必须含
    ACCEPT_FINAL_INNER 条件分支；accept_final 必须注入该变量。"""
    gate = open(os.path.join(REPO, "scripts", "gate.sh"), encoding="utf-8").read()
    assert "ACCEPT_FINAL_INNER" in gate
    body = open(ACCEPT_FINAL, encoding="utf-8").read()
    assert "ACCEPT_FINAL_INNER" in body
