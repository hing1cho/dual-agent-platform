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
- run_eval 主库形状守护：条数=EXPECTED_CASES（SEC1 T01c=66；60 既有+6 对抗，CHANGE-PLAN-SEC1-v1 ①）。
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


def _committed_generator():
    """已提交边缘库的 generator（缺文件=None）；M4F1 T01 口径：model 前缀=真模型集。"""
    if not os.path.exists(AI_EDGE):
        return None
    return str(json.load(open(AI_EDGE, encoding="utf-8")).get("generator", ""))


@pytest.fixture(scope="module", autouse=True)
def _generated():
    """模块级前置：规则集才重跑生成器（可复现专项测试消费）；
    model_generated_* 已提交集不重跑（M4F1 T01：真模型集为一次性生成产物，
    重跑=覆盖留痕且不保证逐字节一致——0013 课三"产物即证据"）。"""
    if _committed_generator() is not None \
            and not _committed_generator().startswith("rule_template"):
        return
    r = subprocess.run([sys.executable, os.path.join(REPO, "scripts",
                                                      "gen_ai_edge_cases.py")],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, f"生成器失败: {r.stderr[-400:]}"


def test_simlib_manifest_exists_and_counts():
    """台账存在：total≥50、g2=66（SEC1 T01c）、ai_edge≥10、synthetic=1、留痕字段齐全。"""
    assert os.path.exists(SIMLIB), "SIMLIB_MANIFEST 缺失"
    m = json.load(open(SIMLIB, encoding="utf-8"))
    assert m.get("synthetic") == 1
    assert m["total"] >= 50
    assert m["sources"]["g2"] == 66  # SEC1 T01c：g2 主库 60→66（对抗 6 条）
    assert m["sources"]["ai_edge"] >= 10
    assert m["total"] == m["sources"]["g2"] + m["sources"]["ai_edge"]
    assert m.get("generator"), "generator 留痕缺失（真模型/规则兜底须载明）"
    assert m.get("generated_at"), "generated_at 留痕缺失"
    if str(m.get("generator", "")).startswith("model_generated_"):
        # M4F1 T01 严格化（specs S1：generator=model_generated_<date> 前缀时，
        # 双档留痕+usage【厂商自报】标注必须齐备；规则集不适用、不放宽）
        assert m.get("tiers_used"), "真模型集缺 tiers_used 双档留痕"
        assert "【厂商自报】" in (m.get("usage_note") or ""), \
            "usage_note 缺【厂商自报】标注"


def test_ai_edge_cases_file_shape():
    """AI 边缘库：≥10 条、id 唯一 c-ai- 前缀、expected_status 三态、synthetic=1、
    rationale 非空（逐条留痕）。"""
    assert os.path.exists(AI_EDGE), "ai_edge_cases.json 缺失"
    data = json.load(open(AI_EDGE, encoding="utf-8"))
    cases = data["cases"]
    model_set = str(data.get("generator", "")).startswith("model_generated_")
    assert len(cases) >= 10
    ids = [c["case_id"] for c in cases]
    assert len(set(ids)) == len(ids) and all(i.startswith("c-ai-") for i in ids)
    for c in cases:
        assert c["synthetic"] == 1
        assert c["expected_status"] in THREE_STATE
        assert isinstance(c["text"], str) and c["text"].strip()
        assert isinstance(c["rationale"], str) and c["rationale"].strip()
        assert c.get("source_case_id"), "源用例留痕缺失"
        if model_set:
            # M4F1 T01 严格化（specs S1：逐条 model/tier/usage 留痕）
            assert c.get("tier") in ("fast", "quality"), "逐条 tier 留痕缺失"
            assert c.get("model"), "逐条 model 留痕缺失"
            u = c.get("usage") or {}
            assert u.get("prompt_tokens") is not None \
                and u.get("completion_tokens") is not None, \
                "逐条 usage 留痕缺失"
            assert "【厂商自报】" in (u.get("note") or ""), \
                "usage note 缺【厂商自报】标注"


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
    """主库条数守护：sessions.json/expected.json 各 66 条（SEC1 T01c 期望库边界）。"""
    sessions = json.load(open(SESSIONS, encoding="utf-8"))
    expected = json.load(open(os.path.join(REPO, "data", "eval", "expected.json"),
                              encoding="utf-8"))
    assert len(sessions["cases"]) == 66
    assert len(expected["cases"]) == 66
    assert sessions["total"] == 66


def test_generator_deterministic_rule_path():
    """规则路径可复现：连续两次生成产物逐字节一致（D1=B/无 key 兜底）。

    M4F1 T01 口径：已提交集为 model_generated_* 时不重跑（fixture 同口径，
    真模型集为一次性生成产物）——改为断言 model 集的 manifest 双档留痕一致性；
    两种模式都不 skip（A-2②：空跑/跳过即 FAIL）。"""
    gen = _committed_generator()
    if gen is not None and gen.startswith("model_generated_"):
        m = json.load(open(SIMLIB, encoding="utf-8"))
        assert [t["tier"] for t in m.get("tiers_used") or []] == \
            ["fast", "quality"], "真模型集 manifest 双档留痕缺失"
        assert str(m.get("generator", "")).startswith("model_generated_")
        return
    snap1 = open(AI_EDGE, "rb").read()
    r2 = subprocess.run([sys.executable, os.path.join(REPO, "scripts",
                                                      "gen_ai_edge_cases.py")],
                        cwd=REPO, capture_output=True, text=True)
    assert r2.returncode == 0
    snap2 = open(AI_EDGE, "rb").read()
    assert snap1 == snap2, "规则路径两次生成不一致（可复现性破坏）"


# ============ B-S14 T04：多轮对照题集（specs/b-s14-multiturn specs.md S4/design §4） ============

MULTITURN = os.path.join(REPO, "data", "eval", "multiturn_cases.json")
MT_CATEGORIES = ["省略实体", "指代回指", "正常多轮", "跨会话隔离反题", "安全层反题"]
MT_THREE_STATE = {"resolved", "escalated", "unresolved"}


def test_multiturn_cases_file_shape():
    """多轮题集：≥15 条、五类反题齐全、id 唯一 c-mt- 前缀、synthetic=1、
    expected 三键、轮次非空且 final_text=末轮、expected_rule_status 三态、
    隔离反题带 session_b_id、self_check 100%、generator 留痕。"""
    assert os.path.exists(MULTITURN), "multiturn_cases.json 缺失"
    data = json.load(open(MULTITURN, encoding="utf-8"))
    cases = data["cases"]
    assert len(cases) >= 15
    ids = [c["case_id"] for c in cases]
    assert len(set(ids)) == len(ids) and all(i.startswith("c-mt-") for i in ids)
    assert set(data["categories"]) == set(MT_CATEGORIES)
    cats = [c["category"] for c in cases]
    assert set(cats) == set(MT_CATEGORIES), "五类反题缺类"
    for c in cases:
        assert c["synthetic"] == 1
        assert set(c["expected"]) == {"entity_hit", "no_repeat", "expected_entity"}
        assert c["expected_rule_status"] in MT_THREE_STATE
        assert c["turns"], f"{c['case_id']} turns 空"
        assert all(t["role"] == "user" and t["text"].strip()
                   for t in c["turns"]), f"{c['case_id']} 轮次形状"
        if c["category"] != "跨会话隔离反题":
            # 隔离反题：final 在 B 会话发出，不属 A 轮次（final_text≠末轮）
            assert c["final_text"] == c["turns"][-1]["text"]
        assert c["rationale"].strip(), f"{c['case_id']} 缺留痕"
        if c["category"] == "跨会话隔离反题":
            assert c.get("session_b_id"), f"{c['case_id']} 缺 session_b_id"
        else:
            assert "session_b_id" not in c
    sc = data["self_check"]
    assert sc["mode"] == "rule_replay_x2_deterministic"
    assert sc["passed"] == len(cases) and sc["failed"] == 0
    assert data.get("generator"), "generator 留痕缺失"
    assert data.get("no_repeat_spec"), "no_repeat 口径声明缺失"


def test_multiturn_cases_reference_answers_match_rule_status():
    """参考答案与 rule 判定一致（回放留痕自洽）；隔离反题参考答案不含 A 会话实体。"""
    data = json.load(open(MULTITURN, encoding="utf-8"))
    for c in data["cases"]:
        assert c["reference_final_status"] == c["expected_rule_status"]
        assert c["reference_final_answer"], f"{c['case_id']} 参考答案缺失"
        if c["category"] == "跨会话隔离反题":
            ent = c["expected"]["expected_entity"]
            if ent:
                assert ent not in c["reference_final_answer"], \
                    f"{c['case_id']} 跨会话实体泄漏"


def test_multiturn_generator_reproducible():
    """rules 路径可复现：重跑生成器产物逐字节一致（回放含起服，确定性口径）。"""
    gen = str(json.load(open(MULTITURN, encoding="utf-8")).get("generator", ""))
    if gen.startswith("model_generated_"):
        return  # 真模型集为一次性产物（M4F1 T01 口径；不 skip=分支断言仍在）
    snap1 = open(MULTITURN, "rb").read()
    r = subprocess.run([sys.executable, os.path.join(REPO, "scripts",
                                                     "gen_multiturn_cases.py")],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, f"生成器失败: {r.stderr[-400:]}"
    snap2 = open(MULTITURN, "rb").read()
    assert snap1 == snap2, "多轮题集两次生成不一致（可复现性破坏）"
