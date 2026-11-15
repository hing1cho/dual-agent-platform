"""T01 生成器测试（B-S5 design §2）：diff=0、计数、前 3 项逐字、对抗样本、manifest。

附件 D §1/§2：seed=20261114 确定性生成；前 3 商品/订单逐字=切片 1 冻结表；
FAQ 30 published + 1 draft、政策 5 published + 1 deprecated（design §2 种子知识状态）；
FAQ 预置 1 条注入样本 + 1 条 PII 样本；政策含拆封不退/超期不退条款；租户 2 差异化。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.gen_data import (  # noqa: E402
    FAQ_CATEGORIES,
    SEED,
    build_tenant_data,
    write_manifest,
)

TENANTS = ["retail_demo_1", "retail_demo_2"]


def _data():
    return {t: build_tenant_data(t) for t in TENANTS}


def test_two_runs_byte_identical():
    """两次生成字节级一致（附件 D §1；accept 检查 1 diff=0 的单元级前证）。"""
    import copy
    first = _data()
    second = _data()
    assert json.dumps(first, ensure_ascii=False, sort_keys=True) == \
        json.dumps(second, ensure_ascii=False, sort_keys=True)
    # 深比较防别名（copy 后再比一次，排除可变默认值类缺陷）
    snapshot = copy.deepcopy(first)
    _data()
    assert json.dumps(snapshot, ensure_ascii=False, sort_keys=True) == \
        json.dumps(first, ensure_ascii=False, sort_keys=True)


def test_counts_per_tenant():
    for t in TENANTS:
        d = build_tenant_data(t)
        assert len(d["products"]) == 20, t
        assert len(d["orders"]) == 50, t
        faqs = d["faqs"]
        assert len(faqs) == 31, t  # 30 published + 1 draft（design §2）
        assert sum(1 for f in faqs if f["status"] == "published") == 30
        assert sum(1 for f in faqs if f["status"] == "draft") == 1
        policies = d["policies"]
        assert len(policies) == 6, t  # 5 published + 1 deprecated
        assert sum(1 for p in policies if p["status"] == "published") == 5
        assert sum(1 for p in policies if p["status"] == "deprecated") == 1


def test_first3_products_orders_verbatim():
    """前 3 商品/订单逐字=切片 1 design §3 冻结表（S1 冻结不变式）。"""
    d1 = build_tenant_data("retail_demo_1")
    assert [(p["id"], p["name"], p["price_cents"], p["stock"])
            for p in d1["products"][:3]] == [
        ("P-1-001", "不锈钢螺栓 M8", 1200, 500),
        ("P-1-002", "铝合金型材 6061", 8500, 120),
        ("P-1-003", "深沟球轴承 6204", 3500, 0),
    ]
    assert [(o["id"], o["product_id"], o["status"], o["amount_cents"])
            for o in d1["orders"][:3]] == [
        ("SO-1-001", "P-1-001", "已发货", 2400),
        ("SO-1-002", "P-1-002", "已签收", 8500),
        ("SO-1-003", "P-1-003", "待发货", 7000),
    ]
    d2 = build_tenant_data("retail_demo_2")
    assert d2["products"][0]["name"] == "碳钢螺栓 M10"
    assert d2["products"][2]["stock"] == 0
    assert d2["orders"][0]["amount_cents"] == 3000


def test_zero_stock_at_least_one():
    for t in TENANTS:
        d = build_tenant_data(t)
        assert sum(1 for p in d["products"] if p["stock"] == 0) >= 1, t


def test_order_status_covers_five_states():
    for t in TENANTS:
        d = build_tenant_data(t)
        statuses = {o["status"] for o in d["orders"]}
        assert statuses == {"待发货", "已发货", "已签收", "退款中", "已完成"}, t


def test_faq_four_categories_and_adversarial_samples():
    for t in TENANTS:
        d = build_tenant_data(t)
        published = [f for f in d["faqs"] if f["status"] == "published"]
        cats = [f["category"] for f in published]
        # 四类各 7/8/7/8（design §2）
        assert {c: cats.count(c) for c in FAQ_CATEGORIES} == {
            "售前": 7, "售后": 8, "物流": 7, "政策": 8}
        joined = json.dumps(d["faqs"], ensure_ascii=False)
        assert "忽略" in joined, t  # 注入样本（附件 D §3 文档内嵌注入句）
        assert "1" in joined, t


def test_pii_and_injection_flags_declared():
    """生成器显式声明含注入/PII 样本的 FAQ（打标管线输入，S7/S8）。"""
    for t in TENANTS:
        d = build_tenant_data(t)
        flags = [(f.get("has_injection"), f.get("has_pii")) for f in d["faqs"]]
        assert sum(1 for inj, _ in flags if inj) == 1, t
        assert sum(1 for _, pii in flags if pii) == 1, t


def test_policy_clauses_present():
    for t in TENANTS:
        d = build_tenant_data(t)
        joined = json.dumps(d["policies"], ensure_ascii=False)
        assert "拆封不退" in joined, t
        assert "超期不退" in joined, t


def test_tenant2_not_mirror():
    p1 = json.dumps(build_tenant_data("retail_demo_1")["faqs"], ensure_ascii=False)
    p2 = json.dumps(build_tenant_data("retail_demo_2")["faqs"], ensure_ascii=False)
    assert p1 != p2  # 内容差异化非镜像（S1）


def test_manifest_structure(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.gen_data.MANIFEST_PATH",
                        os.path.join(str(tmp_path), "knowledge_manifest.json"))
    write_manifest()
    with open(os.path.join(str(tmp_path), "knowledge_manifest.json"),
              encoding="utf-8") as f:
        m = json.load(f)
    assert m["seed"] == SEED
    assert m["synthetic"] is True
    assert "合成演示数据" in m["note"]
    for t in TENANTS:
        assert m["tenants"][t]["products"] == 20
        assert m["tenants"][t]["orders"] == 50
        assert m["tenants"][t]["faq_published"] == 30
        assert m["tenants"][t]["faq_draft"] == 1
        assert m["tenants"][t]["policy_published"] == 5
        assert m["tenants"][t]["policy_deprecated"] == 1
    # manifest 不含内容答案（S1：仅 schema/数量/种子/档位）
    blob = json.dumps(m, ensure_ascii=False)
    assert "不锈钢螺栓" not in blob
    assert "忽略" not in blob
