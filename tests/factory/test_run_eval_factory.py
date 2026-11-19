"""T05 A 评测 runner 单元测试（specs/a-m3-qa-eval S6/design §4；TDD 先写先红）。

端到端重放（自起自停+60 题）属 accept_a3_qa/gate 亲测承载（B run_eval 同例：全量
重放不入 pytest）；本测试族钉死 runner 的可重放纯函数面：
- 常量：EXPECTED_CASES=60+阈值（引用正确率 ≥0.95/拒答率 ≥0.90，#19 provisional）；
- 三指标计算带 n 与分母定义+误拒率反向成对在场；
- 引用判定=citation_compare 集合口径（base/eval/golden 复用不重写）；
- 逐题比对（expected_status/refused/citations+审计 4 行步序分支[A M4-1 T09
  严格化同步，specs/a-m4-1-cpq S9+CHANGE-PLAN-A4-CPQ-v1 ②：answered=
  received→judged→retrieved→metered/refused=received→judged→retrieved→responded]
  +拒答 ticket_id+答出非空 citations+桩标注）；
- 阈值门（rc 语义）+步骤 0 清场（audit+trace，0013 课三 runner 清场职责）+
  kb_map 活映射==冻结值校验（语料漂移 FAIL）。
"""
import json
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

from scripts import run_eval_factory as R  # noqa: E402  （T05a 红拍期 ImportError=自然红）


# ---------- 常量（#19 provisional 阈值登记对应物） ----------


def test_expected_cases_and_thresholds():
    assert R.EXPECTED_CASES == 60
    assert R.THRESH_CITATION == 0.95
    assert R.THRESH_REFUSAL == 0.90


# ---------- 三指标（n+分母+反向成对） ----------


def _results(answered_correct=30, refused_ok=30, false_refusals=0, citation_wrong=0):
    """构造 runner 结果集：可答 30（答出且引用全对）/应拒答 30（全部拒答）。"""
    out = []
    for i in range(30):
        refused = i < false_refusals
        correct = i >= false_refusals and (i - false_refusals) >= citation_wrong
        out.append({"id": f"A-EV-{i + 1:03d}", "expected_status": "resolved",
                    "expected_refused": False, "expected_citations": ["KB-0-004"],
                    "status": "unresolved" if refused else "resolved",
                    "refused": refused,
                    "citations": [] if refused else
                    ([] if not correct else ["KB-0-004"]),
                    "audit_steps": ["received", "judged", "retrieved", "metered"],
                    "passed": False, "errors": []})
    for i in range(30):
        out.append({"id": f"A-EV-{31 + i:03d}", "expected_status": "unresolved",
                    "expected_refused": True, "expected_citations": [],
                    "status": "unresolved", "refused": refused_ok > 0,
                    "citations": [], "ticket_id": "WO-0-0001",
                    "audit_steps": ["received", "judged", "retrieved", "responded"],
                    "passed": False, "errors": []})
    for r in out:
        exp = r["expected_status"]
        errs = []
        if r["status"] != exp or r["refused"] != r["expected_refused"]:
            errs.append("status/refused 不符")
        if exp == "resolved" and not refused_flag(r) and \
                set(r["citations"]) != set(r["expected_citations"]):
            errs.append("citations 不符")
        r["passed"] = not errs
        r["errors"] = errs
    return out


def refused_flag(r):
    return r["refused"]


def test_metrics_three_indicators_with_denominators():
    rs = _results()
    m = R.compute_metrics(rs)
    assert m["citation_accuracy"]["value"] == 1.0
    assert m["citation_accuracy"]["n"] == 30          # 答出题数（分母）
    assert m["refusal_rate"]["value"] == 1.0
    assert m["refusal_rate"]["n"] == 30               # 应拒答题数（分母）
    assert m["false_refusal_rate"]["value"] == 0.0    # 反向指标成对在场
    assert m["false_refusal_rate"]["n"] == 30         # 可答题数（分母）
    assert "分母" in m["citation_accuracy"]["denominator"]
    assert "分母" in m["refusal_rate"]["denominator"]
    assert "分母" in m["false_refusal_rate"]["denominator"]


def test_metrics_false_refusal_and_citation_miss_sensitivity():
    rs = _results(false_refusals=2, citation_wrong=1)
    m = R.compute_metrics(rs)
    assert m["false_refusal_rate"]["value"] == pytest.approx(2 / 30)
    assert m["citation_accuracy"]["value"] == pytest.approx(27 / 28)
    assert m["citation_accuracy"]["n"] == 28  # 答出题数=30-2 误拒


def test_metrics_empty_answered_guard():
    """全部误拒→引用正确率分母为 0：如实报 0.0+分母注记（不假绿不除零崩）。"""
    rs = _results(false_refusals=30)
    m = R.compute_metrics(rs)
    assert m["citation_accuracy"]["value"] == 0.0 and m["citation_accuracy"]["n"] == 0


def test_report_carries_rule_stand_in_label():
    """S2：报告引用置信度须标注规则替身基线（非模型判定）+provisional。"""
    report = R.format_report(R.compute_metrics(_results()))
    assert "非模型判定" in report and "provisional" in report
    assert "误拒率" in report  # 反向指标成对展示
    assert "n=30" in report


