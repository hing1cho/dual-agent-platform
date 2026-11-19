"""T03 快估四档测试（specs/a-m4-1-cpq specs.md S4/design §3；TDD 先写先红）。

档位边界与判据=S4 冻结（变更走变更单）：件大小=毛坯重量 ≤5000g 小件（否则大件，
毛坯重量=S3 公式同源含余量）；难度=工序数 ≤3 且无磨削且无外协为易（否则难）；
四档=小-易/大-易**可快估**、小-难/大-难=**禁快轨**。
快估=同公式默认参数直算（本体路线+费率卡 latest_published，season/repeat=0）
×快估系数 2.5（PRD-A §4.1 逐字）——**快估不进签发**（FR-A05 报价单须逐层导出
=正式轨专属）：快估输出无 layers 无签名；难档=None→refused 不给默认系数不给
假数（宁可拒答，铁律边界）。纯计算零副作用（不落任何状态行）。
"""
import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from apps.factory.costing import compute_layers  # noqa: E402
from apps.factory.costing import (  # noqa: E402  （T03a 红拍期 ImportError=自然红）
    QUICK_ESTIMATE_LABEL,
    quick_estimate,
    quick_tier,
)

RATE_CARD = {"version": "v1.0", "params": {
    "overhead_rate": 0.12, "profit_rate": 0.25, "tax_rate": 0.13,
    "yield_rate": 0.98, "blank_loss_rate": 0.05, "margin_mm": 3,
    "outsource_overhead_rate": 0.08, "season_uplift_rate": 0.15,
    "learning_curve_rate": 0.05, "quick_estimate_factor": 2.5}}

# 与 T02 手算 fixture 同源零件（F1：毛坯重量 4007.3936g=小件；2 道无磨削无外协=易）
PART_SMALL = {"part_no": "TK-2026-0001", "name": "演示法兰",
              "blank_l_mm": "100", "blank_w_mm": "80", "blank_h_mm": "50",
              "material_grade": "45钢", "drawing_no": "DWG-001"}
ROUTE_EASY_2 = [
    {"seq": 1, "name": "车削", "equipment_id": "M1", "minutes_per_piece": "40",
     "outsourced": 0},
    {"seq": 2, "name": "检验", "equipment_id": "M2", "minutes_per_piece": "10",
     "outsourced": 0},
]
EQUIP = {"M1": {"name": "车床 1", "rate_cents_per_hour": 30000},
         "M2": {"name": "检具", "rate_cents_per_hour": 15000},
         "G1": {"name": "外协磨床", "rate_cents_per_hour": 45000}}
MATERIAL = {"grade": "45钢", "unit_price_cents_per_kg": 800,
            "density_g_cm3": "7.85"}

# 5000g 精确边界零件（density=1.00 g/cm³；94×94×494+余量 3 → 100×100×500 mm³
# =5000 cm³→5000.00g 恰在边界；高 +1mm→5010g 过界）
PART_AT_BOUNDARY = {"part_no": "TK-2026-BND1", "name": "边界件",
                    "blank_l_mm": "94", "blank_w_mm": "94", "blank_h_mm": "494",
                    "material_grade": "AL", "drawing_no": "DWG-B"}
PART_OVER_BOUNDARY = {**PART_AT_BOUNDARY, "part_no": "TK-2026-BND2",
                      "blank_h_mm": "495"}
MATERIAL_AL = {"grade": "AL", "unit_price_cents_per_kg": 500,
               "density_g_cm3": "1.00"}
ROUTE_EASY_3 = ROUTE_EASY_2 + [
    {"seq": 3, "name": "钻孔", "equipment_id": "M1", "minutes_per_piece": "20",
     "outsourced": 0}]
ROUTE_EASY_4 = ROUTE_EASY_3 + [
    {"seq": 4, "name": "去毛刺", "equipment_id": "M2",
     "minutes_per_piece": "5", "outsourced": 0}]
ROUTE_GRINDING = ROUTE_EASY_2 + [
    {"seq": 3, "name": "磨削", "equipment_id": "G1", "minutes_per_piece": "30",
     "outsourced": 0}]
ROUTE_OUTSOURCED = ROUTE_EASY_2 + [
    {"seq": 3, "name": "电镀", "equipment_id": "M2", "minutes_per_piece": "15",
     "outsourced": 1}]


# ---------- 档位四值判定（S4 边界逐字） ----------


def test_tier_small_easy():
    assert quick_tier(PART_SMALL, ROUTE_EASY_2, RATE_CARD, MATERIAL) == "small_easy"


