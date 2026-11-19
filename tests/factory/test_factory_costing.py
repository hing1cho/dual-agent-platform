"""T02 五层成本引擎测试（specs/a-m4-1-cpq specs.md S3/design §3；TDD 先写先红）。

公式结构=specs S3 冻结口径（Demo 合成成本口径，PRD-A §4.1 授权冻结）：
  毛坯重量_g=(长+2×余量)×(宽+2×余量)×(高+2×余量)÷1000×密度
  L1 材料=cents(重量_g÷1000×单价_分/kg×(1+毛坯损耗))×数量
  L2 加工=Σ_工序 cents(工时÷60×设备费率×数量÷良率×(1+外协管理 if 外协 else 1))
  L3 管理=cents((L1+L2)×管理费率×(1+季节上浮×season_flag−学习曲线×repeat_flag))
  L4 利润=cents((L1+L2+L3)×利润率)｜L5 税=cents((L1+L2+L3+L4)×税率)
三重独立验证之一=**手算 fixture 三组**（期望值=人工逐层手算+独立探针复核，
非引擎同源生成；第二重=T04 生成器独立算式对拍）：易档小件/难档含外协/旺季+重复。
F1 的 L4=73711（73710.5 HALF_UP 进位）即 float 漂移哨兵——Python round() 银行家
舍入会得 73710，Decimal ROUND_HALF_UP 单点舍入才是冻结口径。

期望值快照（手算+独立探针双复核 2026-11-20）：
  F1 重量 4007.3936g→[33660, 229592, 31590, 73711, 47912] 总 416465
  F2 重量 9197.3232g→[96570, 289796, 46364, 108183, 70319] 总 611232
  F3 →[67320, 459183, 69498, 149000, 96850] 总 841851
"""
import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from apps.factory.costing import (  # noqa: E402  （T02a 红拍期 ImportError=自然红）
    cents,
    compute_layers,
)

# 费率卡（v1.0 逐字 10 参数——与 ratecard.RATE_CARD_V10_PARAMS 同值独立字面量）
RATE_CARD = {"version": "v1.0", "params": {
    "overhead_rate": 0.12, "profit_rate": 0.25, "tax_rate": 0.13,
    "yield_rate": 0.98, "blank_loss_rate": 0.05, "margin_mm": 3,
    "outsource_overhead_rate": 0.08, "season_uplift_rate": 0.15,
    "learning_curve_rate": 0.05, "quick_estimate_factor": 2.5}}

# F1 易档小件：100×80×50 45钢（密度 7.85），车削 40min@M1 30000 分/时+检验 10min@M2
# 15000 分/时，无外协无磨削 2 道工序；qty=10 season=0 repeat=0
PART_F1 = {"part_no": "TK-2026-0001", "name": "演示法兰",
           "blank_l_mm": "100", "blank_w_mm": "80", "blank_h_mm": "50",
           "material_grade": "45钢", "drawing_no": "DWG-001"}
ROUTE_F1 = [
    {"seq": 1, "name": "车削", "equipment_id": "M1", "minutes_per_piece": "40",
     "outsourced": 0},
    {"seq": 2, "name": "检验", "equipment_id": "M2", "minutes_per_piece": "10",
     "outsourced": 0},
]
EQUIP_F1 = {"M1": {"name": "车床 1", "rate_cents_per_hour": 30000},
            "M2": {"name": "检具", "rate_cents_per_hour": 15000}}
MATERIAL_F1 = {"grade": "45钢", "unit_price_cents_per_kg": 800,
               "density_g_cm3": "7.85"}

# F2 难档含外协：200×150×100 6061 铝（密度 2.70），铣 60min@M1+磨 30min@G1
# （外协=1）+检验 10min@M2；qty=5 season=0 repeat=0
PART_F2 = {"part_no": "TK-2026-9002", "name": "演示铝座",
           "blank_l_mm": "200", "blank_w_mm": "150", "blank_h_mm": "100",
           "material_grade": "6061", "drawing_no": "DWG-002"}