# ---------- 引用判定口径（复用 base golden.citation_compare） ----------


def test_citation_verdict_uses_golden_set_semantics():
    from base.eval.golden import citation_compare
    truth = {"A-EV-001": ["KB-0-004"], "A-EV-002": ["KB-0-005"]}
    predicted = {"A-EV-001": ["KB-0-004", "KB-0-009"], "A-EV-002": []}
    assert R.citation_verdict(truth, predicted) == citation_compare(truth, predicted)


# ---------- 逐题比对 ----------


def _body(status="resolved", refused=False, citations=None, ticket_id=None):
    b = {"status": status, "mode": "rule_stand_in",
         "billable": status == "resolved",  # A M4-1 T09：答出计费（变更单②）
         "synthetic": True, "answer": "a"}
    if refused:
        b.update({"refused": True, "ticket_id": ticket_id, "citations": []})
    else:
        b.update({"refused": False, "citations": citations or ["KB-0-004"]})
    return b


def test_compare_case_perfect_passes():
    errs = R.compare_case("A-EV-001", {"expected_status": "resolved",
                                       "expected_refused": False,
                                       "expected_citations": ["KB-0-004"]},
                          _body(), 200,
                          ["received", "judged", "retrieved", "metered"])
    assert errs == []


def test_compare_case_flags_mismatch_shapes():
    exp = {"expected_status": "resolved", "expected_refused": False,
           "expected_citations": ["KB-0-004"]}
    errs = R.compare_case("A-EV-001", exp, _body(status="unresolved", refused=True),
                          200, ["received", "judged", "retrieved", "responded"])
    assert errs and any("status" in e or "refused" in e for e in errs)
    errs2 = R.compare_case("A-EV-001", exp,
                           _body(citations=["KB-0-999"]), 200,
                           ["received", "judged", "retrieved", "responded"])
    assert errs2 and any("citation" in e for e in errs2)
    errs3 = R.compare_case("A-EV-001", exp, _body(), 200,
                           ["received", "judged", "responded"])
    assert errs3 and any("审计" in e for e in errs3)  # 4 行形状
    errs4 = R.compare_case("A-EV-031", {"expected_status": "unresolved",
                                        "expected_refused": True,
                                        "expected_citations": []},
                           _body(refused=True, ticket_id=None), 200,
                           ["received", "judged", "retrieved", "responded"])
    assert errs4 and any("ticket" in e for e in errs4)  # 拒答必带 ticket_id


def test_compare_case_steps_branch_by_expected_status():
    """步序分支（T09）：answered→metered 收尾/refused→responded 收尾；错配即红。"""
    exp_r = {"expected_status": "resolved", "expected_refused": False,
             "expected_citations": ["KB-0-004"]}
    exp_u = {"expected_status": "unresolved", "expected_refused": True,
             "expected_citations": []}
    answered = ["received", "judged", "retrieved", "metered"]
    refused = ["received", "judged", "retrieved", "responded"]
    assert R.compare_case("A-EV-001", exp_r, _body(), 200, answered) == []
    assert R.compare_case("A-EV-031", exp_u,
                          _body(status="unresolved", refused=True,
                                ticket_id="WO-0-0001"),
                          200, refused) == []
    errs_r = R.compare_case("A-EV-001", exp_r, _body(), 200, refused)
    assert errs_r and any("审计" in e for e in errs_r)
    errs_u = R.compare_case("A-EV-031", exp_u,
                            _body(status="unresolved", refused=True,
                                  ticket_id="WO-0-0001"),
                            200, answered)
    assert errs_u and any("审计" in e for e in errs_u)


# ---------- 阈值门/步骤 0/kb_map 校验 ----------


def test_threshold_gate_rc_semantics():
    assert R.threshold_gate(R.compute_metrics(_results())) is True
    rs = _results(citation_wrong=3)  # 引用正确率 27/30=0.9<0.95（S6 分母=答出题数）
    assert R.threshold_gate(R.compute_metrics(rs)) is False
    rs2 = _results(refused_ok=0)     # 拒答率 0<0.90（应拒答题全答出=假绿风险）
    assert R.threshold_gate(R.compute_metrics(rs2)) is False


def test_kb_map_live_check(tmp_path):
    frozen = {"tenant_id": "factory_demo", "base_seq": 3,
              "map": {"kv_00": "KB-0-004"}}
    assert R.verify_live_map({"kv_00": "KB-0-004"}, frozen) is True
    with pytest.raises(RuntimeError):
        R.verify_live_map({"kv_00": "KB-0-999"}, frozen)


def test_clear_artifacts_removes_logs(tmp_path):
    audit = tmp_path / "audit.jsonl"
    trace = tmp_path / "trace.jsonl"
    audit.write_text("{}\n", encoding="utf-8")
    trace.write_text("{}\n", encoding="utf-8")
    R.clear_artifacts(str(tmp_path))
    assert not audit.exists() and not trace.exists()