def test_weight_boundary_exact_5000g_is_small():
    """≤5000g 为小件（含边界恰 5000.00g）；+10g 过界=大件。"""
    assert quick_tier(PART_AT_BOUNDARY, ROUTE_EASY_3, RATE_CARD, MATERIAL_AL) == "small_easy"
    assert quick_tier(PART_OVER_BOUNDARY, ROUTE_EASY_3, RATE_CARD,
                      MATERIAL_AL) == "large_easy"


def test_process_count_boundary_three_easy_four_hard():
    assert quick_tier(PART_SMALL, ROUTE_EASY_3, RATE_CARD, MATERIAL) == "small_easy"
    assert quick_tier(PART_SMALL, ROUTE_EASY_4, RATE_CARD, MATERIAL) == "small_hard"


def test_grinding_makes_hard():
    assert quick_tier(PART_SMALL, ROUTE_GRINDING, RATE_CARD, MATERIAL) == "small_hard"


def test_outsourced_makes_hard():
    assert quick_tier(PART_SMALL, ROUTE_OUTSOURCED, RATE_CARD, MATERIAL) == "small_hard"


def test_large_hard_combo():
    assert quick_tier(PART_OVER_BOUNDARY, ROUTE_GRINDING, RATE_CARD,
                      MATERIAL_AL) == "large_hard"


# ---------- 快估计算（可快估档；值=独立手算对拍） ----------


def test_quick_estimate_easy_value_and_label():
    """易档=五层合计（默认参数直算 season/repeat=0）×2.5；F1 qty=10：
    416465×2.5=1041162.5→HALF_UP 1041163（独立探针手算复核）。"""
    out = quick_estimate(PART_SMALL, ROUTE_EASY_2, EQUIP, MATERIAL,
                         RATE_CARD, qty=10)
    assert out is not None
    assert out["tier"] == "small_easy"
    assert out["quick_estimate"] == 1041163
    assert out["quick_estimate_cents_label"] == "快估参考价，非正式报价，不进签发"
    assert QUICK_ESTIMATE_LABEL == "快估参考价，非正式报价，不进签发"  # 逐字常量


def test_quick_estimate_scales_with_qty():
    """快估随询盘数量变化（qty=20：五层合计 832928×2.5=2082320——独立探针手算
    复核[67320, 459183, 63180, 147421, 95824]）。"""
    base = compute_layers(PART_SMALL, ROUTE_EASY_2, EQUIP, MATERIAL,
                          RATE_CARD, 20, 0, 0)
    assert base["total_cents"] == 832928
    out = quick_estimate(PART_SMALL, ROUTE_EASY_2, EQUIP, MATERIAL,
                         RATE_CARD, qty=20)
    assert out["quick_estimate"] == 2082320


def test_quick_estimate_output_has_no_layers_or_signature():
    """快估不进签发：输出无 layers/无签名（FR-A05 报价单须逐层导出=正式轨专属）。"""
    out = quick_estimate(PART_SMALL, ROUTE_EASY_2, EQUIP, MATERIAL,
                         RATE_CARD, qty=10)
    assert "layers" not in out and "signature" not in out
    assert set(out) == {"quick_estimate", "tier", "quick_estimate_cents_label"}


def test_quick_estimate_hard_returns_none_no_fake_number():
    """难档禁快轨：返回 None（调用方 refused），不给默认系数不给假数。"""
    for route in (ROUTE_GRINDING, ROUTE_OUTSOURCED, ROUTE_EASY_4):
        assert quick_estimate(PART_SMALL, route, EQUIP, MATERIAL,
                              RATE_CARD, qty=10) is None
    assert quick_estimate(PART_OVER_BOUNDARY, ROUTE_GRINDING, EQUIP, MATERIAL,
                          RATE_CARD, qty=10) is None


def test_quick_estimate_default_flags_no_season_repeat():
    """默认参数直算=season/repeat 因子结构性缺席（函数无 flags 形参）。"""
    out = quick_estimate(PART_SMALL, ROUTE_EASY_2, EQUIP, MATERIAL,
                         RATE_CARD, qty=10)
    base = compute_layers(PART_SMALL, ROUTE_EASY_2, EQUIP, MATERIAL,
                          RATE_CARD, 10, 0, 0)
    assert Decimal(out["quick_estimate"]) == \
        (Decimal(base["total_cents"]) * Decimal("2.5")).quantize(
            Decimal("1"), rounding="ROUND_HALF_UP")
