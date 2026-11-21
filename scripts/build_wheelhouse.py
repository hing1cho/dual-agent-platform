#!/usr/bin/env python3
"""离线依赖仓库（wheelhouse）构建器（A M5 T01，specs/a-m5-privatization-poc
specs.md S1/design §1；变更单④ 网络豁免随批）。

用法：
    python scripts/build_wheelhouse.py           # 构建（**执行期需网络一次**）
    python scripts/build_wheelhouse.py --verify  # 离线核验（gate/accept 用，零网络）

构建（诚实注记，变更单④+OFFLINE.md 同款）：
    本脚本执行期调用 `pip download -r requirements.txt -c requirements.lock.txt`
    ——**全批唯一需要网络的操作**（离线安装/seed/服务/全量 gate 均零出站）。
    -c requirements.lock.txt =版本锁定于 lock（79 项钉版，两次构建解析同版本）。
    **sdist 构建期转 wheel**：lock 闭包内 jieba/PyYAML 仅发 sdist（无当前平台
    wheel）——若 sdist 直落 wheelhouse，离线安装须在部署机隔离构建（PyYAML 在
    py≥3.13 硬需 Cython=C 编译器+构建件，部署机 fragility）。故构建期对每个
    sdist 执行 `pip wheel --no-deps`（构建使能件经网络取件——仍在"网络一次"
    构建会话内）转成本地 wheel 后移除 sdist：**wheelhouse=纯 wheel 闭包，离线
    安装零构建零编译器**。本地构建 wheel 同入 diff=0 断言集（zip 时间戳取自
    sdist tar 头 mtime=确定性；同机同工具链两跑字节一致——T01 亲测）。
    两次构建 diff=0 断言（文件名集合+逐文件 sha256，specs S1"两次构建 diff=0
    （版本锁定于 lock）"机器判据）：两次独立下载+转换逐字节一致才 PASS；
    不一致=构建非确定性 → 非零退出（停止条件② 对账）。PyPI 工件内容寻址不可变。
    构建产物落 wheelhouse/（.gitignore 已登记=不入库）；sha256 清单快照落
    deploy/wheelhouse_manifest.txt（入库=diff=0 证据，accept_a5 检查② 离线核验面）。

--verify（离线）：重算 wheelhouse/ 逐文件 sha256 与 deploy/wheelhouse_manifest.txt
    比对（文件名集合+哈希全等）——accept_a5 检查②/gate 30 内嵌。

wheelhouse 为**构建机平台+Python 次版本专属**（pip download 按当前解释器解析）；
跨平台部署须在目标机重建（deploy/README.md 边界节+OFFLINE.md）。
仅标准库；零出站代码（subprocess 调 pip 不在 check_network MARKERS 扫描面，
T00 EXECUTION-NOTES §1.1 登记）。
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHEELHOUSE = os.path.join(REPO_ROOT, "wheelhouse")
MANIFEST = os.path.join(REPO_ROOT, "deploy", "wheelhouse_manifest.txt")

# 本地构建 wheel 的可复现钉值（T01 停止条件② 对账根因：zip 成员时间戳取文件
# mtime=每次构建不同 → 两跑 sha256 不一致；bdist_wheel 尊重 SOURCE_DATE_EPOCH，
# 钉死常量后两跑字节一致=亲测全等）。仅作用于构建期转换，不改任何下载工件。
SOURCE_DATE_EPOCH = "1700000000"


def _manifest_of(directory: str) -> dict:
    """目录快照：{文件名: sha256}（仅顶层文件；子目录=异常信号，显式报错）。"""
    snapshot = {}
    for name in sorted(os.listdir(directory)):
        path = os.path.join(directory, name)
        if os.path.isdir(path):
            raise SystemExit(f"FAIL wheelhouse 出现子目录 {name}（期望平铺工件）")
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        snapshot[name] = h.hexdigest()
    return snapshot


def _download(dest: str) -> None:
    """pip download 一次（-c lock=版本锁定）+ sdist 构建期转 wheel。

    lock 闭包内仅发 sdist 的包（T01 实测=jieba/PyYAML；PyYAML pyproject 对
    py>=3.13 硬需 Cython>=3.0=部署机装 sdist 须 C 编译器，不可接受）于本构建
    会话内 `pip wheel --no-deps` 转本地 wheel（构建使能件经网络取件）后移除
    sdist → wheelhouse=纯 wheel 闭包，离线安装零构建。"""
    subprocess.run(
        [sys.executable, "-m", "pip", "download", "--quiet",
         "-r", os.path.join(REPO_ROOT, "requirements.txt"),
         "-c", os.path.join(REPO_ROOT, "requirements.lock.txt"),
         "-d", dest],
        cwd=REPO_ROOT, check=True)
    sdists = sorted(f for f in os.listdir(dest)
                    if f.endswith((".tar.gz", ".zip", ".tar.bz2")))
    env = dict(os.environ, SOURCE_DATE_EPOCH=SOURCE_DATE_EPOCH)
    for s in sdists:
        print(f"  sdist→wheel：{s}（pip wheel --no-deps + SOURCE_DATE_EPOCH 钉值，"
              "构建使能件经网络取件）")
        subprocess.run(
            [sys.executable, "-m", "pip", "wheel", "--no-deps", "--quiet",
             "-w", dest, os.path.join(dest, s)],
            cwd=REPO_ROOT, check=True, env=env)
        os.remove(os.path.join(dest, s))


def build() -> None:
    tmp1 = tempfile.mkdtemp(prefix="wh_run1_")
    tmp2 = tempfile.mkdtemp(prefix="wh_run2_")
    try:
        print("wheelhouse 构建：两次独立 pip download（-c lock；执行期需网络一次，"
              "诚实注记见脚本头/OFFLINE.md）")
        _download(tmp1)
        _download(tmp2)
        m1, m2 = _manifest_of(tmp1), _manifest_of(tmp2)
        if m1 != m2:
            only1 = sorted(set(m1) - set(m2))
            only2 = sorted(set(m2) - set(m1))
            differ = sorted(k for k in set(m1) & set(m2) if m1[k] != m2[k])
            print("FAIL wheelhouse 两次构建 diff≠0（停止条件② 对账）："
                  f"仅首次={only1} 仅二次={only2} 哈希不一致={differ}")
            sys.exit(1)
        print(f"PASS wheelhouse 两次构建 diff=0（{len(m1)} 件，文件名集合+sha256 全等）")
        # 落盘：清空 wheelhouse/ → 首次构建产物迁入；manifest 快照入库
        if os.path.isdir(WHEELHOUSE):
            shutil.rmtree(WHEELHOUSE)
        shutil.move(tmp1, WHEELHOUSE)
        with open(MANIFEST, "w", encoding="utf-8") as f:
            f.write("# wheelhouse sha256 清单快照（build_wheelhouse.py 两次构建 diff=0 的"
                    "入库证据；--verify 离线核验比对面）\n")
            for name, digest in sorted(m1.items()):
                f.write(f"{digest}  {name}\n")
        print(f"PASS wheelhouse 落盘 {WHEELHOUSE}（{len(m1)} 件）+ 清单快照 {MANIFEST}"
              f"（{len(m1)} 行入库）")
    finally:
        shutil.rmtree(tmp1, ignore_errors=True)
        shutil.rmtree(tmp2, ignore_errors=True)


def verify() -> None:
    """离线核验（零网络）：wheelhouse/ 现值 vs 入库清单快照全等。"""
    if not os.path.isdir(WHEELHOUSE):
        print(f"FAIL wheelhouse 不存在（{WHEELHOUSE}）——先构建（需网络一次，"
              "指引=deploy/OFFLINE.md）")
        sys.exit(1)
    if not os.path.exists(MANIFEST):
        print(f"FAIL 清单快照缺失（{MANIFEST}）——构建流程未完成，重建")
        sys.exit(1)
    recorded = {}
    for ln in open(MANIFEST, encoding="utf-8"):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        digest, name = ln.split(None, 1)
        recorded[name.strip()] = digest
    actual = _manifest_of(WHEELHOUSE)
    if actual != recorded:
        only_w = sorted(set(actual) - set(recorded))
        only_m = sorted(set(recorded) - set(actual))
        differ = sorted(k for k in set(actual) & set(recorded)
                        if actual[k] != recorded[k])
        print("FAIL wheelhouse 与清单快照不一致：仅 wheelhouse="
              f"{only_w} 仅清单={only_m} 哈希不一致={differ}")
        sys.exit(1)
    print(f"PASS wheelhouse --verify 离线核验一致（{len(actual)} 件，"
          f"文件名集合+sha256 全等=两次构建 diff=0 快照）")


def main() -> None:
    if "--verify" in sys.argv[1:]:
        verify()
    else:
        build()


if __name__ == "__main__":
    main()
