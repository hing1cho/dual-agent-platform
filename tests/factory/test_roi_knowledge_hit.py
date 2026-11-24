"""#20 ROI 知识命中率出数红测（复冻批 T04，CHANGE-PLAN-REFREEZE-v1 ④；S4/D2）。

compute_roi 加法演进：keyword-only golden_results_path=None（既有调用零 diff）。
- 无输入 → 维持 suspended（向后兼容，不破坏既有消费）；
- 有输入且 qa 已标注 → knowledge_hit_rate 出数（value/numerator/denominator/source），
  分母=可答题数（剔除应拒答），source 注记"G-A60 replay"；
- 文件缺/形态错/qa 未标注 → 回落 suspended+reason（不抛异常不假绿）；
- HTML 条件段：挂起态不变，出数态渲染值+n+来源（零 JS 零新依赖）。

分母纪律（0011）：knowledge_hit_rate 出数=评测口径（G-A60），与 refusal_rate
的 runtime 口径并记不互算。Demo 口径/黄金集 n=48，frozen≠生产达标（铁律 9）。
"""
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

from apps.factory import roi  # noqa: E402
from tests.helpers import BASE, REPO_ROOT as H_REPO, audit_rows  # noqa: E402

TENANT = "factory_demo"
NOW = datetime(2026, 11, 24)


def _replay_payload():
    """确定性 fixture：4 可答(3 答出且有引用/1 拒答) + 2 应拒答。分母=可答题数 4。"""
    return {
        "golden": "GA60_v0.1.csv（qa 行；Demo 口径/黄金集 n=48）",
        "synthetic": True,
        "source": "G-A60 replay（函数级重放，rag 评分同源）",
        "results": [
            {"id": "GA60-001", "answerable": "可答",
             "predicted_status": "resolved", "citations": ["KB-0-004"]},
            {"id": "GA60-002", "answerable": "可答",
             "predicted_status": "resolved", "citations": ["KB-0-005"]},
            {"id": "GA60-003", "answerable": "可答",
             "predicted_status": "resolved", "citations": ["KB-0-006"]},
            {"id": "GA60-004", "answerable": "可答",
             "predicted_status": "unresolved", "citations": []},
            {"id": "GA60-031", "answerable": "应拒答",
             "predicted_status": "resolved", "citations": ["KB-0-024"]},
            {"id": "GA60-032", "answerable": "应拒答",
             "predicted_status": "unresolved", "citations": []},
        ],
    }


def _write(payload, td, name="replay.json"):
    p = os.path.join(td, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    return p


@pytest.fixture(scope="module")
def db():
    # 纯推导只读：用种子库（accept/pytest 前置已 seed）；无则跳过由全量序保证
    p = os.path.join(H_REPO, "data", "tenants", "factory_demo.db")
    return sqlite3.connect(p)


def _roi(db, gold=None):
    audit = os.path.join(H_REPO, "logs", "audit.jsonl")
    if gold is None:
        return roi.compute_roi(db, TENANT, audit, NOW)
    return roi.compute_roi(db, TENANT, audit, NOW, golden_results_path=gold)


# ---------- 无输入：既有语义保持 ----------


def test_no_input_stays_suspended(db):
    khr = _roi(db)["metrics"]["knowledge_hit_rate"]
    assert khr["status"] == "suspended"
    assert "value" not in khr


# ---------- 有输入：出数带 n，分母=可答题数 ----------


def test_golden_input_emits_value_with_n(db):
    with tempfile.TemporaryDirectory() as td:
        khr = _roi(db, _write(_replay_payload(), td))["metrics"]["knowledge_hit_rate"]
    assert "value" in khr and "status" not in khr  # 出数态=value/numerator/denominator/source 同构
    assert khr["numerator"] == 3 and khr["denominator"] == 4  # 分母=可答题数，剔除 2 应拒答
    assert abs(khr["value"] - 0.75) < 1e-9
    assert "G-A60 replay" in khr["source"]


# ---------- 回落：文件缺/形态错/qa 未标注不抛异常 ----------


def test_missing_file_falls_back_suspended(db):
    khr = _roi(db, "/nonexistent/golden_results.json")["metrics"]["knowledge_hit_rate"]
    assert khr["status"] == "suspended" and khr["reason"]


def test_malformed_shape_falls_back_suspended(db):
    with tempfile.TemporaryDirectory() as td:
        khr = _roi(db, _write({"results": "not-a-list"}, td, "bad.json"))[
            "metrics"]["knowledge_hit_rate"]
    assert khr["status"] == "suspended" and khr["reason"]


def test_unannotated_qa_falls_back_suspended(db):
    payload = _replay_payload()
    for r in payload["results"]:
        r.pop("answerable", None)  # qa 未标注
    with tempfile.TemporaryDirectory() as td:
        khr = _roi(db, _write(payload, td, "unannotated.json"))[
            "metrics"]["knowledge_hit_rate"]
    assert khr["status"] == "suspended" and khr["reason"]


# ---------- HTML 两态条件段 ----------


def test_html_two_states(db):
    with tempfile.TemporaryDirectory() as td:
        p_susp = _roi(db)
        p_live = _roi(db, _write(_replay_payload(), td))
    h_susp = roi.render_roi_view(p_susp)
    h_live = roi.render_roi_view(p_live)
    assert "挂起" in h_susp and "不出数" in h_susp
    assert "75.0%" in h_live and "3/4" in h_live and "G-A60 replay" in h_live
