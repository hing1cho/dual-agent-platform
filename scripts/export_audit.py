#!/usr/bin/env python3
"""G3 审计包导出（tasks T-G3-1，specs/gates-g1-g3 specs.md S6，design §9）。

合成演示数据 · 规则替身（非模型判定）· 只计量不收费。

用法：python3 scripts/export_audit.py --tenant retail_demo_1 [--session sess-...]
产出 exports/audit-<tenant>-<ts>/：
- audit.jsonl            该租户审计事件过滤副本（--session 时再按 session_id 过滤）
- messages.json          输入文本（租户库 messages）+ 输出文本（按包快照+种子库在导出时
                         重算——Demo 未持久化答案文本，重算确定可复现，manifest 如实标注）
- pack_snapshot/         场景包文件副本 + SHA256SUMS.txt
- manifest.json          口径版本：控制面哈希（内嵌副本）/pack version/契约版本/coverage/包内文件哈希
- recompute.json         对账重算结果（复用 apps/service/recompute）

允许 import 仓库模块（design §9）；离线复算 verify_export.py 不允许。仅标准库。
coverage 口径（S6）：["input","output","judgment_basis","config_version"]；
工具调用/人工覆写 Demo 无此数据，显式标 "not_present_in_demo"，不假装已含。
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from apps.service.judge import judge, load_pack  # noqa: E402
from apps.service.recompute import recompute  # noqa: E402

AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
CP_MANIFEST = os.path.join(REPO_ROOT, "..", "archive", "governance",
                           "control_plane_manifest.txt")
CONTRACT_VERSION = "横切技术契约 v0.1 + CHANGE-PLAN-S2-ADJ-v1"
COVERAGE = ["input", "output", "judgment_basis", "config_version"]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_audit(tenant, session=None):
    rows = []
    if not os.path.exists(AUDIT_PATH):
        return rows
    with open(AUDIT_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("tenant_id") != tenant:
                continue
            if session is not None and row.get("session_id") != session:
                continue
            rows.append(row)
    return rows


def resolve_tenant_pack(tenant):
    """按 tenant_config.pack_id 解析租户场景包（SEC1 T08/Should 12：消
    retail_aftersales 硬编码——digital3c/factory 租户导出不再拿错包）。
    返回 (pack_path_rel, pack_platform)；未注册=FAIL 退出（fail closed）。"""
    import sqlite3

    conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                        "platform.db"))
    try:
        row = conn.execute("SELECT pack_id FROM tenant_config WHERE tenant_id=?",
                           (tenant,)).fetchone()
    finally:
        conn.close()
    pack_id = row[0] if row and row[0] else "retail_aftersales"
    from base.packs.loader import LoadError, resolve_pack_path
    try:
        rel = resolve_pack_path(pack_id)  # B 注册表
        return rel, "service"
    except LoadError:
        try:
            rel = resolve_pack_path(
                pack_id, registry_path=os.path.join(
                    REPO_ROOT, "apps", "factory", "packs", "registry.json"))
            return rel, "factory"
        except LoadError:
            print(f"FAIL pack_id 未注册于双侧注册表: {pack_id}")
            sys.exit(1)


def load_messages(db_path, tenant, session=None):
    """输入文本（messages，经 sessions 归属租户作用域）。"""
    conn = sqlite3.connect(db_path)
    try:
        sql = ("SELECT m.session_id, m.request_id, m.role, m.text, m.created_at "
               "FROM messages m JOIN sessions s ON m.session_id=s.id "
               "WHERE s.tenant_id=?")
        params = [tenant]
        if session is not None:
            sql += " AND m.session_id=?"
            params.append(session)
        sql += " ORDER BY m.id"
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description="审计包导出（合成演示数据）")
    ap.add_argument("--tenant", required=True, help="租户 ID（必填）")
    ap.add_argument("--session", default=None, help="会话 ID（可选过滤）")
    args = ap.parse_args()
    tenant = args.tenant

    db_path = os.path.join(REPO_ROOT, "data", "tenants", f"{tenant}.db")
    if not os.path.exists(db_path):
        print(f"FAIL 租户库不存在: {db_path}")
        sys.exit(1)

    rows = load_audit(tenant, args.session)
    messages = load_messages(db_path, tenant, args.session)

    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = os.path.join(REPO_ROOT, "exports", f"audit-{tenant}-{ts}")
    os.makedirs(os.path.join(out_dir, "pack_snapshot"), exist_ok=True)

    # audit.jsonl 过滤副本
    with open(os.path.join(out_dir, "audit.jsonl"), "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # pack_snapshot：场景包副本 + SHA256SUMS.txt（SEC1 S10：按租户解析的包）
    pack_rel, pack_platform = resolve_tenant_pack(tenant)
    PACK_PATH = pack_rel  # 导出快照=租户实际配置包（消硬编码）
    snap_pack = os.path.join(out_dir, "pack_snapshot", os.path.basename(PACK_PATH))
    shutil.copyfile(os.path.join(REPO_ROOT, PACK_PATH), snap_pack)
    with open(os.path.join(out_dir, "pack_snapshot", "SHA256SUMS.txt"), "w",
              encoding="utf-8") as f:
        f.write(f"{sha256_file(snap_pack)}  {os.path.basename(PACK_PATH)}\n")

    # 输入/输出文本：输入=messages 表；输出=按包快照+当前种子库重算（Demo 未持久化答案文本）
    from base.packs.loader import load_pack as _loader_load_pack
    pack = _loader_load_pack(snap_pack, expect_platform=pack_platform)
    conn = sqlite3.connect(db_path)
    msg_entries = []
    try:
        for sess_id, rid, role, text, created_at in messages:
            judged = [r for r in rows if r.get("request_id") == rid
                      and r.get("step") == "judged"]
            if judged:
                if pack_platform == "factory":
                    from apps.factory.judge_lite import judge as factory_judge
                    r = factory_judge(text, pack)
                    result = {"status": r["status"], "intent": r["intent"],
                              "answer": r["answer"]}
                else:
                    result = judge(text, pack, conn)
                response = {"status": result["status"], "intent": result["intent"],
                            "answer": result["answer"],
                            "answer_source": "recomputed_at_export_from_pack_snapshot"}
            else:
                response = {"status": None, "intent": None, "answer": None,
                            "answer_source": "no_judged_row_in_audit"}
            msg_entries.append({"session_id": sess_id, "request_id": rid, "role": role,
                                "text": text, "created_at": created_at,
                                "response": response})
    finally:
        conn.close()
    with open(os.path.join(out_dir, "messages.json"), "w", encoding="utf-8") as f:
        json.dump({"tenant_id": tenant, "session_filter": args.session,
                   "synthetic_notice": "合成演示数据",
                   "output_note": "Demo 未持久化答案文本；answer 为导出时按包快照+种子库重算（确定性）",
                   "messages": msg_entries}, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # recompute.json：对账重算（复用 recompute 逻辑，跑在导出的过滤副本上）
    billable = recompute(os.path.join(out_dir, "audit.jsonl"), tenant)
    recompute_doc = {
        "tenant_id": tenant,
        "billable_count": billable,
        "method": "judged+resolved recount（apps/service/recompute.py，audit.jsonl 过滤副本）",
        "recomputed_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "synthetic_notice": "合成演示数据",
    }
    with open(os.path.join(out_dir, "recompute.json"), "w", encoding="utf-8") as f:
        json.dump(recompute_doc, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # manifest.json：口径版本 + 包内文件哈希（离线复算锚点）
    pack_doc = json.load(open(snap_pack, encoding="utf-8"))
    control_plane = {}
    # 控制面清单=治理层历史档案（2026-12-03 作品集形态退役至 ../archive/governance/）。
    # CI 独立 clone 无旁挂档案时优雅降级：清单附页留空并如实注记，审计包主体不受影响。
    if os.path.exists(CP_MANIFEST):
        with open(CP_MANIFEST, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    h, p = line.split(None, 1)
                    control_plane[p.strip()] = h
    else:
        control_plane = {"_note": "control_plane manifest 未旁挂（治理档案存于仓库外证据区），清单附页留空"}
    files = {
        "audit.jsonl": sha256_file(os.path.join(out_dir, "audit.jsonl")),
        "messages.json": sha256_file(os.path.join(out_dir, "messages.json")),
        "recompute.json": sha256_file(os.path.join(out_dir, "recompute.json")),
        # SEC1 T08/Should 12：快照键=租户实际包文件名（消硬编码，多包解析配套）
        f"pack_snapshot/{os.path.basename(PACK_PATH)}": sha256_file(snap_pack),
    }
    manifest = {
        "tenant_id": tenant,
        "session_filter": args.session,
        "exported_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "contract_version": CONTRACT_VERSION,
        "pack_id": tenant and json.load(open(snap_pack, encoding="utf-8")).get("scenario"),
        "pack_platform": pack_platform,
        "pack_version": pack_doc.get("version", "not_present_in_demo"),
        "control_plane_hashes": control_plane,
        "coverage": COVERAGE,
        "not_present_in_demo": {
            "tool_calls": "not_present_in_demo",
            "manual_overrides": "not_present_in_demo",
        },
        "coverage_notes": {
            "output": "答案文本未持久化，导出时按包快照+种子库重算（确定性，见 messages.json output_note）",
        },
        "counts": {"audit_rows": len(rows), "messages": len(messages),
                   "billable_count": billable},
        "files": files,
        "synthetic_notice": "合成演示数据",
    }
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"合成演示数据审计包已导出：{os.path.relpath(out_dir)}")
    print(f"  audit_rows={len(rows)} messages={len(messages)} billable={billable}")


if __name__ == "__main__":
    main()
