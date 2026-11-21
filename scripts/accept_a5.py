#!/usr/bin/env python3
"""A M5 验收脚本（specs/a-m5-privatization-poc design §4/specs S4；EXPECTED_CHECKS=8；
_accept_lib 复用 REF1 先例）。

合成演示数据 · 非容器四件举证（Docker 降级口径=变更单①，零容器交付物）· 仅标准库
（出站样板经 _accept_lib 白名单；本文件零 socket/urllib 直用；wheelhouse 构建
--verify=离线核验零网络）。

检查①–⑧（proposal 清单逐条）：
① install.sh 干跑（mktemp 临时目录真实四步：venv+离线安装+seed+服务说明）+
  --dry-run 零写亲测（目标目录不创建）
② wheelhouse 构建可复现（build_wheelhouse.py --verify 离线核验=两次构建 diff=0
  清单快照比对；构建期网络一次=变更单④ 豁免，验收面零网络）
③ 出厂报表 diff=0+checksum（CLI 两跑字节级全等+字段齐+checksum 重算对拍+
  synthetic_label_check all_pass+FIXED_TS 注入钟）
④ 模板安装→开箱 checklist 全绿（machining 一键装载→四判据全绿=FR-A11 开箱
  可演示机器判据；④CPQ 只读形态=D-T03-1 登记）
⑤ 出网白名单（check_network 全量 PASS=除白名单外零出站；部署态断网可用静态判据）
⑥ POC RBAC（approver checklist=403+denied 1 行/B 租户=404 E_CROSS_TENANT/
  错模板名 422 零 denied）
⑦ 部署包文档边界在场（deploy/README Compose=生产参考+未交付容器+单机单进程+
  回滚；OFFLINE 网络一次+no-index+lock 权威；install.sh --dry-run）
⑧ 合成标注（deploy/README+OFFLINE.md+POC view 页+出厂报表 标注在场=铁律 1）
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts._accept_lib import (  # noqa: E402
    api,
    audit_rows,
    check,
    finish,
    reset_state,
    set_expected,
    start_server,
    stop_server,
)

AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")


def _flogin(username, password):
    st, body = api("/factory/api/auth/login",
                   {"username": username, "password": password}, method="POST")
    assert st == 200 and "token" in body, f"登录失败 {username}: {st} {body}"
    return body["token"]


def _denied_count():
    return len([r for r in audit_rows() if r["step"] == "denied"])


def _run(cmd, timeout=900):
    return subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True,
                          timeout=timeout)


def main():
    set_expected(8)
    reset_state()  # 步骤 0 净态（0013 课三）

    # ---------- ① install.sh 干跑（临时目录 venv+离线安装+seed+服务说明）----------
    tmp = tempfile.mkdtemp(prefix="a5_install_")
    tmp2 = tempfile.mkdtemp(prefix="a5_dryrun_")
    try:
        target = os.path.join(tmp, "factoryagent-demo")
        r = _run(["bash", "deploy/install.sh", "--target", target])
        venv_py = os.path.join(target, ".venv", "bin", "python")
        ok1 = (r.returncode == 0
               and "步骤 1/4" in r.stdout and "步骤 4/4" in r.stdout
               and "部署摘要" in r.stdout
               and os.path.exists(venv_py)
               and os.path.exists(os.path.join(
                   target, "launchd.factoryagent.demo.plist"))
               and os.path.exists(os.path.join(target,
                                               "factoryagent-demo.service"))
               and os.path.exists(os.path.join(REPO_ROOT, "data", "tenants",
                                               "factory_demo.db")))
        if r.returncode != 0:
            print(r.stdout[-1500:], r.stderr[-800:])
        # --dry-run 零写（目标目录不创建）
        dry_target = os.path.join(tmp2, "t")
        r2 = _run(["bash", "deploy/install.sh", "--target", dry_target,
                   "--dry-run"])
        ok1 = ok1 and r2.returncode == 0 and "--dry-run" in r2.stdout \
            and not os.path.exists(dry_target)
        check(1, "install.sh 干跑（mktemp 四步：venv+离线安装+seed+服务说明）"
                 "+--dry-run 零写", ok1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(tmp2, ignore_errors=True)

    # ---------- ② wheelhouse 构建可复现（--verify 离线核验）----------
    r = _run([sys.executable, "scripts/build_wheelhouse.py", "--verify"])
    ok2 = r.returncode == 0 and "PASS" in r.stdout
    if r.returncode != 0:
        print(r.stdout[-800:], r.stderr[-400:])
    check(2, "wheelhouse 构建可复现（--verify 清单快照比对=两次构建 diff=0 入库"
             "证据；构建期网络一次=变更单④ 豁免登记）", ok2,
          r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")

    # ---------- ③ 出厂报表 diff=0+checksum ----------
    import hashlib
    report_path = os.path.join(REPO_ROOT, "reports",
                               "factory_manifest_20261114.json")
    for _ in range(2):
        r = _run([sys.executable, "scripts/export_factory_manifest.py"])
        assert r.returncode == 0, r.stdout + r.stderr
    first = open(report_path, "rb").read()
    report = json.loads(first.decode("utf-8"))
    ok3 = (report["generated_at"] == "2026-11-14T00:00:00"
           and report["base_version"] == __import__("base").__version__
           and report["synthetic_label_check"]["all_pass"] is True
           and len(report["file_checksums"]) >= 15
           and set(report) == {"标注", "generated_at", "base_version",
                               "seed_manifests", "file_checksums",
                               "synthetic_label_check"})
    for rel, digest in report["file_checksums"].items():
        with open(os.path.join(REPO_ROOT, rel), "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != digest:
                ok3 = False
    # diff=0 终判：整报表重跑一次字节级比对（FIXED_TS 注入钟）
    r = _run([sys.executable, "scripts/export_factory_manifest.py"])
    ok3 = ok3 and r.returncode == 0 and open(report_path, "rb").read() == first
    check(3, "出厂报表 diff=0+checksum（CLI 两跑字节级全等+五字段+checksum 逐件"
             "重算对拍+synthetic all_pass+FIXED_TS）", ok3,
          f"checksum={len(report['file_checksums'])}")

    # ---------- ⑤ 出网白名单（离线模拟=静态扫描零出站）----------
    r = _run([sys.executable, "scripts/check_network.py"])
    ok5 = r.returncode == 0 and "PASS" in r.stdout
    check(5, "出网白名单（check_network 全量 PASS=除白名单外零出站调用点；"
             "deploy/build_wheelhouse 零 MARKER 命中=部署态断网可用静态判据）",
          ok5, r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")

    # ---------- ⑦ 部署包文档边界在场 ----------
    readme = open(os.path.join(REPO_ROOT, "deploy", "README.md"),
                  encoding="utf-8").read()
    offline = open(os.path.join(REPO_ROOT, "deploy", "OFFLINE.md"),
                   encoding="utf-8").read()
    install_sh = open(os.path.join(REPO_ROOT, "deploy", "install.sh"),
                      encoding="utf-8").read()
    ok7 = ("Docker Compose=生产参考" in readme
           and "本批未交付容器" in readme
           and "单机单进程" in readme
           and "回滚" in readme
           and "轻量私有化" in readme
           and "需网络" in offline and "--no-index" in offline
           and "requirements.lock.txt" in offline
           and "--dry-run" in install_sh and "--no-index" in install_sh)
    check(7, "部署包文档边界在场（Compose=生产参考+未交付容器+单机单进程+回滚+"
             "OFFLINE 网络一次/no-index/lock 权威+install --dry-run/--no-index）",
          ok7)

    # ---------- 服务段（④⑥⑧ API 级）----------
    proc = start_server()
    try:
        ke = _flogin("knowledge_engineer_1", "KE-Demo-2026")
        ap = _flogin("approver_1", "AP-Demo-2026")

        # ---------- ④ 模板安装→开箱 checklist 全绿 ----------
        st, body = api("/factory/api/poc/install-template", token=ke,
                       method="POST", payload={"template": "machining"})
        ok4 = (st == 200 and body.get("installed") is True
               and body.get("checklist_url") == "/factory/api/poc/checklist")
        st, cl = api("/factory/api/poc/checklist", token=ke)
        ok4 = (ok4 and st == 200 and cl.get("all_green") is True
               and {c["name"] for c in cl["criteria"]}
               == {"login", "widget", "knowledge_search", "cpq"}
               and all(c["ok"] for c in cl["criteria"]))
        check(4, "模板安装→开箱 checklist 全绿（machining 一键装载→四判据全绿="
                 "FR-A11 开箱可演示机器判据；④CPQ 只读形态=D-T03-1 登记）",
              ok4, f"all_green={cl.get('all_green')}")

        # ---------- ⑥ POC RBAC ----------
        before_denied = _denied_count()
        st, _ = api("/factory/api/poc/checklist", token=ap)
        d1 = _denied_count() - before_denied
        badmin = _flogin("admin_1", "Admin-Demo-2026")
        st2, raw2 = api("/factory/api/poc/checklist", token=badmin)
        d2 = _denied_count() - before_denied - d1
        st3, raw3 = api("/factory/api/poc/install-template", token=ke,
                        method="POST", payload={"template": "bogus"})
        d3 = _denied_count() - before_denied - d1 - d2
        ok6 = (st == 403 and d1 == 1
               and st2 == 404 and raw2["error"]["code"] == "E_CROSS_TENANT"
               and d2 == 1
               and st3 == 422 and raw3["error"]["code"] == "E_VALIDATION"
               and d3 == 0)
        check(6, "POC RBAC（approver=403+denied 1 行/B 租户=404 E_CROSS_TENANT"
                 "+denied 1 行/错模板名 422 零 denied）", ok6,
              f"denied Δ={d1}+{d2}+{d3}")

        # ---------- ⑧ 合成标注 ----------
        st, raw = api("/factory/api/poc/view", token=ke, raw=True)  # HTML 页
        view_html = raw.decode("utf-8") if st == 200 else ""
        ok8 = ("合成演示数据" in readme and "非模型判定" in readme
               and "合成演示数据" in offline
               and st == 200
               and "合成演示数据" in view_html and "非模型判定" in view_html
               and "合成演示数据" in report["标注"])
        check(8, "合成标注（deploy/README+OFFLINE.md+POC view 页两短语+出厂报表"
                 "标注=铁律 1 界面/报告/导出物全覆盖）", ok8)
    finally:
        stop_server(proc)

    finish()


if __name__ == "__main__":
    main()
