#!/usr/bin/env python3
"""accept_final — 一条命令全量验收（总装批次；specs/final-assembly specs.md S1/design §1，
tasks T01；授权链=CHANGE-PLAN-FINAL-v1 ①③；EXPECTED_CHECKS=6，_accept_lib 复用）。

合成演示数据 · 规则替身（非模型判定）· 只计量不收费。

串联六检查（任一环 FAIL=exit 1+FAIL 行定位；单次调用内管线双跑=specs S1 ⑥
"自身连跑两次结果一致"+design §1 "⑥=自身两跑 diff（除时间戳行）"）：
每 pass 顺序=①gate.sh→②accept 家族→③runner 双跑（B,B,A,A）→④verify_traces
（紧邻最后 runner，0013 课三取证序列）→⑤seed 重建两次；pass1/pass2 各一遍；
⑥=normalize(pass1 捕获)==normalize(pass2 捕获)。

① gate.sh 全项 rc=0 ×2（日志留档 /tmp/accept_final/gate_pass{1,2}.log）。
  防递归：本脚本调用 gate.sh 时注入 ACCEPT_FINAL_INNER=1——gate.sh 内层态
  跳过用例 31（=本脚本自身，唯一调用者=调用方，零检查信息损失；外层 gate 31
  照常执行）；② accept 家族逐个 rc=0 ×2（accept_*.py 全家族 16=specs S1 ②
  枚举 15∪design"来自 gate 用例映射"15 并集，EXECUTION-NOTES §3）+诚实矩阵
  行级引用核对（design §3 内嵌：IMPLEMENTATION_STATUS 反引号路径 token 全在场）；
③ run_eval（B）连跑 ×2+run_eval_factory 连跑 ×2 各两次输出 normalize 逐行一致
  （accept_a3_qa 检查② 同款范式 rc=0×2+输出一致；B 先 A 后=A step0 清 audit+trace）；
④ verify_traces OK；⑤ seed 重建两次→租户库 sha256 逐件 diff=0（比对域=
  test_sec1_t09 租户库合同；platform.db 排除=salt 随机 by design，D-T01-5）；
⑥ 两次全量捕获 diff=0
  （除时间戳行：accept_final @ 头行剥离+req-/BE-/TR- 12hex 归一+pytest 时长归一）。

--root 供 hermetic 测试注入 stub 树（test_doc_numbers 先例；真管线时间盒亲测=
T01/T06 单独留证）。仅标准库；零 socket/urllib 直用（子调脚本自管端口探针，
check_network 白名单零触碰）。
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEMO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, DEMO_ROOT)

from scripts._accept_lib import check, finish, set_expected  # noqa: E402

LOG_DIR = "/tmp/accept_final"  # 默认留档目录（--log-dir 可覆盖：D-T01-2 测试桩注入 tmp 防覆写真取证）
_LOG_DIR = LOG_DIR
GATE_REL = os.path.join("scripts", "gate.sh")
SEED_REL = os.path.join("data", "synthetic", "seed.py")
RUN_B_REL = os.path.join("scripts", "run_eval.py")
RUN_A_REL = os.path.join("scripts", "run_eval_factory.py")
VERIFY_REL = os.path.join("scripts", "verify_traces.py")
MATRIX_REL = "IMPLEMENTATION_STATUS.md"

# accept 家族全家族（specs S1 ②枚举∪gate 用例映射并集=16，EXECUTION-NOTES §3）
FAMILY = [
    "accept_a3_qa.py", "accept_a4_2.py", "accept_a4_cpq.py", "accept_a5.py",
    "accept_billing.py", "accept_closure.py", "accept_dashboard.py",
    "accept_dialogue.py", "accept_factory.py", "accept_gateway.py",
    "accept_knowledge.py", "accept_observability.py", "accept_scenepack.py",
    "accept_shadow.py", "accept_skeleton.py", "accept_tenant.py",
]

# normalize：除时间戳行+ID/时长归一（specs S1 ⑥"时间戳注入"）
TS_LINE = re.compile(r"^accept_final @ .*$", re.M)
NORM_RULES = [
    (re.compile(r"\breq-[0-9a-f]{12}\b"), "req-XXX"),
    (re.compile(r"\bBE-[0-9a-f]{12}\b"), "BE-XXX"),
    (re.compile(r"\bTR-[0-9a-f]{12}\b"), "TR-XXX"),
    (re.compile(r"in [0-9]{1,5}(?:\.[0-9]+)?s\b"), "in <t>s"),
    (re.compile(r"\(\d+:\d{2}:\d{2}\)"), "(<t>)"),
    (re.compile(r"用时 [0-9]+s"), "用时 <t>s"),
    (re.compile(r"cost [0-9]+\.[0-9]+ seconds"), "cost <t> seconds"),  # D-T01-4：jieba 加载时长行（0.478-0.534 实测波动）
]


def normalize(text: str) -> str:
    text = TS_LINE.sub("", text)
    for pat, repl in NORM_RULES:
        text = pat.sub(repl, text)
    return text


def matrix_missing_refs(root):
    """诚实矩阵反引号路径 token 逐个存在性核对（缺失列表，design §3 机器核对段）。

    过滤规则（EXECUTION-NOTES §3 登记，防 prose 误伤非削弱）：
    a) 仅收带扩展名的路径形 token（端点/表名/事件名 prose 不收）；
    b) 存在性=相对路径在场 ∨ basename 全仓命中 ≥1（矩阵 prose 以 basename 指代
       文件为既有惯例：stub.py/deps.py/search.py 等）；
    c) logs/ 前缀排除（运行期产物非仓库交付物，存在性与运行状态相关=flaky 源）。"""
    path = os.path.join(root, MATRIX_REL)
    if not os.path.exists(path):
        return [f"{MATRIX_REL} 缺失"]
    text = open(path, encoding="utf-8").read()
    missing, seen = [], set()
    all_files = None
    for m in re.finditer(r"`([^`\n]+)`", text):
        tok = m.group(1)
        rel = tok[:-1] if tok.endswith("/") else tok
        if not re.fullmatch(r"[A-Za-z][\w\-./]*\.(?:py|sh|json|md|txt|db|jsonl"
                            r"|html|js|yml|yaml|csv)", rel):
            continue
        if rel in seen:
            continue
        seen.add(rel)
        if rel.startswith("logs/"):
            continue
        if os.path.exists(os.path.join(root, rel)):
            continue
        if all_files is None:
            all_files = []
            for dirpath, _dirs, files in os.walk(root):
                dirpath = os.path.relpath(dirpath, root)
                if any(seg in dirpath for seg in (".venv", "__pycache__",
                                                  ".git", "node_modules")):
                    continue
                all_files.extend(files)
        if os.path.basename(rel) not in all_files:
            missing.append(rel)
    return missing


def run_cmd(root, cmd, timeout, extra_env=None):
    env = dict(os.environ)
    env.update(extra_env or {})
    try:
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return 124, f"TIMEOUT after {timeout}s"
    out = r.stdout or ""
    if (r.stderr or "").strip():
        out += "\n[stderr]\n" + r.stderr
    return r.returncode, out


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def seed_checksums(root, timeout):
    """种子确定性比对域=租户库（test_sec1_t09 探针⑫ 合同：租户库两次 diff=0）。
    platform.db 排除（D-T01-5：seed.py 以 secrets.token_hex(8) 生成
    password_salt/client_secret_salt[seed.py:343/355]=身份库每跑必异 by design，
    salt 随机性是安全属性；SEC1 确定性合同从未含 platform.db 字节级）。"""
    rc, out = run_cmd(root, [sys.executable, SEED_REL], timeout)
    files = sorted(p for p in glob.glob(os.path.join(root, "data", "tenants", "*.db"))
                   if os.path.basename(p) != "platform.db")
    digests = {os.path.basename(p): sha256_file(p) for p in files}
    return rc, digests, out


def seed_check(root, timeout):
    """seed 重建两次→checksum 比对；返回 (rc1, diff, out1)。"""
    rc1, h1, out1 = seed_checksums(root, timeout)
    rc2, h2, _ = seed_checksums(root, timeout)
    if rc1 != 0 or rc2 != 0:
        return rc1, f"seed 重建 rc={rc1}/{rc2} 非 0", out1
    if h1 != h2:
        bad = sorted(k for k in set(h1) | set(h2) if h1.get(k) != h2.get(k))
        return rc1, "seed 两跑 checksum 不一致：" + ",".join(bad), out1
    return rc1, "", out1


def first_diff(a, b):
    """两捕获串首个差异行定位（任一环 FAIL=FAIL 行定位，specs S1）。"""
    la, lb = a.splitlines(), b.splitlines()
    for i in range(max(len(la), len(lb))):
        x = la[i] if i < len(la) else "<EOF>"
        y = lb[i] if i < len(lb) else "<EOF>"
        if x != y:
            return f"首差异行{i + 1}: A={x[:110]!r} B={y[:110]!r}"
    return ""


def _log_write(name, text):
    os.makedirs(_LOG_DIR, exist_ok=True)
    with open(os.path.join(_LOG_DIR, name), "w", encoding="utf-8") as f:
        f.write(text)


def pipeline_pass(root, pass_no, gate_timeout, step_timeout):
    """单 pass 全量捕获（①→②→③→④→⑤ 顺序；返回 dict 供检查与 ⑥ 比对；
    全部子调输出留档 /tmp/accept_final/——固定路径无时间戳=输出可 diff）。"""
    outs = {}
    rc, out = run_cmd(root, ["bash", GATE_REL], gate_timeout,
                      extra_env={"ACCEPT_FINAL_INNER": "1"})
    _log_write(f"gate_pass{pass_no}.log", out)
    outs["gate"] = (rc, out)
    outs["family"] = {}
    for name in FAMILY:
        rco, outo = run_cmd(root, [sys.executable, os.path.join("scripts", name)],
                            step_timeout)
        _log_write(f"family_{name}_pass{pass_no}.log", outo)
        outs["family"][name] = (rco, outo)
    outs["matrix_missing"] = matrix_missing_refs(root)
    for key, rel in (("b1", RUN_B_REL), ("b2", RUN_B_REL),
                     ("a1", RUN_A_REL), ("a2", RUN_A_REL)):
        rco, outo = run_cmd(root, [sys.executable, rel], step_timeout)
        _log_write(f"{key}_pass{pass_no}.log", outo)
        outs[key] = (rco, outo)
    rco, outo = run_cmd(root, [sys.executable, VERIFY_REL], step_timeout)
    _log_write(f"verify_pass{pass_no}.log", outo)
    outs["verify"] = (rco, outo)
    outs["seed_rc1"], outs["seed_diff"], outs["seed_out1"] = seed_check(
        root, step_timeout)
    _log_write(f"seed_pass{pass_no}.log", outs["seed_out1"])
    return outs


def render_capture(p):
    """稳定顺序拼接全 pass 捕获（normalize 后）——⑥ 两次全量比对域。"""
    parts = ["== gate ==\n" + normalize(p["gate"][1])]
    for name in FAMILY:
        parts.append(f"== family:{name} ==\n"
                     + normalize(p["family"][name][1]))
    parts.append("== matrix_missing ==\n" + ",".join(p["matrix_missing"]))
    for key in ("b1", "b2", "a1", "a2"):
        parts.append(f"== {key} ==\n" + normalize(p[key][1]))
    parts.append("== verify ==\n" + normalize(p["verify"][1]))
    parts.append("== seed_diff ==\n" + p["seed_diff"])
    return "\n".join(parts)


def gate_fail_lines(gate_out, max_lines=3):
    return " | ".join(ln.strip() for ln in gate_out.splitlines()
                      if ln.startswith("FAIL"))[:300]


def check_all(p1, p2):
    """六项检查串联（①~⑥）——拆出供 compare_accept_passes 跨会话比对复用。

    只落 check 行，不调用 finish()：由调用方决定何时 footer 自断言。
    默认 main() 与分次比对脚本共用同一份判定逻辑（零口径漂移）。
    """
    set_expected(6)
    # ① gate 全项 rc=0 ×2
    ok1 = p1["gate"][0] == 0 and p2["gate"][0] == 0
    check(1, f"gate.sh 全项 rc=0 ×2（内层防递归排除 31=自身；日志"
             f"{_LOG_DIR}/gate_pass{{1,2}}.log）", ok1,
          "" if ok1 else f"rc={p1['gate'][0]}/{p2['gate'][0]}；"
                         f"FAIL 行={gate_fail_lines(p1['gate'][1])}")
    # ② 家族 ×2+矩阵行级引用
    bad = sorted({f"{name}(pass{k})" for k, p in ((1, p1), (2, p2))
                  for name, (rc, _) in p["family"].items() if rc != 0})
    mm = sorted(set(p1["matrix_missing"]) | set(p2["matrix_missing"]))
    ok2 = not bad and not mm
    check(2, "accept 家族 16 脚本 rc=0 ×2+诚实矩阵行级引用核对（内嵌，"
             "design §3）", ok2,
          ("家族 FAIL=" + ",".join(bad) if bad else "")
          + ("；矩阵缺引用=" + ",".join(mm) if mm else ""))
    # ③ runner 连跑 ×2 两次一致（B/A 各自；rc=0×2+normalize 一致）
    d3 = []
    for tag, p in (("pass1", p1), ("pass2", p2)):
        if p["b1"][0] != 0 or p["b2"][0] != 0:
            d3.append(f"{tag} run_eval rc={p['b1'][0]}/{p['b2'][0]}")
        else:
            d = first_diff(normalize(p["b1"][1]), normalize(p["b2"][1]))
            if d:
                d3.append(f"{tag} run_eval 两次不一致 {d}")
        if p["a1"][0] != 0 or p["a2"][0] != 0:
            d3.append(f"{tag} run_eval_factory rc={p['a1'][0]}/{p['a2'][0]}")
        else:
            d = first_diff(normalize(p["a1"][1]), normalize(p["a2"][1]))
            if d:
                d3.append(f"{tag} run_eval_factory 两次不一致 {d}")
    ok3 = not d3
    check(3, "run_eval 60/60 连跑 ×2 两次一致+run_eval_factory 60/60 连跑 ×2 "
             "两次一致（normalize 逐行）", ok3, "; ".join(d3[:2]))
    # ④ verify_traces OK（紧邻最后 runner）
    ok4 = (p1["verify"][0] == 0 and p2["verify"][0] == 0
           and "OK" in p1["verify"][1] and "OK" in p2["verify"][1])
    check(4, "verify_traces OK（紧邻 runner，0013 课三取证序列）×2", ok4,
          "" if ok4 else f"rc={p1['verify'][0]}/{p2['verify'][0]} "
                         f"out={p1['verify'][1][:120]!r}")
    # ⑤ seed 重建两次 checksum diff=0
    ok5 = (p1["seed_diff"] == "" and p2["seed_diff"] == ""
           and p1["seed_rc1"] == 0 and p2["seed_rc1"] == 0)
    check(5, "seed 重建两次租户库 sha256 diff=0（checksum 比对，比对域=test_sec1_t09 "
             "租户库合同；platform.db 排除=salt 随机 by design[D-T01-5]）×2",
          ok5, p1["seed_diff"] or p2["seed_diff"])
    # ⑥ 两次全量连跑结果一致
    d6 = first_diff(render_capture(p1), render_capture(p2))
    ok6 = d6 == ""
    check(6, "两次全量连跑结果一致（确定性总验证；除时间戳行+ID/时长归一）",
          ok6, d6)


def main():
    global _LOG_DIR
    ap = argparse.ArgumentParser(description="一条命令全量验收（总装）")
    ap.add_argument("--root", default=DEMO_ROOT,
                    help="仓库根（hermetic 测试注入 stub 树用）")
    ap.add_argument("--log-dir", default=LOG_DIR,
                    help="子调输出留档目录（D-T01-2：测试桩注入 tmp 防覆写真取证）")
    ap.add_argument("--gate-timeout", type=int, default=3600)
    ap.add_argument("--step-timeout", type=int, default=1800)
    ap.add_argument("--only-pass", type=int, choices=(1, 2), default=None,
                    help="仅采集指定 pass 到 capture_passN.json 后退出（不 check / "
                         "不 finish）。分次续跑专用：rc=0 只代表采集完成，非验收通过")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    _LOG_DIR = os.path.abspath(args.log_dir)
    os.makedirs(_LOG_DIR, exist_ok=True)
    print(f"accept_final @ {time.strftime('%Y-%m-%dT%H:%M:%S')}"
          f"（一条命令全量验收；合成演示数据；root={root}）")

    # 分次续跑：单遍采集后落盘，不 check / 不 finish（rc=0 非签收）
    if args.only_pass is not None:
        n = args.only_pass
        print(f"== pass{n} 采集开始（gate→家族→runner×2→verify_traces→seed×2；仅采集不判定）")
        t = time.time()
        outs = pipeline_pass(root, n, args.gate_timeout, args.step_timeout)
        _log_write(f"capture_pass{n}.json", json.dumps(outs, ensure_ascii=False))
        print(f"== pass{n} 采集完成（用时 {time.time() - t:.0f}s）；rc=0 "
              "仅代表采集完成，不代表验收通过；请另跑 compare_accept_passes.py "
              "完成六项检查")
        return

    print("== pass1 开始（gate→家族→runner×2→verify_traces→seed×2）")
    t1 = time.time()
    p1 = pipeline_pass(root, 1, args.gate_timeout, args.step_timeout)
    print(f"== pass2 开始（两次全量连跑=确定性总验证；pass1 用时 {time.time() - t1:.0f}s）")
    p2 = pipeline_pass(root, 2, args.gate_timeout, args.step_timeout)
    check_all(p1, p2)
    finish()


if __name__ == "__main__":
    main()
