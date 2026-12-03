"""合规裁决器 + 端点单测：高置信自动裁决 / 低置信真实转人工 / 不谎报。"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from apps.service.main import app
from base.compliance.decision import _answer_relevance_gate, decide

TOKEN_USER = ("admin_1", "Admin-Demo-2026")


def test_high_confidence_auto_decision():
    d = decide("定制的生日蛋糕能无理由退吗？")
    assert not d.abstain
    assert d.label == "不可退" and "第六条" in d.article
    ans = d.to_answer()
    assert ans.startswith("不可退") and "定作" in ans


def test_abstain_for_knowledge_gap():
    d = decide("这款耳机的保修是365天还是720天？")
    assert d.abstain
    assert d.to_answer().startswith("转人工")


def test_abstain_for_compound():
    d = decide("客户签收第6天申请退货，商品拆封查验、配件齐全，但少退了一个赠品")
    assert d.abstain  # 多维度复合题不自动裁决


def test_information_gate_rejects_multi_action_and_missing_facts():
    """方案 B：求处置 + 缺事实 / 多诉求 → ask_info，不套政策模板。"""
    for q in (
        "赠品坏了，能补发吗，退款怎么算，能不能赶紧处理？",
        "赠品少了",
        "赠品坏了，能补发吗，怎么处理，得行不？",
        "主商品退了赠品要退回吗，能补吗，你看怎么处理。",
        "退货运费险怎么用，能报销吗；另外还有退货地址发我一下。",
    ):
        d = decide(q)
        assert d.abstain, f"应降级 ask_info: {q}"
        assert "需补充信息" in d.to_answer()


def test_information_gate_does_not_hurt_policy_questions():
    """反误伤：合规集 13 条白名单正确用例的纯政策问法必须保持自动裁决。"""
    cases = (
        ("退货时赠品弄丢了，商家能要钱吗？", "可退"),
        ("赠品是积分，退货要一起退吗？", "可退"),
        ("套装退一件，要求按套装价全退，可以吗？", "需确认"),
        ("平台说纠纷让我们自己协商，不给调解，合规吗？", "不合规"),
        # refund_timeline 是法规直接给结论的政策题，不得被信息缺口闸门误伤
        ("退回商品第 8 天了还没退款，合规吗？", "不合规"),
        ("商家说财务月底统一结算退款，能等吗？", "不合规"),
        ("商家 12 月 1 日收到退回商品，12 月 9 日还没退款，合规吗？", "不合规"),
    )
    for q, label in cases:
        d = decide(q)
        assert not d.abstain, f"误伤纯政策问法: {q} ({d.reason})"
        assert d.label == label


def test_consumer_right_not_shadowed_by_seller_duty():
    """同一批关键词按诉求分流：问「能不能退」→可退；问「有什么后果」→不合规。"""
    q = "普通日用品被列进不适用清单，能退吗"
    d = decide(q)
    assert not d.abstain
    assert d.kind == "excluded_category"
    assert d.label == "可退" and "第三十条" in d.article
    assert "可退" in d.to_answer()

    # 反误伤：商家责任问法不得被改判为可退
    for q2 in (
        "商家自己把'普通日用品'列进不适用清单，有什么后果？",
        "您好，商家自己把'普通日用品'列进不适用清单，有什么后果？",
        "想问下，商家自己把'普通日用品'列进不适用清单，有什么后果？",
    ):
        d2 = decide(q2)
        assert not d2.abstain and d2.kind == "seller_duty" and d2.label == "不合规"


def test_answer_relevance_gate():
    """闸门 4：问补发却答一并退回/支付价款 → 判答非所问。"""
    why = "赠品不能一并退回的，经营者可按事先标明的赠品价格要求支付价款"
    assert "答非所问" in _answer_relevance_gate("赠品坏了，能补发吗", why)
    assert _answer_relevance_gate("退货时赠品弄丢了，商家能要钱吗？", why) == ""


def test_compliance_endpoint_auto_and_handoff():
    c = TestClient(app)
    login = c.post("/api/auth/login", json={"username": TOKEN_USER[0],
                                             "password": TOKEN_USER[1]})
    assert login.status_code == 200
    h = {"Authorization": "Bearer " + login.json()["token"]}

    r1 = c.post("/api/compliance/decide", headers=h,
                json={"question": "定制的生日蛋糕能无理由退吗？", "dry_run": True})
    assert r1.status_code == 200
    j1 = r1.json()
    assert j1["abstain"] is False and j1["label"] == "不可退"
    assert j1["handoff_created"] is False

    r2 = c.post("/api/compliance/decide", headers=h,
                json={"question": "这款耳机的保修是365天还是720天？",
                      "session_id": "S-COMPLY-TEST"})
    assert r2.status_code == 200
    j2 = r2.json()
    assert j2["abstain"] is True and j2["handoff_created"] is True
    assert j2["handoff_status"] == "created"


def test_validation_error():
    c = TestClient(app)
    login = c.post("/api/auth/login", json={"username": TOKEN_USER[0],
                                             "password": TOKEN_USER[1]})
    h = {"Authorization": "Bearer " + login.json()["token"]}
    r = c.post("/api/compliance/decide", headers=h, json={"question": "  "})
    assert r.status_code in (400, 422)
