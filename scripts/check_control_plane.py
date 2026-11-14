#!/usr/bin/env python3
"""用例 10：控制面哈希清单校验。仅标准库。

对 scripts/control_plane_manifest.txt（每行 `<sha256>  <相对路径>`）重算比对：
全部一致 PASS；不一致/文件缺失 → FAIL（列出差异）。
更新规则（E8/F-13）：清单仅限对应切片 tasks **明确授权的任务**更新（如切片 2 改
main/judge 时），更新 commit 信息必须含任务号；无授权的哈希变化=FAIL。
「登记变更」不是「豁免检查」。
"""
import hashlib
import sys

MANIFEST = "scripts/control_plane_manifest.txt"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


lines = []
for ln in open(MANIFEST, encoding="utf-8"):
    ln = ln.strip()
    if ln:
        lines.append(ln)
fail = False
n_ok = 0
for ln in lines:
    parts = ln.split(None, 1)
    if len(parts) != 2:
        print(f"FAIL control_plane 清单行格式错误: {ln}")
        fail = True
        continue
    expected, path = parts[0], parts[1].strip()
    try:
        actual = sha256(path)
    except OSError:
        print(f"FAIL control_plane 文件缺失: {path}")
        fail = True
        continue
    if actual != expected:
        print(f"FAIL control_plane 哈希不一致: {path} 登记={expected[:12]} 实际={actual[:12]}")
        fail = True
    else:
        n_ok += 1
if fail:
    sys.exit(1)
print(f"PASS control_plane 清单 {n_ok} 个文件哈希全部一致")
