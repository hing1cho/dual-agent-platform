#!/usr/bin/env python3
"""变更触发台账与发布闸（specs/m4-batch specs.md S4/design §4，tasks T07；F-04 验收）。

四类状态哈希：
- 流程 process：判定/路由路径文件哈希聚合（apps/service/judge.py +
  base/dialogue/router.py + apps/service/main.py——main.py 以整文件聚合，
  判定段为其子集，保守偏严）；
- 知识 knowledge：knowledge_docs 版本聚合（runtime 查询两租户库）+
  data/synthetic/knowledge_manifest.json 文件哈希；
- 阈值 thresholds：docs/plan/阈值基线表-v0.1.md（demo 副本）文件哈希；
- 场景包 packs：apps/service/packs/*.json 哈希聚合。

台账 data/eval/.last_regression_state.json：run_eval 成功路径写入（四类哈希+
时间戳+result=PASS+cases=60）。发布闸语义（design §4）：evaluate() 与快照比对——
缺快照=FAIL（fail closed）；不一致=FAIL 输出差异类别（"变更触发回归：X 类变更，
须先跑全量回归"）；一致=PASS。gate 内 run_eval（用例 14）先行必绿→快照恒新→
恒绿；闸的真实价值=台账留痕+独立跑 gate 片段时防跳过+报告可比对（快照链）。
本脚本/写入函数零网络出站；时间戳仅台账留痕（不参与判定比较）。
"""
import datetime
import glob
import hashlib
import json
import os
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

SNAPSHOT_PATH = os.path.join(REPO_ROOT, "data", "eval",
                             ".last_regression_state.json")
PROCESS_FILES = ["apps/service/judge.py", "base/dialogue/router.py",
                 "apps/service/main.py"]
KNOWLEDGE_MANIFEST = os.path.join(REPO_ROOT, "data", "synthetic",
                                  "knowledge_manifest.json")
THRESHOLDS_PATH = os.path.join(REPO_ROOT, "docs", "plan", "阈值基线表-v0.1.md")
PACKS_GLOB = os.path.join(REPO_ROOT, "apps", "service", "packs", "*.json")
TENANT_DBS = [os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db"),
              os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_2.db")]
CATEGORIES = ("process", "knowledge", "thresholds", "packs")


def _file_sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _aggregate(parts) -> str:
    """多部分聚合哈希（顺序敏感，逐段 sha256 再聚合）。"""
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def process_hash(paths=None) -> str:
    files = paths if paths is not None else [
        os.path.join(REPO_ROOT, p) for p in PROCESS_FILES]
    return _aggregate([_file_sha(p) for p in files])


def knowledge_hash(db_paths=None, manifest_path=None) -> str:
    dbs = db_paths if db_paths is not None else TENANT_DBS
    manifest = manifest_path if manifest_path is not None else KNOWLEDGE_MANIFEST
    versions = []
    for db_path in dbs:
        if not os.path.exists(db_path):
            versions.append(f"{os.path.basename(db_path)}:missing")
            continue
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                "SELECT id, current_version FROM knowledge_docs"
                " ORDER BY id").fetchall()
            versions.append(os.path.basename(db_path) + ":" + ";".join(
                f"{r[0]}={r[1]}" for r in rows))
        finally:
            conn.close()
    m_hash = _file_sha(manifest) if os.path.exists(manifest) else "manifest:missing"
    return _aggregate(versions + [m_hash])


def thresholds_hash(path=None) -> str:
    p = path if path is not None else THRESHOLDS_PATH
    return _file_sha(p) if os.path.exists(p) else "thresholds:missing"


def packs_hash(paths=None) -> str:
    files = sorted(paths if paths is not None
                   else glob.glob(PACKS_GLOB))
    return _aggregate([_file_sha(p) for p in files])


def compute_hashes() -> dict:
    """四类状态哈希（当前仓库/runtime 状态）。"""
    return {"process": process_hash(),
            "knowledge": knowledge_hash(),
            "thresholds": thresholds_hash(),
            "packs": packs_hash()}


def write_snapshot(snapshot_path: str = None, result: str = "PASS",
                   cases: int = 60) -> None:
    """run_eval 成功路径写入台账快照（覆盖写=最新回归状态；快照链靠留痕字段）。"""
    path = snapshot_path or SNAPSHOT_PATH
    data = {**compute_hashes(),
            "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "result": result, "cases": cases,
            "note": "变更触发台账快照（run_eval 全量回归成功后写入；合成演示数据）"}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_snapshot(snapshot_path: str = None) -> dict:
    path = snapshot_path or SNAPSHOT_PATH
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def evaluate(snapshot_path: str = None):
    """发布闸判定：返回 (ok, changed_categories, message)。

    缺快照 → (False, [], 提示先跑全量回归)；逐类比对，不一致 → (False, [类别…],
    "变更触发回归：X 类变更，须先跑全量回归（run_eval）")；一致 → (True, [], "")。
    """
    path = snapshot_path or SNAPSHOT_PATH
    if not os.path.exists(path):
        return (False, [], "变更触发台账缺回归快照（fail closed）："
                           "须先跑全量回归（scripts/run_eval.py）后再发布")
    snap = load_snapshot(path)
    current = compute_hashes()
    changed = [c for c in CATEGORIES if snap.get(c) != current[c]]
    if changed:
        return (False, changed,
                "变更触发回归：" + "、".join(changed) + " 类变更，"
                "须先跑全量回归（scripts/run_eval.py）后再发布")
    return (True, [], "")


def main() -> int:
    ok, changed, message = evaluate()
    print(message or ("PASS 变更触发台账：四类状态哈希与最近回归快照一致"
                      f"（快照 generated_at={load_snapshot().get('generated_at')}）"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
