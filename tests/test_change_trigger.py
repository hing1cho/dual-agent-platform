"""T07 变更触发台账测试（TDD：先写先红；specs/m4-batch specs.md S4/design §4；tasks T07）。

授权链=specs/m4-batch tasks T07（C04 强制消费项=F-04 变更触发全量回归）。
口径：
- 四类状态哈希：流程（judge/router/main 判定路径文件哈希聚合）/知识（knowledge_docs
  版本聚合 runtime 查询+knowledge_manifest 哈希）/阈值（阈值基线表文件哈希）/
  场景包（pack 文件哈希聚合）；
- 台账=data/eval/.last_regression_state.json（run_eval 成功后写入：四类哈希+时间戳
  +回归结果 PASS+cases=EXPECTED_CASES[SEC1 T01c=66]）；
- 发布闸：与快照比对——缺快照=FAIL（fail closed）；不一致=FAIL 并输出差异类别
  （"变更触发回归：X 类变更，须先跑全量回归"）；一致=PASS；
- run_eval 主口径零改动（仅成功路径末尾追加写快照；用例数=EXPECTED_CASES=66）。
"""
import hashlib
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPSHOT = os.path.join(REPO, "data", "eval", ".last_regression_state.json")
CATEGORIES = {"process", "knowledge", "thresholds", "packs"}


def test_compute_hashes_four_categories_deterministic():
    """四类哈希：键齐全、同输入两次一致、格式=hex。"""
    from scripts.check_change_trigger import compute_hashes
    h1 = compute_hashes()
    h2 = compute_hashes()
    assert set(h1.keys()) == CATEGORIES
    assert h1 == h2
    for v in h1.values():
        assert isinstance(v, str) and len(v) == 64  # sha256 hex


def test_hash_detects_process_change(tmp_path):
    """流程哈希敏感性：判定路径文件内容变化 → process 哈希变化。"""
    from scripts.check_change_trigger import process_hash
    probe = tmp_path / "a.py"
    probe.write_text("x = 1\n", encoding="utf-8")
    probe2 = tmp_path / "b.py"
    probe2.write_text("y = 2\n", encoding="utf-8")
    h1 = process_hash([str(probe), str(probe2)])
    probe.write_text("x = 2\n", encoding="utf-8")  # 变更
    h2 = process_hash([str(probe), str(probe2)])
    assert h1 != h2


def test_hash_detects_knowledge_version_change(tmp_path):
    """知识哈希敏感性：knowledge_docs 版本聚合（runtime 查询）变化 → 哈希变化。"""
    from scripts.check_change_trigger import knowledge_hash
    db_path = str(tmp_path / "t.db")
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE knowledge_docs(id TEXT PRIMARY KEY,"
                 " current_version INTEGER, tenant_id TEXT)")
    conn.execute("INSERT INTO knowledge_docs VALUES('KB-1', 1, 't1')")
    conn.commit()
    conn.close()
    manifest = tmp_path / "knowledge_manifest.json"
    manifest.write_text("{\"note\":\"x\"}", encoding="utf-8")
    h1 = knowledge_hash([db_path], str(manifest))
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE knowledge_docs SET current_version=2 WHERE id='KB-1'")
    conn.commit()
    conn.close()
    h2 = knowledge_hash([db_path], str(manifest))
    assert h1 != h2
    # manifest 文件变化同样触发
    manifest.write_text("{\"note\":\"y\"}", encoding="utf-8")
    h3 = knowledge_hash([db_path], str(manifest))
    assert h2 != h3


def test_evaluate_fails_closed_without_snapshot():
    """缺快照=FAIL（fail closed：无回归证据不许发布）。"""
    from scripts.check_change_trigger import evaluate
    ok, changed, message = evaluate(snapshot_path=SNAPSHOT + ".nonexistent")
    assert ok is False
    assert changed == [] and "快照" in message


def test_evaluate_pass_and_fail_with_category(tmp_path):
    """一致=PASS；篡改快照两类哈希 → FAIL 且差异类别如实输出。"""
    from scripts.check_change_trigger import compute_hashes, evaluate
    snap = str(tmp_path / ".last_regression_state.json")
    good = {**compute_hashes(), "generated_at": "2026-11-18T00:00:00",
            "result": "PASS", "cases": 60}
    json.dump(good, open(snap, "w", encoding="utf-8"))
    ok, changed, message = evaluate(snapshot_path=snap)
    assert ok is True and changed == []
    stale = dict(good)
    stale["process"] = "0" * 64
    stale["packs"] = "1" * 64
    json.dump(stale, open(snap, "w", encoding="utf-8"))
    ok2, changed2, message2 = evaluate(snapshot_path=snap)
    assert ok2 is False
    assert set(changed2) == {"process", "packs"}
    assert "须先跑全量回归" in message2


def test_write_and_load_snapshot_roundtrip():
    """run_eval 成功路径写快照：四类哈希+时间戳+result=PASS+cases=60。"""
    from scripts.check_change_trigger import (compute_hashes, load_snapshot,
                                              write_snapshot)
    snap = str(SNAPSHOT) + ".roundtrip-test"
    write_snapshot(snapshot_path=snap, result="PASS", cases=60)
    data = load_snapshot(snap)
    assert data["result"] == "PASS" and data["cases"] == 60
    assert set(data.keys()) >= CATEGORIES | {"generated_at", "result", "cases"}
    assert {k: data[k] for k in CATEGORIES} == compute_hashes()
    os.remove(snap)  # 测试产物清理（不入仓库）
    assert not os.path.exists(snap)