ROUTE_F2 = [
    {"seq": 1, "name": "铣削", "equipment_id": "M1", "minutes_per_piece": "60",
     "outsourced": 0},
    {"seq": 2, "name": "磨削", "equipment_id": "G1", "minutes_per_piece": "30",
     "outsourced": 1},
    {"seq": 3, "name": "检验", "equipment_id": "M2", "minutes_per_piece": "10",
     "outsourced": 0},
]
EQUIP_F2 = {**EQUIP_F1, "G1": {"name": "外协磨床", "rate_cents_per_hour": 45000}}
MATERIAL_F2 = {"grade": "6061", "unit_price_cents_per_kg": 2000,
               "density_g_cm3": "2.70"}

EXPECTED_F1 = [33660, 229592, 31590, 73711, 47912]   # 手算快照（见 docstring）
EXPECTED_F2 = [96570, 289796, 46364, 108183, 70319]
EXPECTED_F3 = [67320, 459183, 69498, 149000, 96850]  # F1 零件 qty=20 旺季+重复

LAYER_NAMES = {"L1": "材料", "L2": "加工", "L3": "管理", "L4": "利润", "L5": "税"}


def _compute(part, route, equip, material, qty, season=0, repeat=0, **kw):
    return compute_layers(part, route, equip, material, RATE_CARD, qty,
                          season, repeat, **kw)


# ---------- 手算 fixture 三组逐层全等（第三重独立验证） ----------


def test_fixture_1_easy_small_piece_layer_by_layer():
    result = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=10)
    amounts = [l["amount_cents"] for l in result["layers"]]
    assert amounts == EXPECTED_F1           # 逐层全等（手算快照）
    assert result["total_cents"] == 416465  # 总价=五层之和
    # F1 L4 哨兵：294842×0.25=73710.5→HALF_UP 73711（float+round() 会得 73710）
    assert result["layers"][3]["amount_cents"] == 73711


def test_fixture_2_hard_outsourced_piece_layer_by_layer():
    result = _compute(PART_F2, ROUTE_F2, EQUIP_F2, MATERIAL_F2, qty=5)
    amounts = [l["amount_cents"] for l in result["layers"]]
    assert amounts == EXPECTED_F2
    assert result["total_cents"] == 611232
    # 外协工序=良率÷0.98×1.08（外协管理 0.08 逐字）逐位手算哨兵：磨削工序项 123980
    l2_inputs = result["layers"][1]["inputs"]["items"]
    assert l2_inputs[1]["amount_cents"] == 123980
    assert l2_inputs[1]["outsourced"] == 1


def test_fixture_3_season_and_repeat_factors():
    result = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=20,
                      season=1, repeat=1)
    amounts = [l["amount_cents"] for l in result["layers"]]
    assert amounts == EXPECTED_F3
    assert result["total_cents"] == 841851
    # L3 因子哨兵：×0.12×(1+0.15−0.05)=×0.132；qty=20 无 season/repeat 时 L3=63180
    base = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=20)
    assert base["layers"][2]["amount_cents"] == 63180
    assert result["layers"][2]["amount_cents"] == 69498


def test_season_only_and_repeat_only_variants():
    """season/repeat 单因子方向性：旺季上浮+、学习曲线重复−（冻结公式逐字；
    期望值=独立探针手算复核：526503×0.12=63180.36 / ×1.15=72657.414→72657 /
    ×0.95=60021.342→60021——单次舍入在公式末点）。"""
    season_only = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=20,
                           season=1)
    repeat_only = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=20,
                           repeat=1)
    assert season_only["layers"][2]["amount_cents"] == 72657   # ×0.12×1.15
    assert repeat_only["layers"][2]["amount_cents"] == 60021   # ×0.12×0.95


# ---------- 整数分/Decimal 单点舍入 ----------


def test_cents_is_single_rounding_point():
    """cents()=quantize ROUND_HALF_UP 唯一舍入点：.5 边界进位（非银行家）。"""
    assert cents(Decimal("73710.5")) == 73711
    assert cents(Decimal("73710.4")) == 73710
    assert cents(Decimal("-0.5")) == -1  # HALF_UP 对负数=远离零
    assert isinstance(cents(Decimal("1.2")), int)


