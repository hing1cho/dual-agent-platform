"""T06 仿真库台账+AI 边缘场景测试（TDD：先写先红；specs/m4-batch specs.md S4/design §4；
tasks T06；C04 强制消费项=F-04 仿真库 ≥50 条+变更触发前置）。

授权链=specs/m4-batch tasks T06+proposal 决策点 D1（用户拍板=A，2026-11-17）。
口径：
- SIMLIB_MANIFEST（data/eval/SIMLIB_MANIFEST.json）：total ≥50、sources={g2:60,
  ai_edge:N≥10}、每条 synthetic=1、AI 边缘条目带 expected_status（回放可比对）；
- AI 边缘场景（data/eval/ai_edge_cases.json）：≥10 条边缘样例（对抗改写/边界问法），
  全部合成标注+逐条留痕（rationale 指源用例+变换规则）；
- 自校验可判定性：每条 AI 边缘用例经规则 judge 复跑，判定 status==expected_status
  （D1=A 真模型输出同口径自校验；无 key=规则兜底如实登记——generator 字段载明）；
- run_eval 60 条主库零改动：sessions.json/expected.json 条数与内容不变。
"""
import json
import os
import sqlite3
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIMLIB = os.path.join(REPO, "data", "eval", "SIMLIB_MANIFEST.json")
AI_EDGE = os.path.join(REPO, "data", "eval", "ai_edge_cases.json")
SESSIONS = os.path.join(REPO, "data", "eval", "sessions.json")
THREE_STATE = {"resolved", "escalated", "unresolved"}


@pytest.fixture(scope="module", autouse=True)
def _generated():
    """模块级前置：生成器先跑一次（产物可复现，两次一致性另有专项测试）。"""
    r = subprocess.run([sys.executable, os.path.join(REPO, "scripts",
                                                      "gen_ai_edge_cases.py")],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, f"生成器失败: {r.stderr[-400:]}"


def test_simlib_manifest_exists_and_counts():
    """台账存在：total≥50、g2=60、ai_edge≥10、synthetic=1、留痕字段齐全。"""
    assert os.path.exists(SIMLIB), "SIMLIB_MANIFEST 缺失"
    m = json.load(open(SIMLIB, encoding="utf-8"))
    assert m.get("synthetic") == 1
    assert m["total"] >= 50
    assert m["sources"]["g2"] == 60
    assert m["sources"]["ai_edge"] >= 10
    assert m["total"] == m["sources"]["g2"] + m["sources"]["ai_edge"]
    assert m.get("generator"), "generator 留痕缺失（真模型/规则兜底须载明）"
    assert m.get("generated_at"), "generated_at 留痕缺失"


def test_ai_edge_cases_file_shape():
    """AI 边缘库：≥10 条、id 唯一 c-ai- 前缀、expected_status 三态、synthetic=1、
    rationale 非空（逐条留痕）。"""
    assert os.path.exists(AI_EDGE), "ai_edge_cases.json 缺失"
    cases = json.load(open(AI_EDGE, encoding="utf-8"))["cases"]
    assert len(cases) >= 10
    ids = [c["case_id"] for c in cases]
    assert len(set(ids)) == len(ids) and all(i.startswith("c-ai-") for i in ids)
    for c in cases:
        assert c["synthetic"] == 1
        assert c["expected_status"] in THREE_STATE
        assert isinstance(c["text"], str) and c["text"].strip()
        assert isinstance(c["rationale"], str) and c["rationale"].strip()
        assert c.get("source_case_id"), "源用例留痕缺失"


def test_ai_edge_self_check_judgeable():
    """自校验（可判定性）：逐条经规则 judge 复跑，判定==expected_status。"""
    from apps.service.judge import load_pack
    cases = json.load(open(AI_EDGE, encoding="utf-8"))["cases"]
    pack = load_pack(os.path.join(REPO, "apps", "service", "packs",
                                  "retail_aftersales.json"))
    db = sqlite3.connect(os.path.join(REPO, "data", "tenants", "retail_demo_1.db"))
    try:
        bad = []
        for c in cases:
            result = judge_status(c["text"], pack, db)
            if result != c["expected_status"]:
                bad.append((c["case_id"], c["expected_status"], result))
        assert bad == [], f"自校验失败（判定≠期望）: {bad}"
    finally:
        db.close()


def judge_status(text, pack, db):
    from apps.service.judge import judge
    return judge(text, pack, db)["status"]


def test_sessions_and_expected_untouched():
    """主库零改动：sessions.json/expected.json 各 60 条（run_eval 主口径不变）。"""
    sessions = json.load(open(SESSIONS, encoding="utf-8"))
    expected = json.load(open(os.path.join(REPO, "data", "eval", "expected.json"),
                              encoding="utf-8"))
    assert len(sessions["cases"]) == 60
    assert len(expected["cases"]) == 60
    assert sessions["total"] == 60


def test_generator_deterministic_rule_path():
    """规则路径可复现：连续两次生成产物逐字节一致（D1=B/无 key 兜底）。"""
    snap1 = open(AI_EDGE, "rb").read()
    r2 = subprocess.run([sys.executable, os.path.join(REPO, "scripts",
                                                      "gen_ai_edge_cases.py")],
                        cwd=REPO, capture_output=True, text=True)
    assert r2.returncode == 0
    snap2 = open(AI_EDGE, "rb").read()
    assert snap1 == snap2, "规则路径两次生成不一致（可复现性破坏）"
