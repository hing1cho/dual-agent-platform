"""S8 pack schema 加严（SEC1 T07，specs/sec1-safety-hardening specs.md S8/design；
审计 ROUND2 Must 5/探针 ⑪）。

对抗面（三反题+四包合规正向）：
- 缺 fallback_answer → 拒载（judge 走 fallback KeyError 的包不许进 loader）；
- fallback_status 非法（resolved 禁用——未命中会被误计费）→ 拒载；
- intents[].keywords 空列表 → 拒载（空词表意图=永久死路+可能被 OR 注入滥用）；
- 既有四包（retail/digital3c/machining/maintenance）合规正向=零补包（加法核实）。
validate_pack 纯函数形状不变（(ok, first_error)，first_error 含字段路径）。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.packs.schema import validate_pack  # noqa: E402

PACKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICE_PACKS = ["apps/service/packs/retail_aftersales.json",
                 "apps/service/packs/digital3c.json"]
FACTORY_PACKS = ["apps/factory/packs/machining_query.json",
                 "apps/factory/packs/maintenance.json"]


def _valid_pack():
    return {
        "platform": "service",
        "scenario": "demo_scenario",
        "pack_version": "1.0.0",
        "synthetic": True,
        "escalation_keywords": ["人工"],
        "block_keywords": ["已激活"],
        "intents": [
            {"name": "warranty", "keywords": ["保修"],
             "answer_template": "保修查询模板（合成演示数据）"}
        ],
        "fallback_answer": "这个问题我还答不上来（合成演示）。已记录，可转人工。",
        "fallback_status": "unresolved",
    }


# ---------- 三反题（探针 ⑪） ----------


def test_missing_fallback_answer_rejected():
    pack = _valid_pack()
    del pack["fallback_answer"]
    ok, err = validate_pack(pack)
    assert not ok and "fallback_answer" in err


def test_fallback_status_resolved_rejected():
    """resolved 禁用（防误计费）：未命中 fallback 被当 resolved=计量口径漏洞。"""
    pack = _valid_pack()
    pack["fallback_status"] = "resolved"
    ok, err = validate_pack(pack)
    assert not ok and "fallback_status" in err


def test_intent_keywords_empty_rejected():
    pack = _valid_pack()
    pack["intents"][0]["keywords"] = []
    ok, err = validate_pack(pack)
    assert not ok and "keywords" in err


def test_fallback_answer_empty_rejected():
    pack = _valid_pack()
    pack["fallback_answer"] = "   "
    ok, err = validate_pack(pack)
    assert not ok and "fallback_answer" in err


# ---------- 四包合规正向（既有包缺项核实=零补包） ----------


def test_existing_four_packs_compliant():
    for rel in SERVICE_PACKS + FACTORY_PACKS:
        with open(os.path.join(PACKS_DIR, rel), encoding="utf-8") as f:
            pack = json.load(f)
        ok, err = validate_pack(pack)
        assert ok, f"{rel}: {err}"
        assert pack.get("fallback_answer", "").strip()
        assert pack.get("fallback_status", "unresolved") in ("unresolved",
                                                             "escalated")
        assert all(i["keywords"] for i in pack["intents"])