def test_no_float_drift_in_layer_rates():
    """Decimal(str(v)) 精确算术：0.12/0.25 等字面量经 str 转换无二进制漂移。"""
    # 45 钢单价 800 分/kg：4.0073936×800×1.05=3366.210624→3366（float 路径同值，
    # 以 .5 边界哨兵 F1-L4 与本组多工序非整除项共同钉死漂移零容忍）
    result = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=10)
    assert result["layers"][0]["amount_cents"] == 33660   # 3366.210624→3366×10
    assert result["layers"][1]["amount_cents"] == 229592  # Σ_工序先舍入再求和


# ---------- 层名与 refs/inputs 字段形状 ----------


def test_layer_names_verbatim_and_shape():
    result = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=10)
    layers = result["layers"]
    assert [l["layer"] for l in layers] == ["L1", "L2", "L3", "L4", "L5"]
    assert {l["layer"]: l["name"] for l in layers} == LAYER_NAMES  # 层名逐字
    for l in layers:
        assert set(l) == {"layer", "name", "amount_cents", "inputs", "refs"}
        assert set(l["refs"]) == {"rate_card_version", "hours_source",
                                  "process_card"}
        assert l["refs"]["rate_card_version"] == "v1.0"
        assert l["refs"]["process_card"] is None  # 缺省 null 留空不猜
    assert layers[0]["refs"]["hours_source"] is None  # L1 无工时来源
    l2_src = layers[1]["refs"]["hours_source"]
    assert isinstance(l2_src, list) and len(l2_src) == 2  # 工序行标识+设备费率行
    assert "seq=1 车削@M1" in l2_src[0] and "30000" in l2_src[0]


def test_process_card_ref_passthrough():
    """process_card KB 引用=调用方注入（纯函数不触库；null=留空不猜）。"""
    result = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=10,
                      process_card_ref="KB-0-001")
    assert all(l["refs"]["process_card"] == "KB-0-001"
               for l in result["layers"])


def test_inputs_json_safe_and_decisive_keys():
    """inputs=该层输入集（JSON 可序列化；Decimal→str——T04 存储同形状）。"""
    result = _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=10)
    l1 = result["layers"][0]["inputs"]
    assert {"blank_l_mm", "blank_w_mm", "blank_h_mm", "margin_mm",
            "density_g_cm3", "unit_price_cents_per_kg", "blank_loss_rate",
            "qty", "blank_weight_g"} <= set(l1)
    assert Decimal(l1["blank_weight_g"]) == Decimal("4007.39360")
    assert l1["qty"] == 10 and l1["margin_mm"] == "3"
    import json
    for l in result["layers"]:
        json.dumps(l["inputs"])  # JSON 可序列化（DB TEXT 透传前提）
    l2 = result["layers"][1]["inputs"]
    assert {l2_item["seq"] for l2_item in l2["items"]} == {1, 2}
    assert l2["yield_rate"] == "0.98"
    assert result["layers"][2]["inputs"]["overhead_rate"] == "0.12"
    assert result["layers"][2]["inputs"]["season_flag"] == 0
    assert result["layers"][4]["inputs"]["tax_rate"] == "0.13"


# ---------- fail closed（S3 输入校验） ----------


def test_fail_closed_on_invalid_qty():
    for bad in (0, -1):
        with pytest.raises(ValueError):
            _compute(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=bad)


def test_fail_closed_on_zero_yield():
    rc = {"version": "vX", "params": {**RATE_CARD["params"], "yield_rate": 0}}
    with pytest.raises(ValueError):
        compute_layers(PART_F1, ROUTE_F1, EQUIP_F1, MATERIAL_F1, rc, 10, 0, 0)


def test_fail_closed_on_missing_equipment():
    with pytest.raises(ValueError):
        _compute(PART_F1, ROUTE_F1, {"M1": EQUIP_F1["M1"]}, MATERIAL_F1, qty=10)


def test_fail_closed_on_missing_material_and_negative_dim():
    with pytest.raises(ValueError):
        _compute(PART_F1, ROUTE_F1, EQUIP_F1, None, qty=10)
    bad = {**PART_F1, "blank_l_mm": "-100"}
    with pytest.raises(ValueError):
        _compute(bad, ROUTE_F1, EQUIP_F1, MATERIAL_F1, qty=10)
