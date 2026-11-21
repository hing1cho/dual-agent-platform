"""T06 数值溯源校验测试（B-S5 specs.md S6 / design §4）。

数值全溯源通过、篡改数值被拒、sources 集合边界、校验不可旁路
（main.py chat 调用点 lint 级断言 + 降级替换行为级测试）。
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.security.validate import NUM_TOKEN_RE, collect_sources, validate_numbers  # noqa: E402

# 最小 pack 形状（与 retail_aftersales.json 字段兼容）
PACK = {
    "escalation_answer": "该问题需人工处理（合成演示数据）。",
    "block_answer": "该诉求按政策转人工审核：单笔退款超 100 元上限（合成演示数据）。",
    "fallback_answer": "问题已记录，转人工跟进（合成演示数据）。",
    "intents": [
        {"name": "price_query", "keywords": ["价格"],
         "answer_template": "商品 {product_name}：价格 {price_yuan} 元，库存 {stock}。"},
        {"name": "order_query", "keywords": ["订单"],
         "answer_template": "您的订单 {order_id} 状态为 {order_status}。"},
    ],
}


@pytest.fixture()
def db(tmp_path):
    conn = sqlite3.connect(os.path.join(str(tmp_path), "t.db"))
    conn.executescript("""
    CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER,
                          stock INTEGER, synthetic INTEGER DEFAULT 1);
    CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT,
                        amount_cents INTEGER, created_at TEXT,
                        synthetic INTEGER DEFAULT 1);
    INSERT INTO products VALUES('P-1-001','不锈钢螺栓 M8',1200,500,1);
    INSERT INTO orders VALUES('SO-1-001','P-1-001','已发货',2400,'2026-11-14T00:00:00',1);
    """)
    conn.commit()
    yield conn
    conn.close()


def test_normal_answer_all_numbers_traceable(db):
    sources = collect_sources(db, PACK)
    check = validate_numbers("商品 不锈钢螺栓 M8：价格 12.00 元，库存 500。",
                             sources)
    assert check["ok"] is True and check["offender"] is None


def test_order_id_numbers_traceable(db):
    sources = collect_sources(db, PACK)
    check = validate_numbers("您的订单 SO-1-001 状态为 已发货。", sources)
    assert check["ok"] is True  # 订单号内数字段（1/001）可溯源


def test_tampered_number_rejected(db):
    sources = collect_sources(db, PACK)
    check = validate_numbers("商品 不锈钢螺栓 M8：价格 999.99 元。", sources)
    assert check["ok"] is False and check["offender"] == "999.99"


def test_sources_boundary_empty_rejects_any_number():
    check = validate_numbers("价格 12.00 元", set())
    assert check["ok"] is False


def test_answer_without_numbers_always_ok(db):
    assert validate_numbers("已转人工处理。", collect_sources(db, PACK))["ok"] is True


def test_num_token_regex_shape():
    assert NUM_TOKEN_RE.findall("价格 12.00 元，库存 500，退款 3 次") == \
        ["12.00", "500", "3"]


def test_pack_templates_are_sources(db):
    """模板常量（含字面数字如 100 元上限）属于合法来源（design §4）。"""
    sources = collect_sources(db, PACK)
    assert validate_numbers(PACK["block_answer"], sources)["ok"] is True


def test_validation_cannot_be_bypassed_lint():
    """旁路尝试：chat 渲染后、返回前必须调用 validate_numbers + mask_pii。（REF1 T10 等价迁移：读源位置随代码走 routers/chat.py，断言零改动）"""
    import apps.service.routers.chat_segments as segments_mod
    src = open(segments_mod.__file__, encoding="utf-8").read()
    assert "validate_numbers(" in src
    assert "mask_pii(" in src
    assert "finalize_answer" in src  # chat 返回路径经统一出口函数


def test_finalize_answer_downgrades_tamper_not_silent(db, monkeypatch):
    """校验失败=答案降级为 fallback（不静默放行）；正常答案原样通过。"""
    import apps.service.routers.chat as chat_mod
    sources = collect_sources(db, PACK)
    tampered = "订单 SO-1-001 已退款 88888 元（合成演示）。"
    out = chat_mod.finalize_answer(tampered, sources, PACK["fallback_answer"])
    assert out == PACK["fallback_answer"]  # 降级、不静默
    normal = "您的订单 SO-1-001 状态为 已发货。"
    assert chat_mod.finalize_answer(normal, sources, PACK["fallback_answer"]) == normal  # 零误伤


def test_finalize_answer_masks_pii():
    import apps.service.routers.chat as chat_mod
    # 电话串作为合法来源（B-S6 起知识 chunk 内容入答案；S7：出口经 mask）
    sources = {"请拨 13912345678 联系（合成演示）。"}
    out = chat_mod.finalize_answer("请拨 13912345678 联系（合成演示）。", sources, PACK["fallback_answer"])
    assert "13912345678" not in out and "***" in out


# ============ B-S6 扩展：sources_extra=核验服务返回值集合（design §3） ============

def test_sources_extra_extends_traceable_set():
    """签名加可选参数 sources_extra：核验服务返回值并入溯源判定（既有调用零改动）。"""
    # 核验服务返回值集合自身可作为唯一来源（空 sources + extra；
    # 元素形状=collect_verification_sources 的产出：字段值串+元值串；
    # SEC1 单位边界配套：元值带单位变体 "24.00 元"——答案 "24.00 元" 按单位规则溯源）
    extra = {"24.00", "SO-1-001", "已发货", "24.00 元"}
    check = validate_numbers("订单 SO-1-001 已退款 24.00 元。", set(),
                             sources_extra=extra)
    assert check["ok"] is True and check["offender"] is None


def test_sources_extra_does_not_weaken_rejection():
    """extra 之外的数字仍被拒——扩展不弱化校验（E8）。"""
    check = validate_numbers("赔付 888 元。", set(), sources_extra={"24.00"})
    assert check["ok"] is False and check["offender"] == "888"


def test_sources_extra_default_none_backward_compatible(db):
    """不传 sources_extra=既有行为逐字节一致（B-S5 用例零回归）。"""
    sources = collect_sources(db, PACK)
    assert validate_numbers("价格 999.99 元。", sources)["ok"] is False
    assert validate_numbers("商品 不锈钢螺栓 M8：价格 12.00 元，库存 500。",
                            sources)["ok"] is True


def test_main_passes_verification_sources_extra_lint():
    """chat 出口接入核验服务来源集合（design §3：核验服务返回 ∪ 模板常量）。（REF1 T10 等价迁移：读源位置随代码走 routers/chat.py，断言零改动）"""
    import apps.service.routers.chat as chat_mod
    src = open(chat_mod.__file__, encoding="utf-8").read()
    assert "collect_verification_sources(db)" in src
    assert "sources_extra=" in src
