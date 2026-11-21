#!/usr/bin/env python3
"""G3 审计包离线复算（tasks T-G3-2，specs/gates-g1-g3 specs.md S6）。

合成演示数据 · 规则替身（非模型判定）· 只计量不收费。

用法：python3 scripts/verify_export.py exports/audit-<tenant>-<ts>/
**脱离平台运行**：仅标准库、不 import 仓库任何模块（design §9），只依赖导出包自身。
四项校验（specs.md S6）：
1. manifest 哈希与文件实际一致（逐文件重算 sha256；不一致指出文件）；
2. audit.jsonl 行 append-only 合规（每 request_id 行序合法：成功路径恰好 3 行
   received→judged→metered/responded；denied 恰好 1 行；不合法指出行号）；
3. 重算 billable（数 judged 且 detail.status=resolved）与 recompute.json.billable_count 一致；
4. 对账：messages.json 的 request_id 集与 audit received 行 request_id 集双向一致。

输出逐项 PASS/FAIL；全过 exit 0，任一不符 exit 1 并指出行号/文件。
"""
import hashlib
import json
import os
import sys

REQUIRED_MANIFEST_KEYS = ["tenant_id", "exported_at", "contract_version", "pack_version",
                          "control_plane_hashes", "coverage", "not_present_in_demo",
                          "counts", "files", "synthetic_notice"]
FILES_TO_VERIFY = ["audit.jsonl", "messages.json", "recompute.json"]
LEGAL_DENIED_SEQ = ["denied"]  # denied 恰好 1 行（C02）


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} verify {name}" + (f"（{detail}）" if detail else ""))
    return ok


def main():
    if len(sys.argv) != 2:
        print("用法: verify_export.py <导出包目录>")
        sys.exit(2)
    pkg = sys.argv[1].rstrip("/")
    if not os.path.isdir(pkg):
        print(f"FAIL verify 导出包目录不存在: {pkg}")
        sys.exit(1)
    results = []

    # 0. manifest 存在且键齐全（前置，缺失即整体 FAIL）
    manifest_path = os.path.join(pkg, "manifest.json")
    if not os.path.exists(manifest_path):
        print("FAIL verify manifest.json 缺失")
        sys.exit(1)
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    missing_keys = [k for k in REQUIRED_MANIFEST_KEYS if k not in manifest]
    results.append(check("manifest 键齐全", not missing_keys,
                         f"缺失={missing_keys}" if missing_keys else ""))

    # 1. manifest 哈希与文件实际一致
    bad_files = []
    for rel, expected in (manifest.get("files") or {}).items():
        path = os.path.join(pkg, rel)
        if not os.path.exists(path):
            bad_files.append(f"{rel} 缺失")
        elif sha256_file(path) != expected:
            bad_files.append(f"{rel} 哈希不符")
    for rel in FILES_TO_VERIFY:
        if rel not in (manifest.get("files") or {}):
            bad_files.append(f"{rel} 未登记")
    # SEC1 T08/Should 12：pack 快照校验=通用（manifest.files 中恰一
    # pack_snapshot/<文件>——消 retail_aftersales 硬编码，多包解析配套）
    snap_keys = [k for k in (manifest.get("files") or {})
                 if k.startswith("pack_snapshot/") and k != "pack_snapshot/SHA256SUMS.txt"]
    if len(snap_keys) != 1:
        bad_files.append(f"pack_snapshot 快照应恰 1 项，实为 {snap_keys}")
    results.append(check("1 manifest 哈希与文件一致", not bad_files,
                         "；".join(bad_files)))

    # 2. audit 行 append-only 合规（每 request_id 行序合法）
    audit_path = os.path.join(pkg, "audit.jsonl")
    seqs = {}
    line_no_of = {}
    line_no = 0
    with open(audit_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            line_no += 1
            if not line:
                continue
            row = json.loads(line)
            rid = row.get("request_id")
            seqs.setdefault(rid, []).append(row)
            line_no_of.setdefault(rid, []).append(line_no)
    seq_bad = []
    for rid, rows in seqs.items():
        steps = [r["step"] for r in rows]
        if steps == LEGAL_DENIED_SEQ:
            continue  # denied 恰好 1 行（C02）
        ok = (len(rows) == 3 and steps[0] == "received" and steps[1] == "judged"
              and steps[2] == ("metered" if rows[1].get("detail", {}).get("status") == "resolved"
                               else "responded"))
        if not ok:
            seq_bad.append(f"request_id={rid} 行号={line_no_of[rid]} 序列={steps}")
    results.append(check("2 audit 行序 append-only 合规", not seq_bad,
                         "；".join(seq_bad[:3]) + (f" 等 {len(seq_bad)} 处" if len(seq_bad) > 3 else "")))

    # 3. 重算 billable 与 recompute.json 一致
    recompute = json.load(open(os.path.join(pkg, "recompute.json"), encoding="utf-8"))
    recounted = sum(1 for rows in seqs.values()
                    for r in rows
                    if r["step"] == "judged" and r.get("detail", {}).get("status") == "resolved")
    results.append(check("3 重算 billable 一致",
                         recounted == recompute.get("billable_count"),
                         f"重算={recounted} recompute={recompute.get('billable_count')}"))

    # 4. messages ↔ audit received 双向对账
    msgs_doc = json.load(open(os.path.join(pkg, "messages.json"), encoding="utf-8"))
    msg_rids = {m.get("request_id") for m in msgs_doc.get("messages", [])}
    recv_rids = {rid for rid, rows in seqs.items()
                 if any(r["step"] == "received" for r in rows)}
    orphan_msg = sorted(msg_rids - recv_rids)
    orphan_recv = sorted(recv_rids - msg_rids)
    results.append(check("4 messages↔audit 双向对账", not orphan_msg and not orphan_recv,
                         f"消息无审计={orphan_msg[:3]} 审计无消息={orphan_recv[:3]}"))

    if not all(results):
        print("复算结论：存在 FAIL")
        sys.exit(1)
    print("复算结论：全部 PASS")


if __name__ == "__main__":
    main()
